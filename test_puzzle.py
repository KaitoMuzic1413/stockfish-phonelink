from types import SimpleNamespace
from PIL import Image
from app import App, chess, puzzle_position, puzzle_line


def test_puzzle():
    initial=chess.Board()
    board=puzzle_position(initial,chess.BLACK)
    assert board.turn==chess.BLACK and not board.castling_rights
    invalid=chess.Board(None)
    assert puzzle_position(invalid,chess.WHITE) is None
    assert puzzle_line(initial,[chess.Move.from_uci('e2e4'),chess.Move.from_uci('e7e5')])=='Tiếp diễn  e4 e5'

    app=App.__new__(App)
    app.puzzle_active=True
    app.white=SimpleNamespace(get=lambda:chess.WHITE)
    app.board=puzzle_position(initial,chess.WHITE)
    app.orientation=chess.WHITE
    app.last_moves={chess.WHITE:'—',chess.BLACK:'—'}
    app.fen=SimpleNamespace(set=lambda value:None)
    app.draw=lambda:None
    app.update_history=lambda:None
    after=app.board.copy(); after.push_uci('e2e4')
    app.apply_checkmate(after,None)
    assert app.board.fen()==after.fen()
    app.apply_checkmate(initial,None)
    assert app.board.board_fen()==initial.board_fen() and app.board.turn==chess.WHITE
    new=chess.Board('7k/5Q2/6K1/8/8/8/8/8 w - - 0 1')
    app.apply_checkmate(new,None)
    assert app.board.board_fen()==new.board_fen() and app.board.turn==chess.WHITE

    image=Image.open('reference_checkmate.png').convert('RGB')
    app.piece_reader=None
    app.white=SimpleNamespace(get=lambda:chess.WHITE)
    assert app.accept_puzzle({'left':0,'top':0,'width':512,'height':512},image)
    assert app.board.turn==chess.WHITE and app.mode=='checkmate'


if __name__=='__main__':
    test_puzzle()
    print('Puzzle recognition, moves, retry and new puzzle: OK')
