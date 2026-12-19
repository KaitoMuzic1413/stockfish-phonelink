import sys
sys.path.insert(0,'vendor')
from app import App, chess
from PIL import Image, ImageDraw, ImageFont

font=ImageFont.truetype('C:/Windows/Fonts/seguisym.ttf',48)
symbols=dict(zip('KQRBNPkqrbnp','♔♕♖♗♘♙♚♛♜♝♞♟'))
def render(board,white=True):
    im=Image.new('RGB',(512,512)); d=ImageDraw.Draw(im)
    for r in range(8):
        for c in range(8):
            x,y=c*64,r*64
            d.rectangle((x,y,x+63,y+63),fill=('#f0d9b5' if (r+c)%2==0 else '#b58863'))
            sq=chess.square(c,7-r) if white else chess.square(7-c,r)
            p=board.piece_at(sq)
            if p:d.text((x+32,y+32),symbols[p.symbol()],font=font,anchor='mm',fill=('#ffffff' if p.color else '#111111'),stroke_width=1,stroke_fill='#222222')
    return im
for white in (True,False):
    app=App.__new__(App); app.orientation=white; app.board=chess.Board()
    app.templates=app.features(render(app.board,white))
    assert app.match(render(app.board,white)) is None
    for moves in [('e2e4',),('e7e5','g1f3'),('b8c6',)]:
        target=app.board.copy()
        for m in moves:target.push_uci(m)
        detected=app.match(render(target,white))
        assert detected is not None, moves
        for m in detected:app.board.push(m)
        assert app.board.fen()==target.fen(), (moves,detected)
print('Tracking synthetic board: OK (both orientations)')
for white in (True,False):
    app=App.__new__(App); app.orientation=white
    app.board=chess.Board()
    for uci in ('e2e4','e7e5'):app.board.push_uci(uci)
    app.templates=app.remap_templates(app.features(render(app.board,white),white),app.board)
    for sequence in [('g1f3',),('b8c6',),('f1c4','g8f6'),('d2d3',),('f8c5',)]:
        target=app.board.copy()
        for uci in sequence:target.push_uci(uci)
        found=app.match(render(target,white),app.board,app.templates,white)
        assert found, (white,sequence)
        for move in found:app.board.push(move)
        assert app.board.fen()==target.fen(), (white,sequence,found)
print('Tracking from midgame, alternating sides and skipped frames: OK')
