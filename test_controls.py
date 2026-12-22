import sys
sys.path.insert(0,'vendor')
from app import App


class Button:
    def configure(self,**kwargs):self.__dict__.update(kwargs)


app=App.__new__(App)
app.start_button=Button(); app.stop_button=Button()
for running,detecting,start,stop in [
    (False,False,'normal','disabled'),
    (False,True,'disabled','normal'),
    (True,False,'disabled','normal'),
]:
    app.running=running; app.detecting=detecting
    app.update_tracking_buttons()
    assert (app.start_button.state,app.stop_button.state)==(start,stop)
print('Start and stop button states: OK')
