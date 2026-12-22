"""Auto Phone Link scan: covered window, fresh refresh, Trắng/Đen turn ask."""
import queue
import threading
from pathlib import Path
from types import SimpleNamespace

import chess
from PIL import Image

import app as app_module
from app import App
from phone_capture import WindowFrames

SYMBOLS = '.PNBRQKpnbrqk'


def scores_for(board):
    return {
        s: {symbol: (0.0 if symbol == (p.symbol() if (p := board.piece_at(s)) else '.')
                     else .3)
            for symbol in SYMBOLS}
        for s in chess.SQUARES
    }


def queen_pawn_target():
    board = chess.Board()
    for uci in ('d2d4', 'd7d5', 'c2c4', 'g8f6', 'c4d5'):
        board.push_uci(uci)
    return board  # black to move, black at the bottom in Kteam's game


def bare_app():
    app = App.__new__(App)
    app.board = chess.Board()
    app.orientation = True
    app.mode = 'checkmate'
    app.area = {'left': 0, 'top': 0, 'width': 495, 'height': 495}
    app.analyzed = None
    app.selected = None
    app.sync_signature = None
    app.sync_count = 0
    app.last_moves = {chess.WHITE: '—', chess.BLACK: '—'}
    app.white = SimpleNamespace(value=True, set=lambda v: setattr(app.white, 'value', v),
                                get=lambda: app.white.value)
    app.fen = SimpleNamespace(set=lambda value: None)
    app.root = SimpleNamespace(deiconify=lambda: None)
    app.draw = lambda: None
    app.update_history = lambda: None
    app.sync_highlighted_move = lambda image: False
    return app


def test_capture_is_by_hwnd_not_screen():
    # Covered-window capture comes from Windows Graphics Capture on the
    # Phone Link hwnd; the auto/refresh paths must not screenshot the
    # desktop, where the HUD or another app would hide the board.
    capture_src = Path('phone_capture.py').read_text(encoding='utf-8')
    assert 'WindowsCapture(window_hwnd=' in capture_src
    app_src = Path('app.py').read_text(encoding='utf-8')
    refresh = app_src[app_src.index('def refresh_position'):
                      app_src.index('def place_main_beside_phone')]
    assert 'frames.frame()' in refresh or 'active.frame()' in refresh
    assert 'self.capture(' not in refresh
    assert 'askyesnocancel' not in app_src
    assert "('Trắng',True)" in app_src and "('Đen',False)" in app_src
    assert 'Tới lượt quân nào?' in app_src


def test_window_resize_does_not_raise():
    frames = WindowFrames.__new__(WindowFrames)
    frames.lock = threading.Lock()
    frames.closed = False
    frames.size = (629, 1100)
    frames.resized = False
    frames.generation = 0
    frames.origin = (0, 0)
    frames.hwnd = 7
    frames.latest = Image.new('RGB', (500, 900))
    image = frames.frame()  # used to raise "Hãy bắt đầu lại"
    assert image.size == (500, 900)
    assert frames.resized and frames.size == (500, 900)
    frames.update_origin({'hwnd': 7,
                          'left': 10, 'top': 20})
    assert frames.origin == (10, 20)


def test_read_board_fresh_black_bottom_midgame():
    app = bare_app()
    target = queen_pawn_target()
    # Scores as read with black at the bottom; the white-bottom reading is
    # a mirrored board the beam must reject.
    mirrored = chess.Board(None)
    for sq, piece in target.piece_map().items():
        mirrored.set_piece_at(chess.square(7 - chess.square_file(sq),
                                           7 - chess.square_rank(sq)), piece)
    app.checkmate_reader = lambda: SimpleNamespace(
        scores=lambda image, orientation: scores_for(target)
        if not orientation else scores_for(mirrored))
    app.green_fallback_starts = lambda: [chess.Board()]
    app.read_checkmate = lambda image, orientation: None
    found = app.read_board_fresh(Image.new('RGB', (495, 495)), True)
    assert found is not None
    board, orientation, known_turn = found
    assert board.board_fen() == target.board_fen()
    assert orientation is False and known_turn
    assert board.turn == chess.BLACK


def test_refresh_updates_stale_start_position():
    app = bare_app()  # stale start position, suggestion would be e4
    target = queen_pawn_target()
    phone = Image.new('RGB', (629, 1100), (16, 24, 38))
    board_img = Image.open('reference_opening.png').convert('RGB').resize((495, 495))
    phone.paste(board_img, (67, 175))

    class Frames:
        hwnd = 42
        origin = (100, 50)
        resized = True

        def frame(self):
            return phone.copy()

        def update_origin(self, target):
            pass

        def close(self):
            pass

    app.running = True
    app.refreshing = False
    app.tracking_paused = False
    app.refresh_metadata_pending = False
    app.tracking_id = 1
    app.refresh_events = queue.Queue()
    app.phone_frames = Frames()
    app.busy = False
    app.suggested_move = chess.Move.from_uci('e2e4')
    app.suggestion_fen = app.board.fen()
    app.cancel_analysis = lambda: None
    app.set_scan_problem = lambda *a: None
    app.move = SimpleNamespace(configure=lambda **kw: None)
    app.line = SimpleNamespace(configure=lambda **kw: None)
    analyzed = []
    app.analyze = lambda board: analyzed.append(board.fen())
    app.read_board_fresh = lambda image, orientation: (target.copy(), False, True)
    old_window = app_module.phone_window
    app_module.phone_window = lambda: {'hwnd': 42, 'left': 100, 'top': 50,
                                       'width': 629, 'height': 1100}
    try:
        app.refresh_position()
        event = app.refresh_events.get(timeout=10)
    finally:
        app_module.phone_window = old_window
    app.refresh_events.put(event)
    app.receive_refresh()
    assert app.board.board_fen() == target.board_fen()
    assert app.board.turn == chess.BLACK
    assert app.orientation is False and app.white.value is False
    assert not app.refreshing and not app.tracking_paused
    assert analyzed and analyzed[0] == target.fen()


def test_non_start_position_always_asks_turn_even_when_reader_knows_it():
    app = bare_app()
    placement = queen_pawn_target()
    placement.turn = chess.WHITE
    asks = []
    app.ask_color_choice = lambda title, question: asks.append(question) or False
    area = {'left': 0, 'top': 0, 'width': 495, 'height': 495}
    image = Image.new('RGB', (495, 495))
    # Even a known beam-search turn must be confirmed for a non-start position.
    assert app.adopt_checkmate_board(
        area, image, placement.copy(), False, known_turn=True, ask_turn=True)
    assert asks == ['Tới lượt quân nào?']
    assert app.board.turn == chess.BLACK
    assert app.adopt_checkmate_board(
        area, image, placement.copy(), False, known_turn=True, ask_turn=True)
    assert len(asks) == 2


def test_green_midgame_scan_confirms_turn_before_adopting():
    app = bare_app()
    target = queen_pawn_target()
    app.auto_color = SimpleNamespace(get=lambda: True)
    app.checkmate_reader = lambda: SimpleNamespace(
        scores=lambda image, orientation: scores_for(target))
    app.green_fallback_starts = lambda: [chess.Board()]
    app.restore_position = lambda *args, **kwargs: False
    app.calibrate = lambda *args, **kwargs: False
    asks = []
    app.ask_color_choice = lambda title, question: asks.append(question) or False
    image = Image.open('reference_opening.png').convert('RGB').resize(
        (495, 495), Image.Resampling.LANCZOS)
    area = {'left': 0, 'top': 0, 'width': 495, 'height': 495}

    assert app.accept_green_fallback(area, image)
    assert asks == ['Tới lượt quân nào?']
    assert app.board.board_fen() == target.board_fen()
    assert app.board.turn == chess.BLACK


def test_invalid_turn_choice_is_reasked():
    app = bare_app()
    board = chess.Board()
    board.push_uci('e2e4')
    board.push_uci('c7c5')
    answers = iter((False, True))
    asks = []
    app.ask_color_choice = lambda title, question: (
        asks.append(question) or next(answers))
    warnings = []
    original_showwarning = app_module.messagebox.showwarning
    app_module.messagebox.showwarning = lambda *a, **k: warnings.append(a[0])
    try:
        assert app.ask_turn_choice(board) is True
    finally:
        app_module.messagebox.showwarning = original_showwarning
    assert asks == ['Tới lượt quân nào?', 'Tới lượt quân nào?']
    assert warnings == ['Lượt đi không hợp lệ']


def test_start_position_does_not_ask_turn():
    app = bare_app()
    app.ask_color_choice = lambda *a: (_ for _ in ()).throw(AssertionError)
    area = {'left': 0, 'top': 0, 'width': 495, 'height': 495}
    assert app.adopt_checkmate_board(area, Image.new('RGB', (495, 495)),
                                     chess.Board(), True)
    assert app.board.turn == chess.WHITE


if __name__ == '__main__':
    test_capture_is_by_hwnd_not_screen()
    test_window_resize_does_not_raise()
    test_read_board_fresh_black_bottom_midgame()
    test_refresh_updates_stale_start_position()
    test_non_start_position_always_asks_turn_even_when_reader_knows_it()
    test_green_midgame_scan_confirms_turn_before_adopting()
    test_invalid_turn_choice_is_reasked()
    test_start_position_does_not_ask_turn()
    print('Auto refresh, covered capture, Trắng/Đen turn: OK')
