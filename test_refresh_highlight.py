import sys
sys.path.insert(0,'vendor')
import chess
from app import App


class Canvas:
    def __init__(self):self.rectangles=[]
    def delete(self,*args):pass
    def winfo_width(self):return 600
    def winfo_height(self):return 600
    def create_rectangle(self,*args,**kw):self.rectangles.append((args,kw))
    def create_text(self,*args,**kw):pass
    def create_oval(self,*args,**kw):pass


app=App.__new__(App)
app.board=chess.Board(); app.orientation=True; app.selected=None
app.muted='#ffffff'; app.tracking_paused=False
app.suggested_move=chess.Move.from_uci('e2e4'); app.suggestion_fen=app.board.fen()
for orientation in (True,False):
    app.orientation=orientation
    canvas=Canvas(); app.draw_on(canvas)
    colors=[kw.get('outline') for _,kw in canvas.rectangles]
    assert colors.count('#f5bb32')==1 and colors.count('#48bfe3')==1
app.tracking_paused=True
canvas=Canvas(); app.draw_on(canvas)
assert all(kw.get('outline')!='#f5bb32' for _,kw in canvas.rectangles)
app.tracking_paused=False; app.board.push_uci('e2e4')
canvas=Canvas(); app.draw_on(canvas)
assert all(kw.get('outline')!='#f5bb32' for _,kw in canvas.rectangles)
print('Suggestion squares, orientation, paused and stale states: OK')

from PIL import Image
import queue
from types import SimpleNamespace

image=Image.open('reference_checkmate.png').convert('RGB')
class Frames:
    origin=(0,0); hwnd=1; resized=False
    def frame(self):return image.copy()
    def update_origin(self,target):pass
    def close(self):pass
import app as app_module
app_module.phone_window=lambda:{'hwnd':1,'left':0,'top':0,
                                'width':image.width,'height':image.height}
class Root:
    def after(self,*args):pass
app=App.__new__(App)
app.running=True; app.mode='checkmate'; app.refreshing=False
app.tracking_paused=False; app.analysis_id=0; app.tracking_id=1
app.refresh_events=queue.Queue(); app.phone_frames=Frames()
app.area={'left':0,'top':0,'width':image.width,'height':image.height}
app.orientation=True; app.piece_reader=None; app.root=Root()
app.board=chess.Board('6k1/2p1q2p/1p4pB/p2pr3/3P2Q1/3P2PP/5P2/6K1 w - - 0 34')
app.draw=lambda:None
app.fen=SimpleNamespace(set=lambda value:None)
app.update_history=lambda:None
app.busy=True
app.white=SimpleNamespace(set=lambda value:None,get=lambda:True)
app.move=SimpleNamespace(configure=lambda **kw:None)
app.line=SimpleNamespace(configure=lambda **kw:None)
app.set_scan_problem=lambda *args:None
app.analyze=lambda board:None
app.cancel_analysis=lambda:None
app.scan_inflight=None; app.next_scan_at=0
app.refresh_position()
event=app.refresh_events.get(timeout=10); app.refresh_events.put(event)
app.receive_refresh()
# Refresh adopts the current Phone Link position immediately.
assert not app.refreshing and not app.tracking_paused and event[1] is not None
assert app.last_moves[chess.BLACK].startswith('Xe e2 lên e5')
assert app.board.turn==chess.WHITE
scans=[]
app.tick=lambda token:scans.append(token)
app.ensure_tracking(); app.ensure_tracking()
assert scans==[app.tracking_id,app.tracking_id]
app.scan_inflight=app.tracking_id
app.ensure_tracking()
assert len(scans)==2
print('Refresh reads a fresh frame and updates the board: OK')
