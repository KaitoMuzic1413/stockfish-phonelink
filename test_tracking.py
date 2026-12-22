import json
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0,'vendor')
import app as app_module
from app import App, chess
from PIL import Image, ImageDraw, ImageFont
from board_locator import inspect_start

font=ImageFont.truetype('C:/Windows/Fonts/seguisym.ttf',48)
symbols=dict(zip('KQRBNPkqrbnp','♔♕♖♗♘♙♚♛♜♝♞♟'))
def render(board,white=True,palette=('#f0d9b5','#b58863')):
    im=Image.new('RGB',(512,512)); d=ImageDraw.Draw(im)
    for r in range(8):
        for c in range(8):
            x,y=c*64,r*64
            d.rectangle((x,y,x+63,y+63),fill=palette[(r+c)%2])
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

for palette in (('#d9e8f5','#527899'),('#eee9dc','#77716a'),
                ('#efc7e4','#965c8b')):
    start=render(chess.Board(),palette=palette)
    assert inspect_start(start)[0]
    app=App.__new__(App); app.orientation=True; app.board=chess.Board()
    app.templates=app.features(start)
    target=app.board.copy(); target.push_uci('e2e4')
    assert app.match(render(target,palette=palette))==[chess.Move.from_uci('e2e4')]
print('Theme color calibration: OK')

with tempfile.TemporaryDirectory() as temp:
    sample_path=Path(temp)/'theme-sample.png'
    render(chess.Board(),palette=('#d9e8f5','#527899')).save(sample_path)
    old_data_root=app_module.DATA_ROOT
    old_open_dialog=app_module.filedialog.askopenfilename
    old_locator=app_module.locate_board
    try:
        app_module.DATA_ROOT=temp
        app_module.filedialog.askopenfilename=lambda **kwargs:str(sample_path)
        app_module.locate_board=lambda image:None
        status={}
        app=App.__new__(App)
        app.root=object(); app.running=False; app.detecting=False
        app.board=chess.Board(); app.orientation=True
        app.template_orientation=True; app.template_fen=chess.STARTING_FEN
        app.status=SimpleNamespace(configure=lambda **kwargs:status.update(kwargs))
        app.add_theme_sample()
        profile=json.loads((Path(temp)/'board_profile.json').read_text())
        assert profile['template_fen']==chess.STARTING_FEN
        assert profile['template_orientation'] is True
        assert len(app.templates)==64
        assert 'Đã thêm ảnh mẫu' in status['text']
    finally:
        app_module.DATA_ROOT=old_data_root
        app_module.filedialog.askopenfilename=old_open_dialog
        app_module.locate_board=old_locator
print('Theme sample import: OK')
