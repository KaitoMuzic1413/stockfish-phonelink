import time
from types import SimpleNamespace

from app import App, chess


class RecordingCanvas:
    def __init__(self):
        self.texts = []

    def delete(self, tag):
        self.texts.clear()

    def winfo_width(self):
        return 800

    def winfo_height(self):
        return 800

    def create_rectangle(self, *args, **kwargs):
        pass

    def create_oval(self, *args, **kwargs):
        pass

    def create_text(self, x, y, **kwargs):
        self.texts.append((x, y, kwargs.get('text')))


class Scheduler:
    def after(self, delay, callback):
        self.callback = callback


def pawn_at_file(canvas, file_center):
    return [(x, y) for x, y, text in canvas.texts
            if text == '♙' and abs(x - file_center) < 1]


def test_legal_move_animates_piece_between_squares():
    app = App.__new__(App)
    app.canvas = RecordingCanvas()
    app.root = Scheduler()
    app.orientation = True
    app.selected = None
    app.muted = '#acb9c7'
    app.suggested_move = None
    app.suggestion_fen = None
    app.tracking_paused = False
    app.animation = None
    app.animation_generation = 0

    before = chess.Board()
    move = chess.Move.from_uci('e2e4')
    after = before.copy()
    after.push(move)
    app.board = after
    app.animate_moves(before, [move])

    animation = app.animation
    animation['started'] = time.monotonic() - animation['duration'] / 2
    app.draw()
    pawn_x = 28 + (4 + .5) * 93
    pawn_y = 28 + (5 + .5) * 93
    positions = pawn_at_file(app.canvas, pawn_x)
    assert len(positions) == 1
    assert abs(positions[0][1] - pawn_y) < 2

    token = animation['token']
    animation['started'] = time.monotonic() - animation['duration'] - .01
    app.advance_move_animation(token)
    positions = pawn_at_file(app.canvas, pawn_x)
    assert len(positions) == 1
    assert abs(positions[0][1] - (28 + (4 + .5) * 93)) < 2
    assert app.animation is None


def test_checkmate_move_updates_start_animation_with_confirmed_legal_move():
    app = App.__new__(App)
    app.board = chess.Board()
    app.puzzle_active = False
    app.orientation = True
    app.last_moves = {chess.WHITE: '—', chess.BLACK: '—'}
    app.position_analysis_changed = lambda: None
    app.fen = SimpleNamespace(set=lambda value: None)
    app.update_history = lambda: None
    captured = []
    app.animate_moves = lambda before, moves: captured.append(
        (before.board_fen(), [move.uci() for move in moves]))

    placement = app.board.copy()
    placement.push_uci('e2e4')
    app.apply_checkmate(placement, None)

    assert captured == [(chess.STARTING_BOARD_FEN, ['e2e4'])]
    assert app.board.board_fen() == placement.board_fen()


if __name__ == '__main__':
    test_legal_move_animates_piece_between_squares()
    test_checkmate_move_updates_start_animation_with_confirmed_legal_move()
    print('Smooth piece animation and tracking integration: OK')
