import queue
import threading
from types import SimpleNamespace
from app import App, chess


def test_cancel_analysis():
    started=threading.Event(); stopped=threading.Event()
    class Search:
        info={}
        def wait(self):assert stopped.wait(5)
        def stop(self):stopped.set()
    class Engine:
        def analysis(self,*args):
            started.set()
            return Search()
    app=App.__new__(App)
    app.engine=Engine(); app.white=SimpleNamespace(get=lambda:True)
    app.move=app.line=SimpleNamespace(configure=lambda **kwargs:None)
    app.events=queue.Queue(); app.busy=False; app.pending=False
    app.orientation=True; app.analysis_id=0
    app.analyze(chess.Board())
    assert started.wait(5)
    app.cancel_analysis()
    event=app.events.get(timeout=5)
    assert stopped.is_set() and event[-1]!=app.analysis_id


if __name__=='__main__':
    test_cancel_analysis()
    print('Obsolete engine search cancellation: OK')
