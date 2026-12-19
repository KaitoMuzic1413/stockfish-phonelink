"""Recognize Checkmate's green chessboard from labelled reference images."""
from pathlib import Path
import numpy as np
from PIL import Image
import chess

ROOT = Path(__file__).resolve().parent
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


def board_tiles(image):
    w, h = image.size
    for row in range(8):
        for col in range(8):
            box = (round(col*w/8), round(row*h/8),
                   round((col+1)*w/8), round((row+1)*h/8))
            yield row, col, tile_features(image.crop(box))


class PieceRecognizer:
    def __init__(self):
        labels, samples = [], []
        for filename, fen in REFERENCES:
            try:
                with Image.open(ROOT / filename) as image:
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

    def scores(self, image, white_bottom=True):
        result = {}
        for row, col, sample in board_tiles(image):
            # Compare each square independently of the move history.
            diff = np.abs(self.samples - sample)
            distances = (diff[:, 0].mean(axis=(1, 2))
                         + diff[:, 1].mean(axis=(1, 2)))
            sq = chess.square(col, 7-row) if white_bottom else chess.square(7-col, row)
            result[sq] = {label: float(distances[indexes].min())
                          for label, indexes in self.groups.items()}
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
    h, w = green.shape
    coverage = [green[round(y*h/8):round((y+1)*h/8),
                      round(x*w/8):round((x+1)*w/8)].mean()
                for y in range(8) for x in range(8)]
    return green.mean() > .45 and min(coverage) > .20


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


def infer_turn(board, image, white_bottom):
    squares = highlighted_squares(image, white_bottom)
    occupied = [s for s in squares if board.piece_at(s)]
    if len(squares) == 2 and len(occupied) == 1:
        return not board.piece_at(occupied[0]).color
    if len(squares) == 4:
        kings = [s for s in occupied if board.piece_type_at(s) == chess.KING]
        if len(kings) == 1:
            return not board.piece_at(kings[0]).color
    return None
