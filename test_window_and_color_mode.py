import ctypes
from ctypes import wintypes

from app import App
import phone_capture
from phone_capture import is_phone_screen_window
from unittest.mock import patch


class Variable:
    def __init__(self, value):
        self.value = value

    def get(self):
        return self.value

    def set(self, value):
        self.value = value


class Widget:
    def configure(self, **kwargs):
        self.__dict__.update(kwargs)


def test_phone_screen_window_match_is_specific():
    assert is_phone_screen_window('Phone screen')
    assert is_phone_screen_window(' Màn hình điện thoại ')
    assert not is_phone_screen_window('Phone Link')


def test_phone_window_enumeration_returns_exact_title():
    class ApiCall:
        def __init__(self, callback):
            self.callback = callback

        def __call__(self, *args):
            return self.callback(*args)

    user = type('User32', (), {})()
    user.IsWindowVisible = ApiCall(lambda hwnd: True)
    user.IsIconic = ApiCall(lambda hwnd: False)
    user.GetWindowTextLengthW = ApiCall(lambda hwnd: len('Phone screen'))
    user.GetWindowTextW = ApiCall(lambda hwnd, buffer, size: setattr(buffer, 'value', 'Phone screen'))
    user.GetWindowThreadProcessId = ApiCall(lambda hwnd, pid_ptr: 0)
    user.ShowWindow = ApiCall(lambda hwnd, command: None)

    dimensions = {'width': 100, 'height': 200}

    def get_rect(hwnd, rect_ptr):
        rect = ctypes.cast(rect_ptr, ctypes.POINTER(wintypes.RECT)).contents
        rect.left, rect.top = 10, 20
        rect.right = rect.left + dimensions['width']
        rect.bottom = rect.top + dimensions['height']
        return True

    user.GetWindowRect = ApiCall(get_rect)
    user.EnumWindows = ApiCall(lambda callback, param: callback(101, param))

    kernel = type('Kernel32', (), {})()
    kernel.OpenProcess = ApiCall(lambda access, inherit, pid: None)
    kernel.QueryFullProcessImageNameW = ApiCall(lambda handle, flags, buffer, size: False)
    kernel.CloseHandle = ApiCall(lambda handle: None)

    def load_library(name, **kwargs):
        return user if name == 'user32' else kernel

    with patch.object(phone_capture.ctypes, 'WinDLL', side_effect=load_library):
        assert phone_capture.phone_window() == {
            'hwnd': 101, 'left': 10, 'top': 20, 'width': 100, 'height': 200
        }
        dimensions.update(width=400, height=700)
        assert phone_capture.phone_window() == {
            'hwnd': 101, 'left': 10, 'top': 20, 'width': 400, 'height': 700
        }
        dimensions.update(width=0, height=200)
        assert phone_capture.phone_window() is None


def test_phone_window_finds_and_restores_phone_link_host():
    class ApiCall:
        def __init__(self, callback):
            self.callback = callback

        def __call__(self, *args):
            return self.callback(*args)

    titles = {101: 'Phone Link', 202: 'Tivi của bạn đã bị Hack!'}
    process_ids = {101: 42, 202: 43}
    process_paths = {
        42: r'C:\Windows\PhoneExperienceHost.exe',
        43: r'C:\Windows\YourPhoneAppProxyHost.exe',
    }
    rectangles = {
        101: (0, 0, 1152, 664),
        202: (844, 51, 1234, 905),
    }
    user = type('User32', (), {})()
    user.IsWindowVisible = ApiCall(lambda hwnd: True)
    user.IsIconic = ApiCall(lambda hwnd: True)
    user.GetWindowTextLengthW = ApiCall(lambda hwnd: len(titles[hwnd]))
    user.GetWindowTextW = ApiCall(
        lambda hwnd, buffer, size: setattr(buffer, 'value', titles[hwnd]))
    user.GetWindowThreadProcessId = ApiCall(
        lambda hwnd, pid_ptr: setattr(
            ctypes.cast(pid_ptr, ctypes.POINTER(wintypes.DWORD)).contents,
            'value', process_ids[hwnd]))
    restored = []
    user.ShowWindow = ApiCall(lambda hwnd, command: restored.append((hwnd, command)))

    def get_rect(hwnd, rect_ptr):
        rect = ctypes.cast(rect_ptr, ctypes.POINTER(wintypes.RECT)).contents
        rect.left, rect.top, rect.right, rect.bottom = rectangles[hwnd]
        return True

    user.GetWindowRect = ApiCall(get_rect)

    def enum_windows(callback, param):
        callback(101, param)
        callback(202, param)
        return True

    user.EnumWindows = ApiCall(enum_windows)

    kernel = type('Kernel32', (), {})()
    kernel.OpenProcess = ApiCall(lambda access, inherit, pid: pid)
    kernel.QueryFullProcessImageNameW = ApiCall(
        lambda handle, flags, buffer, size: setattr(
            buffer, 'value', process_paths[handle]) or True)
    kernel.CloseHandle = ApiCall(lambda handle: None)

    def load_library(name, **kwargs):
        return user if name == 'user32' else kernel

    with patch.object(phone_capture.ctypes, 'WinDLL', side_effect=load_library):
        assert phone_capture.phone_window() == {
            'hwnd': 202, 'left': 844, 'top': 51, 'width': 390, 'height': 854
        }
    assert restored == [(202, 9)]


def test_color_mode_has_three_exclusive_choices():
    app = App.__new__(App)
    app.color_mode = Variable('white')
    app.auto_color = Variable(True)
    app.white = Variable(False)
    app.tracking_id = 0
    app.stop_tracking = lambda **kwargs: None
    app.manual_selection = True
    app.area = {'left': 1}
    app.templates = {'sample': 1}
    app.orientation = True
    app.analyzed = 'old'
    app.selected = 1
    app.move = Widget()
    app.line = Widget()
    app.status = Widget()
    app.draw = lambda: None
    app.engine = None
    app.puzzle_active = False

    for mode, expected_side, expected_auto in (
            ('white', True, False), ('black', False, False), ('auto', False, True)):
        app.color_mode.set(mode)
        app.change_color_mode()
        assert app.white.get() is expected_side
        assert app.auto_color.get() is expected_auto
        assert app.orientation is expected_side
        assert app.area is None and app.templates == {}
        assert app.status.text.startswith('Đã chọn')

    app_src = open('app.py', encoding='utf-8').read()
    assert "('Trắng','white')" in app_src and "('Đen','black')" in app_src
    assert "('Tự động','auto')" in app_src
    assert "text='Auto'" not in app_src


def test_phone_link_error_has_user_facing_guidance():
    from app import friendly_error

    message = friendly_error('phone_missing', 'Đồng bộ thế cờ')
    assert 'Phone screen' in message
    assert 'recognition.log' in message


if __name__ == '__main__':
    test_phone_screen_window_match_is_specific()
    test_phone_window_enumeration_returns_exact_title()
    test_phone_window_finds_and_restores_phone_link_host()
    test_color_mode_has_three_exclusive_choices()
    test_phone_link_error_has_user_facing_guidance()
    print('Phone screen matching, color options, and user-facing errors: OK')
