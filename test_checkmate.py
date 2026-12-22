import sys
sys.path.insert(0, 'vendor')
from types import SimpleNamespace
from PIL import Image, ImageDraw
import chess
from app import App, checkmate_turn, describe_move
from piece_recognizer import PieceRecognizer, REFERENCES, board_visible, infer_turn, last_move_from_highlights

reader=PieceRecognizer()
for name,fen in REFERENCES:
    image=Image.open(name).convert('RGB')
    expected=chess.Board(fen+' w - - 0 1')
    for size in (image.width, 320, 512):
        scaled=image.resize((size,size),Image.Resampling.LANCZOS)
        actual,margins,_=reader.read(scaled)
        assert actual.board_fen()==expected.board_fen(), (name,size,actual.board_fen())
        assert board_visible(scaled)
    assert infer_turn(expected,image,True)==chess.WHITE
    last=last_move_from_highlights(expected,image,True)
    assert last and last[0]==chess.BLACK
    if name=='reference_checkmate.png':assert last[1].uci()=='e2e5'
    if name=='reference_opening.png':assert last[1].uci()=='b8c6'
    covered=image.copy()
    ImageDraw.Draw(covered).rectangle((0,0,image.width//3,image.height//3),fill=(45,45,45))
    assert not board_visible(covered)

board=chess.Board()
for uci,white_bottom,word in [('g1f3',True,'lên trái'),('g1f3',False,'về phải'),
                              ('e2e4',True,'lên'),('a1h1',True,'phải'),
                              ('h1a1',True,'trái'),('e7e5',True,'về')]:
    from app import move_direction
    assert move_direction(chess.Move.from_uci(uci),white_bottom)==word
assert 'lên' in describe_move(board,chess.Move.from_uci('e2e4'))

def test_checkmate_turn_is_inferred_from_piece_placement():
    mate=chess.Board()
    for move in ('f2f3','e7e5','g2g4','d8h4'):
        mate.push_uci(move)
    placement=chess.Board(None)
    for square,piece in mate.piece_map().items():
        placement.set_piece_at(square,piece)
    assert checkmate_turn(placement)==chess.WHITE


def test_synchronization_sets_mated_side_to_move_without_prompt():
    mate=chess.Board()
    for move in ('f2f3','e7e5','g2g4','d8h4'):
        mate.push_uci(move)
    placement=chess.Board(None)
    for square,piece in mate.piece_map().items():
        placement.set_piece_at(square,piece)
    app=App.__new__(App)
    app.board=chess.Board(); app.orientation=True
    app.white=SimpleNamespace(set=lambda value:None)
    app.last_moves={chess.WHITE:'—',chess.BLACK:'—'}
    app.ask_turn_choice=lambda board: (_ for _ in ()).throw(
        AssertionError('Checkmate position should determine the turn'))
    app.sync_highlighted_move=lambda image:False
    app.fen=SimpleNamespace(set=lambda value:None)
    app.draw=lambda:None
    app.update_history=lambda:None
    app.mode=None; app.analyzed=None; app.selected=None
    assert app.adopt_checkmate_board({},None,placement,True,ask_turn=True)
    assert app.board.turn==chess.WHITE and app.board.is_checkmate()


class RecordingCanvas:
    def __init__(self):
        self.rectangles=[]; self.ovals=[]
    def delete(self,*args):pass
    def winfo_width(self):return 800
    def winfo_height(self):return 800
    def create_rectangle(self,*args,**kwargs):self.rectangles.append(kwargs)
    def create_oval(self,*args,**kwargs):self.ovals.append(kwargs)
    def create_text(self,*args,**kwargs):pass


def test_check_highlights_king_and_checkmate_is_reported():
    board=chess.Board(None)
    board.set_piece_at(chess.H1,chess.Piece(chess.KING,chess.WHITE))
    board.set_piece_at(chess.H8,chess.Piece(chess.KING,chess.BLACK))
    board.set_piece_at(chess.A8,chess.Piece(chess.ROOK,chess.WHITE))
    board.turn=chess.BLACK
    assert board.is_check() and not board.is_checkmate()
    app=App.__new__(App)
    app.board=board; app.orientation=True; app.selected=None
    app.muted='#acb9c7'; app.suggested_move=None; app.suggestion_fen=None
    app.tracking_paused=False; app.animation=None
    canvas=RecordingCanvas()
    app.draw_on(canvas,primary=True)
    assert any(rect.get('fill')=='#e57373' for rect in canvas.rectangles)
    assert any(oval.get('outline')=='#c62828' for oval in canvas.ovals)

    mate=chess.Board()
    for move in ('f2f3','e7e5','g2g4','d8h4'):
        mate.push_uci(move)
    values={}
    class Label:
        def __init__(self):self.options={}
        def configure(self,**kwargs):
            self.options.update(kwargs); values.update(kwargs)
    app.board=mate; app.cancel_analysis=lambda:None
    app.busy=True; app.pending=True
    app.suggested_move=chess.Move.from_uci('e2e4'); app.suggestion_fen=mate.fen()
    app.move=Label(); app.line=Label(); app.status=Label(); app.draw=lambda:None
    app.analyze(mate)
    assert values['text']=='Chiếu hết — Đen thắng'
    assert app.move.options['text']=='CHIẾU HẾT'
    assert app.line.options['text']=='Đen thắng'
    assert not app.busy and not app.pending
    assert app.suggested_move is None and app.suggestion_fen is None

class Value:
    def configure(self,**kwargs):pass
app=App.__new__(App)
app.running=True; app.status=Value()
app.board=chess.Board(); app.board.push_uci('e2e4')
app.orientation=True; app.tracking_paused=False
app.refresh_metadata_pending=False
app.sync_signature=None; app.sync_count=0; app.analyzed=None; app.busy=False
app.move=Value(); app.line=Value()
app.draw=lambda:None
app.receive_checkmate(None)
assert app.tracking_paused and app.board.peek().uci()=='e2e4'
app.receive_checkmate({'placement':app.board.copy(),'image':None})
assert app.tracking_paused
app.receive_checkmate({'placement':app.board.copy(),'image':None})
assert not app.tracking_paused
test_checkmate_turn_is_inferred_from_piece_placement()
test_synchronization_sets_mated_side_to_move_without_prompt()
test_check_highlights_king_and_checkmate_is_reported()
print('Checkmate recognition, obstruction, resumption and directions: OK')
