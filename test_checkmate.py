import sys
sys.path.insert(0, 'vendor')
from PIL import Image, ImageDraw
import chess
from app import App, describe_move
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

class Value:
    def config(self,**kwargs):pass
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
print('Checkmate recognition, obstruction, resumption and directions: OK')
