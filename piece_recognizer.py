"""Recognize Checkmate's green chessboard from labelled reference images."""
from pathlib import Path
from collections import OrderedDict
from threading import Lock
import sys
import numpy as np
from PIL import Image
import chess

ROOT = Path(app_root() if 'app_root' in globals() else (Path(sys.executable).parent if getattr(sys, 'frozen', False) else Path(__file__).resolve().parent))
ASSET_ROOT = Path(getattr(sys, '_MEIPASS', ROOT))
REFERENCES = (
    ('reference_opening.png', 'r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R'),
    ('reference_checkmate.png', '6k1/2p1q2p/1p4pB/p2pr3/3P2Q1/3P2PP/5P2/6K1'),
)


def tile_features(tile):
    # The green background has a strong green channel. Pieces are nearly
    # grayscale. Suppress the grass texture and retain piece shading.
    rgb = np.asarray(tile.convert('RGB').resize((40, 40), Image.Resampling.LANCZOS),
                     dtype=np.float32)
    rgb = rgb[3:-3, 3:-3]
    r, g, b = rgb.transpose(2, 0, 1)
    alpha = np.clip((28 - (g - np.maximum(r, b))) / 22, 0, 1)
    gray = (r + g + b) / 3
    return np.stack((alpha, alpha * (gray - 110) / 110))


def board_crops(image):
    w, h = image.size
    for row in range(8):
        for col in range(8):
            box = (round(col*w/8), round(row*h/8),
                   round((col+1)*w/8), round((row+1)*h/8))
            yield row, col, image.crop(box)


def board_tiles(image):
    for row,col,tile in board_crops(image):
        yield row,col,tile_features(tile)


class PieceRecognizer:
    def __init__(self):
        labels, samples = [], []
        for filename, fen in REFERENCES:
            try:
                with Image.open(ASSET_ROOT / filename) as image:
                    board = chess.Board(fen + ' w - - 0 1')
                    for row, col, sample in board_tiles(image):
                        piece = board.piece_at(chess.square(col, 7-row))
                        labels.append(piece.symbol() if piece else '.')
                        samples.append(sample)
            except OSError:
                continue
        if not samples:
            raise RuntimeError('Thiếu ảnh mẫu nhận diện Checkmate.')
        self.samples = np.asarray(samples)
        self.groups = {label: np.flatnonzero(np.asarray(labels) == label)
                       for label in set(labels)}
        self.tile_cache=OrderedDict()
        self.cache_lock=Lock()

    def scores(self, image, white_bottom=True):
        result = {}
        for row, col, tile in board_crops(image.convert('RGB')):
            # Reuse exact pixel matches across frames. Keep the cache bounded.
            key=(tile.size,tile.tobytes())
            with self.cache_lock:
                scores=self.tile_cache.get(key)
                if scores is not None:self.tile_cache.move_to_end(key)
            if scores is None:
                sample=tile_features(tile)
                diff=np.abs(self.samples-sample)
                distances=diff[:,0].mean(axis=(1,2))+diff[:,1].mean(axis=(1,2))
                scores={label:float(distances[indexes].min())
                        for label,indexes in self.groups.items()}
                with self.cache_lock:
                    self.tile_cache[key]=scores
                    self.tile_cache.move_to_end(key)
                    while len(self.tile_cache)>256:self.tile_cache.popitem(last=False)
            sq = chess.square(col, 7-row) if white_bottom else chess.square(7-col, row)
            result[sq]=scores.copy()
        return result

    def read(self, image, white_bottom=True):
        scores = self.scores(image, white_bottom)
        board = chess.Board(None)
        margins = {}
        for sq, options in scores.items():
            ranked = sorted(options.items(), key=lambda x: x[1])
            symbol, loss = ranked[0]
            margins[sq] = ranked[1][1] - loss
            if symbol != '.':
                board.set_piece_at(sq, chess.Piece.from_symbol(symbol))
        return board, margins, scores


def is_green_board(image):
    a = np.asarray(image.convert('RGB'), dtype=np.float32)
    r, g, b = a.transpose(2, 0, 1)
    green = (g > r * 1.10) & (g > b * 1.15)
    return float(green.mean()) > .45


def board_visible(image):
    """Reject covered or missing squares before attempting recognition."""
    a = np.asarray(image.convert('RGB'), dtype=np.float32)
    r, g, b = a.transpose(2, 0, 1)
    green = (g > r * 1.10) & (g > b * 1.15)
    # Last-move highlights replace the green background on individual squares.
    highlight = (r > g*.76) & (g > b*1.35) & (r > b*1.4)
    h, w = green.shape
    background = green | highlight
    coverage = [background[round(y*h/8):round((y+1)*h/8),
                           round(x*w/8):round((x+1)*w/8)].mean()
                for y in range(8) for x in range(8)]
    return green.mean() > .45 and min(coverage) > .20


def legal_position_from_scores(scores, current):
    """Resolve uncertain squares using positions reachable in at most two plies."""
    minimum={s: min(options.values()) for s,options in scores.items()}
    ranked={}
    def consider(board):
        key=board.board_fen()
        if key in ranked:return
        excess=[scores[s].get(p.symbol() if (p:=board.piece_at(s)) else '.',1.0)-minimum[s]
                for s in chess.SQUARES]
        ranked[key]=(sum(excess),max(excess),board.copy(stack=False))
    probe=current.copy(stack=False)
    consider(probe)
    for first in list(probe.legal_moves):
        probe.push(first); consider(probe)
        for second in list(probe.legal_moves):
            probe.push(second); consider(probe); probe.pop()
        probe.pop()
    choices=sorted(ranked.values(),key=lambda item:item[0])
    if not choices:return None
    cost,worst,best=choices[0]
    # Require evidence across the board and separation from the next position.
    if worst>.12 or cost>.30 or (len(choices)>1 and choices[1][0]-cost<.08):
        return None
    return best


def highlighted_squares(image, white_bottom=True):
    a = np.asarray(image.convert('RGB'), dtype=np.float32)
    r, g, b = a.transpose(2, 0, 1)
    yellow = (r > g*.76) & (g > b*1.35) & (r > b*1.4)
    h, w = yellow.shape
    squares = []
    for y in range(8):
        for x in range(8):
            tile = yellow[round(y*h/8):round((y+1)*h/8),
                          round(x*w/8):round((x+1)*w/8)]
            if tile.mean() > .45:
                squares.append(chess.square(x, 7-y) if white_bottom else chess.square(7-x, y))
    return squares


def last_move_from_highlights(board, image, white_bottom=True):
    """Return (color, move, original piece type) from the last-move squares."""
    squares = highlighted_squares(image, white_bottom)
    occupied = [s for s in squares if board.piece_at(s)]
    if len(squares) == 2 and len(occupied) == 1:
        target=occupied[0]; source=next(s for s in squares if s!=target)
        piece=board.piece_at(target)
        dx=abs(chess.square_file(target)-chess.square_file(source))
        dy=chess.square_rank(target)-chess.square_rank(source)
        kind=piece.piece_type
        if kind==chess.PAWN:
            valid=(dy==(1 if piece.color else -1) and dx<=1) or (dx==0 and dy==(2 if piece.color else -2))
        elif kind==chess.KNIGHT:valid=sorted((dx,abs(dy)))==[1,2]
        elif kind==chess.KING:valid=max(dx,abs(dy))==1
        elif kind==chess.BISHOP:valid=dx==abs(dy) and dx>0
        elif kind==chess.ROOK:valid=(dx==0 or dy==0) and source!=target
        else:valid=(dx==abs(dy) or dx==0 or dy==0) and source!=target
        if valid and not (chess.between(source,target) & board.occupied):
            return piece.color,chess.Move(source,target),kind
        # A promoted piece may have arrived on the last rank as a pawn.
        if (kind in (chess.QUEEN,chess.ROOK,chess.BISHOP,chess.KNIGHT)
                and chess.square_rank(target)==(7 if piece.color else 0)
                and dy==(1 if piece.color else -1) and dx<=1):
            return piece.color,chess.Move(source,target,promotion=kind),chess.PAWN
    if len(squares) == 4:
        kings = [s for s in occupied if board.piece_type_at(s) == chess.KING]
        if len(kings) == 1:
            target=kings[0]; color=board.piece_at(target).color
            rank=0 if color else 7; source=chess.square(4,rank)
            if (source in squares and not board.piece_at(source)
                    and chess.square_rank(target)==rank and chess.square_file(target) in (2,6)):
                return color,chess.Move(source,target),chess.KING
    return None


def infer_turn(board, image, white_bottom):
    last=last_move_from_highlights(board,image,white_bottom)
    return not last[0] if last else None
