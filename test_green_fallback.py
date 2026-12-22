import tempfile
from pathlib import Path

import chess
from PIL import Image

from app import scan_message
from board_locator import locate_board
from piece_recognizer import (PieceRecognizer, beam_position_from_scores,
                              board_visibility, board_visible, is_green_board,
                              recognition_diagnostics)

SYMBOLS = '.PNBRQKpnbrqk'


def scores_for(board):
    return {
        s: {symbol: (0.0 if symbol == (p.symbol() if (p := board.piece_at(s)) else '.')
                     else .3)
            for symbol in SYMBOLS}
        for s in chess.SQUARES
    }


def test_beam_recovers_game_a_few_moves_in():
    # The exact shape Kteam hit: e4 c5 Nc3 Nc6 on the green board, with
    # the highlighted/uncertain squares giving no useful evidence.
    target = chess.Board()
    for uci in ('e2e4', 'c7c5', 'b1c3', 'b8c6'):
        target.push_uci(uci)
    scores = scores_for(target)
    for sq in (chess.C6, chess.C7, chess.E4, chess.E2):
        correct = target.piece_at(sq)
        correct = correct.symbol() if correct else '.'
        for symbol in scores[sq]:
            # Weak evidence, as on a highlighted square: the right answer
            # is barely ahead, below the strict per-square margin.
            scores[sq][symbol] = .12 if symbol == correct else .15
    found = beam_position_from_scores(scores, [chess.Board()])
    assert found is not None
    assert found.board_fen() == target.board_fen()
    assert found.turn == chess.WHITE


def test_beam_rejects_unrelated_board():
    reader = PieceRecognizer()
    image = Image.open('reference_checkmate.png').convert('RGB').resize(
        (495, 495), Image.Resampling.LANCZOS)
    _, margins, scores = reader.read(image, True)
    # A far midgame position is not a few legal moves from the start.
    assert beam_position_from_scores(scores, [chess.Board()]) is None
    diag = recognition_diagnostics(scores, margins)
    assert diag['min_margin'] > 0
    assert diag['max_loss'] > 0
    assert len(diag['worst_squares']) == 5
    assert all(len(row) == 5 for row in diag['worst_squares'])


def test_auto_locate_495_board_inside_phone_window():
    # Kteam's log: board bounds 495x495 inside the Phone Link window.
    # There is no minimum-size gate; a sharp 495 board is fully visible
    # and locate_board must find it without manual region selection.
    board = Image.open('reference_opening.png').convert('RGB').resize((495, 495))
    assert board_visible(board)
    visibility = board_visibility(board)
    assert visibility['visible']
    assert visibility['min_coverage'] > .20
    phone = Image.new('RGB', (629, 1100), (16, 24, 38))
    phone.paste(board, (67, 175))
    box = locate_board(phone)
    assert box is not None
    x, y, x2, y2 = box
    assert abs(x - 67) <= 3 and abs(y - 175) <= 3
    assert abs((x2 - x) - 495) <= 6 and abs((y2 - y) - 495) <= 6
    crop = phone.crop(box)
    assert is_green_board(crop) and board_visible(crop)


def test_covered_square_495_recovers_by_beam_not_visibility_gate():
    # One covered square flips board_visible() to False (min coverage
    # <= .20) even at 495x495.  The fallback must still run recognition:
    # the legal beam search recovers the position from the other squares.
    from PIL import ImageDraw
    image = Image.open('reference_opening.png').convert('RGB').resize((495, 495))
    ImageDraw.Draw(image).rectangle((0, 0, 61, 61), fill=(10, 20, 40))
    visibility = board_visibility(image)
    assert not visibility['visible']
    assert visibility['min_coverage'] <= .20
    assert visibility['worst_square'] == (1, 1)
    assert is_green_board(image)
    reader = PieceRecognizer()
    scores = reader.scores(image, True)
    found = beam_position_from_scores(scores, [chess.Board()])
    assert found is not None
    assert found.board_fen() == (
        'r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R')


def test_auto_refine_offset_board_inside_495_crop():
    # Bounds that include a dark UI strip shift every square and fail
    # visibility; locating again inside the crop finds the real board.
    board = Image.open('reference_opening.png').convert('RGB').resize((425, 425))
    crop = Image.new('RGB', (495, 495), (16, 24, 38))
    crop.paste(board, (35, 35))
    assert is_green_board(crop)
    assert not board_visible(crop)
    box = locate_board(crop)
    assert box is not None
    refined = crop.crop(box)
    assert board_visible(refined)


def test_beam_recovers_black_bottom_queen_pawn_game():
    # 1.d4 d5 2.c4 Nf6 3.cxd5 with black at the bottom (white on top),
    # yellow highlights on d4/d5 weakening those squares.  Scores are
    # what PieceRecognizer returns for white_bottom=False.
    target = chess.Board()
    for uci in ('d2d4', 'd7d5', 'c2c4', 'g8f6', 'c4d5'):
        target.push_uci(uci)
    scores = scores_for(target)
    for sq in (chess.D4, chess.D5, chess.C4, chess.F6):
        correct = target.piece_at(sq)
        correct = correct.symbol() if correct else '.'
        for symbol in scores[sq]:
            scores[sq][symbol] = .12 if symbol == correct else .15
    found = beam_position_from_scores(scores, [chess.Board()])
    assert found is not None
    assert found.board_fen() == target.board_fen()
    assert found.turn == chess.BLACK


def test_missing_reference_is_reported():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        # Only one of the two references is bundled.
        Image.open('reference_opening.png').save(root / 'reference_opening.png')
        reader = PieceRecognizer(asset_root=root)
        assert reader.loaded_references == ['reference_opening.png']
        assert reader.missing_references == ['reference_checkmate.png']


def test_scan_messages_distinguish_reasons():
    assert 'Mở khóa điện thoại' in scan_message('board_missing')
    assert 'Thêm ảnh mẫu bàn cờ' in scan_message('board_no_profile')
    assert 'chưa khớp đủ chắc' in scan_message('board_pieces_uncertain')
    assert 'Không căn được khung' in scan_message('board_region_off')
    for problem in ('board_no_profile', 'board_pieces_uncertain', 'board_region_off'):
        assert 'recognition.log' in scan_message(problem)


if __name__ == '__main__':
    test_beam_recovers_game_a_few_moves_in()
    test_beam_rejects_unrelated_board()
    test_auto_locate_495_board_inside_phone_window()
    test_covered_square_495_recovers_by_beam_not_visibility_gate()
    test_auto_refine_offset_board_inside_495_crop()
    test_beam_recovers_black_bottom_queen_pawn_game()
    test_missing_reference_is_reported()
    test_scan_messages_distinguish_reasons()
    print('Green-board fallback and diagnostics: OK')
