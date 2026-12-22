"""Read coordinate notation from the move bar above a Phone Link chessboard."""
import os
import re
import subprocess
import tempfile
import logging
import sys
from PIL import Image, ImageOps, ImageStat

ROOT = os.path.dirname(os.path.abspath(__file__))
BUNDLE_ROOT = getattr(sys, '_MEIPASS', ROOT)


def strip_box(board_box):
    x, y, x2, _ = board_box
    size = x2 - x
    return (round(x-.055*size), round(y-.66*size), round(x+1.055*size), round(y-.54*size))


def parse_row(text,expected=None):
    text = text.lower().replace('–', '-').replace('—', '-').replace('→', '-')
    # Windows OCR sometimes reads the rank 5 as the letter S.
    text = re.sub(r'([a-h])s(?=[^a-z0-9]|$)', r'\g<1>5', text)
    matches = list(re.finditer(r'(?<![a-z0-9])([a-h][1-8])\s*[-x: ]?\s*([a-h][1-8])(?![a-z0-9])', text))
    if not matches or len(matches) > 2:
        return None
    number = re.search(r'(\d{1,3})\s*[.)]', text[:matches[0].start()])
    n = int(number.group(1)) if number else expected or 1
    if not 1 <= n <= 999:
        return None
    return n, [m.group(1)+m.group(2) for m in matches]


def read_row(image,debug=False,expected=None):
    if os.name != 'nt':
        return None
    # The Checkmate move bar has pale text on blue. Remove the navigation
    # buttons and make the letters dark on a white background for Windows OCR.
    w,h=image.size
    gray=ImageOps.grayscale(image.crop((round(w*.067),round(h*.075),round(w*.45),round(h*.64))))
    gray=gray.point(lambda value: 0 if value>155 else 255)
    gray = gray.resize((gray.width*4, gray.height*4), Image.Resampling.LANCZOS)
    with tempfile.TemporaryDirectory(prefix='stockfish_moves_') as folder:
        path = os.path.join(folder, 'moves.png')
        gray.save(path)
        env = os.environ.copy(); env['STOCKFISH_OCR_IMAGE'] = path
        ocr_script = os.path.join(BUNDLE_ROOT, 'windows_ocr.ps1')
        if not os.path.exists(ocr_script):
            logging.warning('Missing windows_ocr.ps1 at %s', ocr_script)
            return None
        with open(ocr_script, encoding='utf-8') as f:
            script = f.read()
        try:
            result = subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-Command', script],
                                    capture_output=True, timeout=12, env=env,
                                    creationflags=subprocess.CREATE_NO_WINDOW)
        except (OSError, subprocess.TimeoutExpired):return None
    if result.returncode:
        if debug:logging.info('Windows OCR error: %s',result.stderr.decode('utf-8',errors='replace')[:300])
        return None
    text=result.stdout.decode('utf-8-sig', errors='replace')
    if debug:logging.info('Move OCR: %r',text[:150])
    return parse_row(text,expected)


def infer_bottom(image):
    """Compare the two back ranks when the pieces have contrasting colors."""
    cell=image.width/8; means=[]
    for row in (0,7):
        values=[]
        for col in range(8):
            tile=image.crop((round((col+.25)*cell),round((row+.2)*cell),
                             round((col+.75)*cell),round((row+.8)*cell)))
            values.append(ImageStat.Stat(ImageOps.grayscale(tile)).mean[0])
        means.append(sum(values)/len(values))
    delta=means[1]-means[0]
    return delta>0 if abs(delta)>=12 else None


def extend_history(row, history):
    """Return legal coordinate moves from the start, or None for an unreadable row."""
    import chess
    if not row:return None
    number, moves=row; start=(number-1)*2
    if start>len(history):return None
    board=chess.Board(); result=[]
    try:
        for uci in list(history[:start])+moves:
            move=chess.Move.from_uci(uci)
            if move not in board.legal_moves and board.piece_type_at(move.from_square)==chess.PAWN and chess.square_rank(move.to_square) in (0,7):
                move=chess.Move(move.from_square,move.to_square,promotion=chess.QUEEN)
            if move not in board.legal_moves:return None
            board.push(move); result.append(move.uci())
    except ValueError:return None
    common=min(len(result),len(history))
    if result[:common]!=history[:common]:
        return result if start==0 else None
    return list(history) if len(result)<len(history) else result
