"""Locate the Phone Link screen window on Windows."""
import ctypes
from ctypes import wintypes
import os
import threading
import time
from PIL import Image

PHONE_SCREEN_TITLES = frozenset(('phone screen', 'màn hình điện thoại'))
PHONE_LINK_PROCESS_PRIORITIES = {
    'yourphoneappproxyhost.exe': 2,
    'phoneexperiencehost.exe': 1,
    'yourphone.exe': 1,
    'phonelink.exe': 1,
}


def is_phone_screen_window(title):
    """Match the exact Phone screen caption, independent of its Windows host."""
    normalized_title = title.strip().casefold()
    return normalized_title in PHONE_SCREEN_TITLES


def _phone_link_process_priority(hwnd, user, kernel):
    pid = wintypes.DWORD()
    user.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    handle = kernel.OpenProcess(0x1000, False, pid.value)
    if not handle:
        return 0
    try:
        path = ctypes.create_unicode_buffer(32768)
        size = wintypes.DWORD(len(path))
        if not kernel.QueryFullProcessImageNameW(handle, 0, path, ctypes.byref(size)):
            return 0
        return PHONE_LINK_PROCESS_PRIORITIES.get(os.path.basename(path.value).casefold(), 0)
    finally:
        kernel.CloseHandle(handle)


def phone_window():
    if os.name!='nt':return None
    user=ctypes.WinDLL('user32',use_last_error=True)
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    user.GetWindowThreadProcessId.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.DWORD)]
    user.GetWindowRect.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.RECT)]
    user.IsWindowVisible.argtypes=[wintypes.HWND]; user.IsIconic.argtypes=[wintypes.HWND]
    user.GetWindowTextLengthW.argtypes=[wintypes.HWND]
    user.GetWindowTextW.argtypes=[wintypes.HWND,wintypes.LPWSTR,ctypes.c_int]
    user.ShowWindow.argtypes=[wintypes.HWND,ctypes.c_int]
    kernel.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD]; kernel.OpenProcess.restype=wintypes.HANDLE
    kernel.QueryFullProcessImageNameW.argtypes=[wintypes.HANDLE,wintypes.DWORD,wintypes.LPWSTR,ctypes.POINTER(wintypes.DWORD)]
    kernel.CloseHandle.argtypes=[wintypes.HANDLE]
    found=[]
    @ctypes.WINFUNCTYPE(wintypes.BOOL,wintypes.HWND,wintypes.LPARAM)
    def visit(hwnd,_):
        if not user.IsWindowVisible(hwnd):return True
        length=user.GetWindowTextLengthW(hwnd)
        if not length:return True
        title=ctypes.create_unicode_buffer(length+1); user.GetWindowTextW(hwnd,title,length+1)
        screen_title=is_phone_screen_window(title.value)
        process_priority=0 if screen_title else _phone_link_process_priority(hwnd,user,kernel)
        if not screen_title and not process_priority:return True
        rect=wintypes.RECT()
        if not user.GetWindowRect(hwnd,ctypes.byref(rect)):return True
        w,h=rect.right-rect.left,rect.bottom-rect.top
        if w>0 and h>0:
            found.append((int(screen_title),process_priority,w*h,int(hwnd),
                          {'hwnd':int(hwnd),'left':rect.left,'top':rect.top,'width':w,'height':h}))
        return True
    user.EnumWindows(visit,0)
    if not found:return None
    target=max(found,key=lambda x:(x[0],x[1],x[2]))[4]
    hwnd=target['hwnd']
    if user.IsIconic(hwnd):
        user.ShowWindow(hwnd,9)
        rect=wintypes.RECT()
        if not user.GetWindowRect(hwnd,ctypes.byref(rect)):return None
        w,h=rect.right-rect.left,rect.bottom-rect.top
        if w<=0 or h<=0:return None
        target.update(left=rect.left,top=rect.top,width=w,height=h)
    return target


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
                                   draw_border=False,minimum_update_interval=150)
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
