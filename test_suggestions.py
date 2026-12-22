import queue, time
from app import App, chess

class Value:
    def __init__(self,value=None):self.value=value
    def get(self):return self.value
    def configure(self,**kwargs):self.value=kwargs.get('text')

app=App.__new__(App)
app.white=Value(True); app.move=Value(); app.line=Value(); app.events=queue.Queue()
app.orientation=True
app.busy=False; app.pending=False; app.analyzed=None
app.engine=chess.engine.SimpleEngine.popen_uci('engine/stockfish/stockfish-windows-x86-64-universal.exe')
try:
    board=chess.Board(); app.analyze(board)
    fen,move,detail,best,request_id=app.events.get(timeout=15)
    assert best in board.legal_moves
    assert fen==board.fen() and move and detail
    app.busy=False; board.push_uci('e2e4'); app.analyze(board)
    assert app.events.empty() and not app.busy and app.move.value=='Chờ đối thủ'
    app.white.value=False; app.analyze(board)
    fen,move,detail,best,request_id=app.events.get(timeout=15)
    assert best in board.legal_moves
    assert fen==board.fen() and move and detail
    print('Own-color suggestions and Stockfish: OK')
finally:app.engine.quit()
