from __future__ import annotations

from dataclasses import dataclass
from typing import Any


SYSTEM_WINDOW_CLASSES = {
    "Shell_TrayWnd",
    "Shell_SecondaryTrayWnd",
    "Progman",
    "WorkerW",
    "Button",
    "DV2ControlHost",
}

PREFERRED_SECOND_MONITOR_TERMS = ("samsung", "hdmi")


@dataclass(frozen=True)
class MonitorInfo:
    index: int
    x: int
    y: int
    width: int
    height: int
    name: str
    is_primary: bool


@dataclass(frozen=True)
class WindowRect:
    left: int
    top: int
    right: int
    bottom: int

    @property
    def width(self) -> int:
        return max(1, self.right - self.left)

    @property
    def height(self) -> int:
        return max(1, self.bottom - self.top)

    @property
    def center(self) -> tuple[int, int]:
        return (self.left + self.width // 2, self.top + self.height // 2)


def _require_win32() -> Any:
    try:
        import win32gui  # type: ignore[import-not-found]
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError("Windows window API is unavailable. Install pywin32 on Windows.") from exc
    return win32gui


def _root_hwnd(win32gui: Any, hwnd: int) -> int:
    hwnd = int(hwnd)
    try:
        root = int(win32gui.GetAncestor(hwnd, 2))
    except Exception:
        root = 0
    return root or hwnd


def get_monitors() -> list[dict[str, Any]]:
    try:
        from screeninfo import get_monitors as read_monitors  # type: ignore[import-not-found]
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError("Monitor API is unavailable. Install screeninfo.") from exc

    monitors: list[MonitorInfo] = []
    for index, monitor in enumerate(read_monitors()):
        monitors.append(
            MonitorInfo(
                index=index,
                x=int(monitor.x),
                y=int(monitor.y),
                width=int(monitor.width),
                height=int(monitor.height),
                name=str(getattr(monitor, "name", "") or f"Monitor {index + 1}"),
                is_primary=bool(getattr(monitor, "is_primary", False)),
            )
        )
    return [monitor.__dict__ for monitor in monitors]


def get_active_window() -> dict[str, Any]:
    win32gui = _require_win32()
    hwnd = _root_hwnd(win32gui, int(win32gui.GetForegroundWindow()))
    if not hwnd:
        raise RuntimeError("No active window is available.")
    return {
        "hwnd": hwnd,
        "title": str(win32gui.GetWindowText(hwnd) or ""),
        "className": str(win32gui.GetClassName(hwnd) or ""),
    }


def get_active_window_rect() -> dict[str, int]:
    win32gui = _require_win32()
    hwnd = _root_hwnd(win32gui, int(win32gui.GetForegroundWindow()))
    if not hwnd:
        raise RuntimeError("No active window is available.")
    left, top, right, bottom = win32gui.GetWindowRect(hwnd)
    return WindowRect(int(left), int(top), int(right), int(bottom)).__dict__


def get_window_rect(hwnd: int) -> dict[str, int]:
    win32gui = _require_win32()
    hwnd = _root_hwnd(win32gui, int(hwnd))
    if not win32gui.IsWindow(hwnd):
        raise RuntimeError("Window handle is no longer valid.")
    left, top, right, bottom = win32gui.GetWindowRect(hwnd)
    return WindowRect(int(left), int(top), int(right), int(bottom)).__dict__


def get_window_info(hwnd: int) -> dict[str, Any]:
    win32gui = _require_win32()
    hwnd = _root_hwnd(win32gui, int(hwnd))
    if not win32gui.IsWindow(hwnd):
        raise RuntimeError("Window handle is no longer valid.")
    placement = None
    try:
        placement = win32gui.GetWindowPlacement(hwnd)
    except Exception:
        placement = None
    return {
        "hwnd": hwnd,
        "title": str(win32gui.GetWindowText(hwnd) or ""),
        "className": str(win32gui.GetClassName(hwnd) or ""),
        "visible": bool(win32gui.IsWindowVisible(hwnd)),
        "iconic": bool(win32gui.IsIconic(hwnd)),
        "maximized": bool(placement and len(placement) > 1 and int(placement[1]) == 3),
    }


def is_movable_window(hwnd: int, protect_self_window: bool = True) -> tuple[bool, str]:
    info = get_window_info(hwnd)
    title = str(info.get("title") or "")
    class_name = str(info.get("className") or "")
    if not info.get("visible"):
        return False, "Window is not visible."
    if info.get("iconic"):
        return False, "Window is minimized."
    if class_name in SYSTEM_WINDOW_CLASSES:
        return False, f"System window class is blocked: {class_name}."
    if not title.strip() and class_name in {"ApplicationFrameWindow", "Windows.UI.Core.CoreWindow"}:
        return False, "Untitled shell window is blocked."
    if protect_self_window and "holy hub" in title.lower():
        return False, "Holy Hub window is protected by protect_self_window."
    return True, ""


def get_active_movable_window(protect_self_window: bool = True) -> dict[str, Any]:
    active = get_active_window()
    ok, reason = is_movable_window(int(active["hwnd"]), protect_self_window=protect_self_window)
    if not ok:
        raise RuntimeError(reason)
    active.update(get_window_info(int(active["hwnd"])))
    active["rect"] = get_window_rect(int(active["hwnd"]))
    return active


def move_window(hwnd: int, left: int, top: int, width: int, height: int) -> dict[str, Any]:
    win32gui = _require_win32()
    hwnd = _root_hwnd(win32gui, int(hwnd))
    ok, reason = is_movable_window(hwnd, protect_self_window=False)
    if not ok:
        raise RuntimeError(reason)
    width = max(120, int(width))
    height = max(120, int(height))
    win32gui.MoveWindow(hwnd, int(left), int(top), width, height, True)
    info = get_window_info(hwnd)
    info["rect"] = {"left": int(left), "top": int(top), "width": width, "height": height}
    return info


def restore_window(hwnd: int) -> dict[str, Any]:
    win32gui = _require_win32()
    hwnd = _root_hwnd(win32gui, int(hwnd))
    if not win32gui.IsWindow(hwnd):
        raise RuntimeError("Window handle is no longer valid.")
    win32gui.ShowWindow(hwnd, 9)
    info = get_window_info(hwnd)
    info["rect"] = get_window_rect(hwnd)
    return info


def maximize_window(hwnd: int) -> dict[str, Any]:
    win32gui = _require_win32()
    hwnd = _root_hwnd(win32gui, int(hwnd))
    ok, reason = is_movable_window(hwnd, protect_self_window=False)
    if not ok:
        raise RuntimeError(reason)
    win32gui.ShowWindow(hwnd, 3)
    info = get_window_info(hwnd)
    info["rect"] = get_window_rect(hwnd)
    return info


def monitor_for_rect(left: int, top: int, width: int, height: int) -> dict[str, Any]:
    monitors = [_monitor_from_dict(item) for item in get_monitors()]
    if not monitors:
        raise RuntimeError("No monitors are available.")
    center = (int(left) + max(1, int(width)) // 2, int(top) + max(1, int(height)) // 2)
    index = _monitor_for_point(monitors, center)
    return monitors[index].__dict__


def get_second_monitor(preferred_terms: tuple[str, ...] = PREFERRED_SECOND_MONITOR_TERMS) -> dict[str, Any]:
    monitors = [_monitor_from_dict(item) for item in get_monitors()]
    if len(monitors) < 2:
        raise RuntimeError("Second monitor is not available.")
    ordered = sorted(monitors, key=lambda monitor: (monitor.x, monitor.y))
    for monitor in ordered:
        name = monitor.name.lower()
        if any(term in name for term in preferred_terms):
            return monitor.__dict__
    return ordered[1].__dict__


def get_first_monitor() -> dict[str, Any]:
    monitors = [_monitor_from_dict(item) for item in get_monitors()]
    if not monitors:
        raise RuntimeError("First monitor is not available.")
    for monitor in monitors:
        if monitor.is_primary:
            return monitor.__dict__
    return sorted(monitors, key=lambda monitor: (monitor.x, monitor.y))[0].__dict__


def list_windows_on_monitor(monitor: dict[str, Any]) -> list[dict[str, Any]]:
    win32gui = _require_win32()
    target = _monitor_from_dict(monitor)
    windows: list[dict[str, Any]] = []

    def collect(hwnd: int, _extra: Any) -> bool:
        hwnd = _root_hwnd(win32gui, int(hwnd))
        try:
            info = get_window_info(hwnd)
            title = str(info.get("title") or "").strip()
            class_name = str(info.get("className") or "")
            if not title or class_name in SYSTEM_WINDOW_CLASSES:
                return True
            if not info.get("visible") or info.get("iconic"):
                return True
            rect = _window_rect_from_dict(get_window_rect(hwnd))
            center_x, center_y = rect.center
            if not (target.x <= center_x < target.x + target.width and target.y <= center_y < target.y + target.height):
                return True
            if any(existing.get("hwnd") == hwnd for existing in windows):
                return True
            info["rect"] = rect.__dict__
            windows.append(info)
        except Exception:
            return True
        return True

    win32gui.EnumWindows(collect, None)
    return windows


def focus_window(hwnd: int) -> dict[str, Any]:
    win32gui = _require_win32()
    try:
        import win32api  # type: ignore[import-not-found]
        import win32con  # type: ignore[import-not-found]
        import win32process  # type: ignore[import-not-found]
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError("Windows focus API is unavailable. Install pywin32.") from exc

    hwnd = _root_hwnd(win32gui, int(hwnd))
    ok, reason = is_movable_window(hwnd, protect_self_window=False)
    if not ok:
        raise RuntimeError(reason)
    if get_window_info(hwnd).get("iconic"):
        win32gui.ShowWindow(hwnd, 9)
    else:
        win32gui.ShowWindow(hwnd, 5)

    foreground = _root_hwnd(win32gui, int(win32gui.GetForegroundWindow()))
    current_thread = int(win32api.GetCurrentThreadId())
    target_thread = int(win32process.GetWindowThreadProcessId(hwnd)[0])
    foreground_thread = int(win32process.GetWindowThreadProcessId(foreground)[0]) if foreground else 0
    attached: list[tuple[int, int]] = []

    try:
        for thread_id in {target_thread, foreground_thread}:
            if thread_id and thread_id != current_thread:
                win32process.AttachThreadInput(current_thread, thread_id, True)
                attached.append((current_thread, thread_id))
        win32gui.BringWindowToTop(hwnd)
        try:
            win32gui.SetActiveWindow(hwnd)
        except Exception:
            pass
        try:
            win32gui.SetFocus(hwnd)
        except Exception:
            pass
        win32gui.SetForegroundWindow(hwnd)
    except Exception as exc:  # noqa: BLE001
        try:
            win32gui.SetWindowPos(
                hwnd,
                win32con.HWND_TOP,
                0,
                0,
                0,
                0,
                win32con.SWP_NOMOVE | win32con.SWP_NOSIZE | win32con.SWP_SHOWWINDOW,
            )
            win32gui.BringWindowToTop(hwnd)
            win32gui.SetForegroundWindow(hwnd)
        except Exception as fallback_exc:  # noqa: BLE001
            try:
                _switch_to_window(hwnd)
            except Exception:
                try:
                    _activate_window_by_safe_click(hwnd)
                except Exception as click_exc:  # noqa: BLE001
                    raise RuntimeError(f"Could not focus window: {fallback_exc}; click fallback failed: {click_exc}") from exc
    finally:
        for from_thread, to_thread in reversed(attached):
            try:
                win32process.AttachThreadInput(from_thread, to_thread, False)
            except Exception:
                pass

    info = get_window_info(hwnd)
    info["rect"] = get_window_rect(hwnd)
    return info


def _switch_to_window(hwnd: int) -> None:
    import ctypes

    user32 = ctypes.windll.user32
    user32.SwitchToThisWindow(int(hwnd), True)


def _activate_window_by_safe_click(hwnd: int) -> None:
    win32gui = _require_win32()
    try:
        import win32api  # type: ignore[import-not-found]
        import win32con  # type: ignore[import-not-found]
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError("Mouse activation fallback needs pywin32.") from exc

    rect = _window_rect_from_dict(get_window_rect(hwnd))
    previous = win32api.GetCursorPos()
    click_x = rect.left + rect.width // 2
    click_y = rect.top + min(18, max(8, rect.height // 10))
    try:
        win32gui.BringWindowToTop(hwnd)
        win32api.SetCursorPos((int(click_x), int(click_y)))
        win32api.mouse_event(win32con.MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
        win32api.mouse_event(win32con.MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)
        time_sleep = 0.03
        try:
            import time

            time.sleep(time_sleep)
        except Exception:
            pass
    finally:
        try:
            win32api.SetCursorPos(previous)
        except Exception:
            pass


def focus_top_window_on_monitor(monitor: dict[str, Any], action: str) -> dict[str, Any]:
    windows = list_windows_on_monitor(monitor)
    if not windows:
        raise RuntimeError(f"No focusable window found on monitor {monitor.get('name') or monitor.get('index')}.")
    active_hwnd = get_active_window().get("hwnd")
    target = windows[0]
    if int(target.get("hwnd", 0)) == int(active_hwnd or 0):
        return {"action": action, "alreadyActive": True, "monitor": monitor, "window": target}
    focused = focus_window(int(target["hwnd"]))
    return {"action": action, "alreadyActive": False, "monitor": monitor, "window": focused}


def focus_top_window_on_first_monitor() -> dict[str, Any]:
    return focus_top_window_on_monitor(get_first_monitor(), "focus_first_monitor_window")


def focus_top_window_on_second_monitor() -> dict[str, Any]:
    return focus_top_window_on_monitor(get_second_monitor(), "focus_second_monitor_window")


def adjust_system_volume(direction: str, steps: int = 3) -> dict[str, Any]:
    try:
        import win32api  # type: ignore[import-not-found]
        import win32con  # type: ignore[import-not-found]
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError("Windows volume API is unavailable. Install pywin32.") from exc

    key = win32con.VK_VOLUME_UP if direction == "up" else win32con.VK_VOLUME_DOWN
    steps = max(1, min(10, int(steps)))
    for _index in range(steps):
        win32api.keybd_event(key, 0, 0, 0)
        win32api.keybd_event(key, 0, win32con.KEYEVENTF_KEYUP, 0)
    return {"action": "adjust_system_volume", "direction": direction, "steps": steps}


def set_monitors_power(power_on: bool) -> dict[str, Any]:
    try:
        import win32api  # type: ignore[import-not-found]
        import win32con  # type: ignore[import-not-found]
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError("Windows monitor power API is unavailable. Install pywin32.") from exc

    if power_on:
        x, y = win32api.GetCursorPos()
        win32api.SetCursorPos((x + 1, y))
        win32api.SetCursorPos((x, y))
        return {"action": "monitor_power", "powerOn": True}

    win32api.PostMessage(win32con.HWND_BROADCAST, win32con.WM_SYSCOMMAND, win32con.SC_MONITORPOWER, 2)
    return {"action": "monitor_power", "powerOn": False}


def _monitor_from_dict(data: dict[str, Any]) -> MonitorInfo:
    return MonitorInfo(
        index=int(data["index"]),
        x=int(data["x"]),
        y=int(data["y"]),
        width=int(data["width"]),
        height=int(data["height"]),
        name=str(data["name"]),
        is_primary=bool(data["is_primary"]),
    )


def _window_rect_from_dict(data: dict[str, int]) -> WindowRect:
    return WindowRect(int(data["left"]), int(data["top"]), int(data["right"]), int(data["bottom"]))


def _monitor_for_point(monitors: list[MonitorInfo], point: tuple[int, int]) -> int:
    x, y = point
    for index, monitor in enumerate(monitors):
        if monitor.x <= x < monitor.x + monitor.width and monitor.y <= y < monitor.y + monitor.height:
            return index
    return 0


def _move_active_window(direction: int) -> dict[str, Any]:
    win32gui = _require_win32()
    active = get_active_window()
    rect = _window_rect_from_dict(get_active_window_rect())
    monitors = [_monitor_from_dict(item) for item in get_monitors()]
    if len(monitors) < 2:
        raise RuntimeError("Only one monitor is available.")

    monitors.sort(key=lambda monitor: (monitor.x, monitor.y))
    current_index = _monitor_for_point(monitors, rect.center)
    target = monitors[(current_index + direction) % len(monitors)]

    width = min(rect.width, max(120, target.width))
    height = min(rect.height, max(120, target.height))
    left = target.x + max(0, (target.width - width) // 2)
    top = target.y + max(0, (target.height - height) // 2)

    win32gui.MoveWindow(int(active["hwnd"]), int(left), int(top), int(width), int(height), True)
    return {
        "action": "move_active_window",
        "direction": "next" if direction > 0 else "previous",
        "window": active,
        "targetMonitor": target.__dict__,
        "rect": {"left": left, "top": top, "width": width, "height": height},
    }


def move_active_window_to_next_monitor() -> dict[str, Any]:
    return _move_active_window(1)


def move_active_window_to_previous_monitor() -> dict[str, Any]:
    return _move_active_window(-1)
