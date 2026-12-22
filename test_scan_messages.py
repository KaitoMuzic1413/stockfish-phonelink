import queue
import time
from types import SimpleNamespace
from app import App, scan_message


class Status:
    def __init__(self):self.text=''
    def configure(self,**kwargs):self.text=kwargs['text']


def test_scan_messages_and_recovery():
    app=App.__new__(App)
    app.running=True; app.status=Status(); app.tracking_paused=False
    app.draw=lambda:None
    app.sync_signature=None; app.sync_count=0
    app.scan_problem_message=''
    app.set_scan_problem('phone_missing')
    assert 'Không thấy cửa sổ Phone Link' in app.status.text
    app.receive_checkmate({'problem':'board_missing'})
    assert 'Đang xác nhận' in app.status.text
    app.board_unavailable_since=time.monotonic()-3
    app.receive_checkmate({'problem':'board_missing'})
    assert 'Không thấy bàn cờ' in app.status.text and app.tracking_paused
    app.receive_checkmate({'problem':'board_unreadable'})
    assert 'chưa đọc được' in app.status.text
    app.set_scan_problem('capture_error','capture failed')
    assert 'capture failed' in app.status.text
    app.set_scan_problem()
    assert app.scan_problem_message=='' and 'Đang theo dõi' in app.status.text
    assert 'Phone Link' in scan_message('phone_missing')


if __name__=='__main__':
    test_scan_messages_and_recovery()
    print('Scan messages and recovery: OK')
