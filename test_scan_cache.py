import numpy as np
from PIL import Image, ImageDraw
from app import App, chess
from piece_recognizer import PieceRecognizer, board_tiles


def test_scan_cache():
    reader=PieceRecognizer()
    image=Image.open('reference_checkmate.png').convert('RGB')
    changed=image.copy()
    ImageDraw.Draw(changed).rectangle((4,4,12,12),fill=(90,130,45))
    for frame in (image,image,changed):
        actual=reader.scores(frame,False)
        for row,col,sample in board_tiles(frame):
            diff=np.abs(reader.samples-sample)
            distances=diff[:,0].mean(axis=(1,2))+diff[:,1].mean(axis=(1,2))
            expected={label:float(distances[indexes].min()) for label,indexes in reader.groups.items()}
            assert actual[chess.square(7-col,row)]==expected
        assert len(reader.tile_cache)<=256
    app=App.__new__(App); app.piece_reader=reader
    first=app.read_checkmate(image,True)
    assert first is not None
    expected=first.board_fen()
    first.clear_board()
    assert app.read_checkmate(image,True).board_fen()==expected
    assert app.read_checkmate(image,False).board_fen()!=expected


if __name__=='__main__':
    test_scan_cache()
    print('Exact frame and tile caches: OK')
