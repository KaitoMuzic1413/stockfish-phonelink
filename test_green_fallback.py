import tempfile
from pathlib import Path

import chess
from PIL import Image

from app import scan_message
from piece_recognizer import (PieceRecognizer, beam_position_from_scores,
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


def test_missing_reference_is_reported():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        # Only one of the two references is bundled.
        Image.open('reference_opening.png').save(root / 'reference_opening.png')
        reader = PieceRecognizer(asset_root=root)
        assert reader.loaded_references == ['reference_opening.png']
        assert reader.missing_references == ['reference_checkmate.png']


def test_scan_messages_distinguish_reasons():
    assert 'Chọn vùng bàn cờ' in scan_message('board_no_profile')
    assert 'chưa khớp đủ chắc' in scan_message('board_pieces_uncertain')
    assert 'lệch khung' in scan_message('board_region_off')
    for problem in ('board_no_profile', 'board_pieces_uncertain', 'board_region_off'):
        assert 'recognition.log' in scan_message(problem)


if __name__ == '__main__':
    test_beam_recovers_game_a_few_moves_in()
    test_beam_rejects_unrelated_board()
    test_missing_reference_is_reported()
    test_scan_messages_distinguish_reasons()
    print('Green-board fallback and diagnostics: OK')
