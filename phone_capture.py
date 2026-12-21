"""Locate the Phone Link screen window on Windows."""
import ctypes
from ctypes import wintypes
import os
import threading
import time
from PIL import Image


def phone_window():
    if os.name!='nt':return None
    user=ctypes.WinDLL('user32',use_last_error=True)
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    user.GetWindowThreadProcessId.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.DWORD)]
    user.GetWindowRect.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.RECT)]
    user.IsWindowVisible.argtypes=[wintypes.HWND]; user.IsIconic.argtypes=[wintypes.HWND]
    user.GetWindowTextLengthW.argtypes=[wintypes.HWND]
    user.GetWindowTextW.argtypes=[wintypes.HWND,wintypes.LPWSTR,ctypes.c_int]
    kernel.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD]; kernel.OpenProcess.restype=wintypes.HANDLE
    kernel.QueryFullProcessImageNameW.argtypes=[wintypes.HANDLE,wintypes.DWORD,wintypes.LPWSTR,ctypes.POINTER(wintypes.DWORD)]
    kernel.CloseHandle.argtypes=[wintypes.HANDLE]
    found=[]
    @ctypes.WINFUNCTYPE(wintypes.BOOL,wintypes.HWND,wintypes.LPARAM)
    def visit(hwnd,_):
        if not user.IsWindowVisible(hwnd) or user.IsIconic(hwnd):return True
        length=user.GetWindowTextLengthW(hwnd)
        if not length:return True
        title=ctypes.create_unicode_buffer(length+1); user.GetWindowTextW(hwnd,title,length+1)
        pid=wintypes.DWORD(); user.GetWindowThreadProcessId(hwnd,ctypes.byref(pid))
        handle=kernel.OpenProcess(0x1000,False,pid.value)
        if not handle:return True
        try:
            buf=ctypes.create_unicode_buffer(32768); size=wintypes.DWORD(len(buf))
            if not kernel.QueryFullProcessImageNameW(handle,0,buf,ctypes.byref(size)):return True
            process=os.path.basename(buf.value).lower()
        finally:kernel.CloseHandle(handle)
        name=title.value.strip().lower()
        phone_process=any(s in process for s in ('phoneexperiencehost','yourphone','phonelink'))
        phone_title=name in ('phone screen','màn hình điện thoại')
        if not (phone_process or phone_title) or name in ('phone link','your phone'):return True
        rect=wintypes.RECT()
        if not user.GetWindowRect(hwnd,ctypes.byref(rect)):return True
        w,h=rect.right-rect.left,rect.bottom-rect.top
        if w>=150 and h>=250:
            found.append((int(phone_title),w*h,{'hwnd':int(hwnd),'left':rect.left,'top':rect.top,'width':w,'height':h}))
        return True
    user.EnumWindows(visit,0)
    return max(found,key=lambda x:(x[0],x[1]))[2] if found else None


class WindowFrames:
    """Read frames of the Phone Link window even when another window covers it."""
    def __init__(self,target):
        try:
            from windows_capture import WindowsCapture
        except ImportError as exc:
            raise RuntimeError(
                'Thiếu thư viện windows-capture trong bản đóng gói; '
                'hãy tải lại bản release đầy đủ.') from exc
        self.hwnd=target['hwnd']
        self.origin=(target['left'],target['top']); self.latest=None; self.size=None
        self.resized=False; self.generation=0
        self.lock=threading.Lock(); self.ready=threading.Event(); self.closed=False
        self.capture=WindowsCapture(window_hwnd=target['hwnd'],cursor_capture=False,
                                   draw_border=False,minimum_update_interval=500)
        @self.capture.event
        def on_frame_arrived(frame,control):
            with self.lock:
                size=(frame.width,frame.height)
                self.latest=Image.frombytes('RGB',size,frame.frame_buffer.tobytes(),'raw','BGRX')
                if self.size is not None and size!=self.size:
                    # The user resized/moved Phone Link.  Keep capturing the
                    # same hwnd (covered or not) and flag it so the app
                    # relocates the board instead of demanding a restart.
                    self.resized=True; self.generation+=1
                self.size=size
            self.ready.set()
        @self.capture.event
        def on_closed():
            self.closed=True; self.ready.set()
        self.control=self.capture.start_free_threaded()
        if not self.ready.wait(8) or self.closed:
            self.close(); raise RuntimeError('Phone Link chưa cung cấp hình ảnh.')
    def frame(self):
        with self.lock:
            if self.closed or self.latest is None:raise RuntimeError('Cửa sổ Phone Link đã đóng.')
            if self.latest.size!=self.size:
                self.size=self.latest.size; self.resized=True; self.generation+=1
            return self.latest.copy()
    def update_origin(self,target):
        if target and target.get('hwnd')==getattr(self,'hwnd',None):
            self.origin=(target['left'],target['top'])
    def crop(self,area):
        x,y=self.origin; left=area['left']-x; top=area['top']-y
        return self.frame().crop((left,top,left+area['width'],top+area['height']))
    def close(self):
        if getattr(self,'control',None):
            try:self.control.stop()
            except Exception:pass
            self.control=None
