from PIL import Image, ImageDraw
from app import chess
from piece_recognizer import board_visible, legal_position_from_scores


def test_tracking_recovery():
    image=Image.open('reference_checkmate.png').convert('RGB')
    highlighted=image.copy()
    draw=ImageDraw.Draw(highlighted)
    for x in (0,1):
        draw.rectangle((x*image.width//8,0,(x+1)*image.width//8-1,image.height//8-1),
                       fill=(210,210,55))
    assert board_visible(highlighted)
    covered=image.copy()
    ImageDraw.Draw(covered).rectangle((0,0,image.width//3,image.height//3),fill=(45,45,45))
    assert not board_visible(covered)

    start=chess.Board(); target=start.copy(); target.push_uci('e2e4')
    def scores_for(board):
        return {s:{symbol:(0.0 if symbol==(p.symbol() if (p:=board.piece_at(s)) else '.') else .3)
                   for symbol in '.PNBRQKpnbrqk'} for s in chess.SQUARES}
    scores=scores_for(target)
    # One ambiguous destination would be misclassified by independent decoding.
    scores[chess.E4]['.']=0
    scores[chess.E4]['P']=.05
    found=legal_position_from_scores(scores,start)
    assert found and found.board_fen()==target.board_fen()
    scores[chess.E4]['P']=.5
    assert legal_position_from_scores(scores,start) is None


if __name__=='__main__':
    test_tracking_recovery()
    print('Highlighted squares and legal-position recovery: OK')
