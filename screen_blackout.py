#!/usr/bin/env python3
"""按自定义全局快捷键，在全屏黑屏与正常显示之间切换（仅 Windows，纯标准库）。

用法：
    python screen_blackout.py
    python screen_blackout.py --hotkey "Ctrl+Alt+B"

默认读取程序同目录下的 config.json，可用 --config 指定其他配置文件。
"""

from __future__ import annotations

import argparse
import ctypes
import json
import os
import re
import sys
from ctypes import wintypes
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Sequence

if sys.platform != "win32":
    raise SystemExit("此程序仅支持 Windows。")

APP_TITLE = "Screen Blackout"
APP_VERSION = "1.3.0"
DEFAULT_HOTKEY = "Ctrl+Alt+B"
CONFIG_FILENAME = "config.json"
ICON_FILENAME = "256x256.ico"
MUTEX_NAME = "Local\\ScreenBlackoutHotkeySingleton"

OVERLAY_CLASS_NAME = "ScreenBlackoutOverlayWnd"
CONTROLLER_CLASS_NAME = "ScreenBlackoutControllerWnd"
DIALOG_CLASS_NAME = "ScreenBlackoutHotkeyDialogWnd"

# --- Win32 常量 ---
WM_NULL = 0x0000
WM_CREATE = 0x0001
WM_DESTROY = 0x0002
WM_SIZE = 0x0005
WM_ACTIVATE = 0x0006
WM_CLOSE = 0x0010
WM_SETCURSOR = 0x0020
WM_SETFONT = 0x0030
WM_NCDESTROY = 0x0082
WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
WM_SYSKEYDOWN = 0x0104
WM_SYSKEYUP = 0x0105
WM_COMMAND = 0x0111
WM_HOTKEY = 0x0312
WM_APP = 0x8000
WM_TRAYICON = WM_APP + 1
WM_LBUTTONUP = 0x0202
WM_RBUTTONUP = 0x0205
WM_CONTEXTMENU = 0x007B

# 对话框内部使用的自定义消息
WM_HOTKEY_CAPTURED = WM_APP + 11
WM_HOTKEY_MODS = WM_APP + 12
WM_HOTKEY_ERROR = WM_APP + 13
WM_HOTKEY_SAVE = WM_APP + 14
WM_HOTKEY_CANCEL = WM_APP + 15
WM_BLACKOUT_WAKE = WM_APP + 16

TRAY_ICON_ID = 1
IDM_TOGGLE = 1001
IDM_QUIT = 1002
IDM_CUSTOMIZE = 1003
IDM_RESTART = 1004

IDC_HOTKEY_DISPLAY = 2001
IDC_HOTKEY_HINT = 2002
IDC_HOTKEY_STATUS = 2003
IDC_HOTKEY_SAVE = 2004
IDC_HOTKEY_CANCEL = 2005
BN_CLICKED = 0

NIM_ADD = 0x00000000
NIM_MODIFY = 0x00000001
NIM_DELETE = 0x00000002
NIF_MESSAGE = 0x00000001
NIF_ICON = 0x00000002
NIF_TIP = 0x00000004

MF_STRING = 0x00000000
MF_SEPARATOR = 0x00000800
TPM_RIGHTBUTTON = 0x0002
TPM_NONOTIFY = 0x0080
TPM_RETURNCMD = 0x0100

IMAGE_ICON = 1
LR_LOADFROMFILE = 0x0010
SM_CXSMICON = 49
SM_CYSMICON = 50
IDI_APPLICATION = 32512

WS_POPUP = 0x80000000
WS_CHILD = 0x40000000
WS_VISIBLE = 0x10000000
WS_CAPTION = 0x00C00000
WS_SYSMENU = 0x00080000
WS_EX_TOPMOST = 0x00000008
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_CLIENTEDGE = 0x00000200
WS_EX_DLGMODALFRAME = 0x00000001
SS_LEFT = 0x00000000
SS_CENTER = 0x00000001
SS_NOPREFIX = 0x00000080
SS_CENTERIMAGE = 0x00000200
BS_PUSHBUTTON = 0x00000000
BS_DEFPUSHBUTTON = 0x00000001
WA_INACTIVE = 0
WA_ACTIVE = 1
WA_CLICKACTIVE = 2

SW_SHOW = 5
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOACTIVATE = 0x0010
SWP_SHOWWINDOW = 0x0040

CS_VREDRAW = 0x0001
CS_HREDRAW = 0x0002

BLACK_BRUSH = 4
COLOR_BTNFACE = 15
IDC_ARROW = 32512
SPI_GETWORKAREA = 0x0030
LOGPIXELSX = 88

FW_NORMAL = 400
FW_SEMIBOLD = 600
DEFAULT_CHARSET = 1
OUT_DEFAULT_PRECIS = 0
CLIP_DEFAULT_PRECIS = 0
CLEARTYPE_QUALITY = 5
DEFAULT_PITCH = 0
FF_DONTCARE = 0

VK_RETURN = 0x0D
VK_SHIFT = 0x10
VK_CONTROL = 0x11
VK_MENU = 0x12
VK_ESCAPE = 0x1B
VK_SPACE = 0x20
VK_LWIN = 0x5B
VK_RWIN = 0x5C
VK_LSHIFT = 0xA0
VK_RSHIFT = 0xA1
VK_LCONTROL = 0xA2
VK_RCONTROL = 0xA3
VK_LMENU = 0xA4
VK_RMENU = 0xA5

MODIFIER_VKS = {
    VK_SHIFT,
    VK_CONTROL,
    VK_MENU,
    VK_LWIN,
    VK_RWIN,
    VK_LSHIFT,
    VK_RSHIFT,
    VK_LCONTROL,
    VK_RCONTROL,
    VK_LMENU,
    VK_RMENU,
}

WH_KEYBOARD_LL = 13
HC_ACTION = 0

HWND_TOPMOST = wintypes.HWND(-1)

MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
MOD_NOREPEAT = 0x4000

HOTKEY_TOGGLE = 1
HOTKEY_ESCAPE = 2

ERROR_ALREADY_EXISTS = 183
ERROR_HOTKEY_ALREADY_REGISTERED = 1409

CTRL_C_EVENT = 0
CTRL_BREAK_EVENT = 1
CTRL_CLOSE_EVENT = 2
CTRL_LOGOFF_EVENT = 5
CTRL_SHUTDOWN_EVENT = 6

MB_OK = 0x00000000
MB_ICONERROR = 0x00000010
MB_ICONWARNING = 0x00000030

SM_CXSCREEN = 0
SM_CYSCREEN = 1


# --- Win32 类型与函数原型 ---
user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
shell32 = ctypes.WinDLL("shell32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(
    LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM
)
MONITORENUMPROC = ctypes.WINFUNCTYPE(
    wintypes.BOOL,
    wintypes.HMONITOR,
    wintypes.HDC,
    ctypes.POINTER(wintypes.RECT),
    wintypes.LPARAM,
)
CONSOLE_CTRL_HANDLER = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.DWORD)
HOOKPROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)


class WNDCLASSW(ctypes.Structure):
    _fields_ = [
        ("style", wintypes.UINT),
        ("lpfnWndProc", WNDPROC),
        ("cbClsExtra", ctypes.c_int),
        ("cbWndExtra", ctypes.c_int),
        ("hInstance", wintypes.HINSTANCE),
        ("hIcon", wintypes.HICON),
        ("hCursor", wintypes.HANDLE),
        ("hbrBackground", wintypes.HBRUSH),
        ("lpszMenuName", wintypes.LPCWSTR),
        ("lpszClassName", wintypes.LPCWSTR),
    ]


class GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", wintypes.DWORD),
        ("Data2", wintypes.WORD),
        ("Data3", wintypes.WORD),
        ("Data4", ctypes.c_ubyte * 8),
    ]


class NOTIFYICONDATAW(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("hWnd", wintypes.HWND),
        ("uID", wintypes.UINT),
        ("uFlags", wintypes.UINT),
        ("uCallbackMessage", wintypes.UINT),
        ("hIcon", wintypes.HANDLE),
        ("szTip", wintypes.WCHAR * 128),
        ("dwState", wintypes.DWORD),
        ("dwStateMask", wintypes.DWORD),
        ("szInfo", wintypes.WCHAR * 256),
        ("uVersion", wintypes.UINT),
        ("szInfoTitle", wintypes.WCHAR * 64),
        ("dwInfoFlags", wintypes.DWORD),
        ("guidItem", GUID),
        ("hBalloonIcon", wintypes.HANDLE),
    ]


class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [
        ("vkCode", wintypes.DWORD),
        ("scanCode", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


user32.RegisterClassW.argtypes = [ctypes.POINTER(WNDCLASSW)]
user32.RegisterClassW.restype = wintypes.ATOM
user32.UnregisterClassW.argtypes = [wintypes.LPCWSTR, wintypes.HINSTANCE]
user32.UnregisterClassW.restype = wintypes.BOOL

user32.CreateWindowExW.argtypes = [
    wintypes.DWORD,
    wintypes.LPCWSTR,
    wintypes.LPCWSTR,
    wintypes.DWORD,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    wintypes.HWND,
    wintypes.HMENU,
    wintypes.HINSTANCE,
    wintypes.LPVOID,
]
user32.CreateWindowExW.restype = wintypes.HWND
user32.DestroyWindow.argtypes = [wintypes.HWND]
user32.DestroyWindow.restype = wintypes.BOOL
user32.DefWindowProcW.argtypes = [
    wintypes.HWND,
    wintypes.UINT,
    wintypes.WPARAM,
    wintypes.LPARAM,
]
user32.DefWindowProcW.restype = LRESULT
user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
user32.ShowWindow.restype = wintypes.BOOL
user32.SetWindowPos.argtypes = [
    wintypes.HWND,
    wintypes.HWND,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    wintypes.UINT,
]
user32.SetWindowPos.restype = wintypes.BOOL
user32.SetForegroundWindow.argtypes = [wintypes.HWND]
user32.SetForegroundWindow.restype = wintypes.BOOL
user32.SetFocus.argtypes = [wintypes.HWND]
user32.SetFocus.restype = wintypes.HWND
user32.SetCursor.argtypes = [wintypes.HANDLE]
user32.SetCursor.restype = wintypes.HANDLE
user32.LoadCursorW.argtypes = [wintypes.HINSTANCE, ctypes.c_void_p]
user32.LoadCursorW.restype = wintypes.HANDLE
user32.LoadIconW.argtypes = [wintypes.HINSTANCE, ctypes.c_void_p]
user32.LoadIconW.restype = wintypes.HANDLE
user32.LoadImageW.argtypes = [
    wintypes.HINSTANCE,
    wintypes.LPCWSTR,
    wintypes.UINT,
    ctypes.c_int,
    ctypes.c_int,
    wintypes.UINT,
]
user32.LoadImageW.restype = wintypes.HANDLE
user32.DestroyIcon.argtypes = [wintypes.HANDLE]
user32.DestroyIcon.restype = wintypes.BOOL
gdi32.GetStockObject.argtypes = [ctypes.c_int]
gdi32.GetStockObject.restype = wintypes.HGDIOBJ
user32.GetMessageW.argtypes = [
    ctypes.POINTER(wintypes.MSG),
    wintypes.HWND,
    wintypes.UINT,
    wintypes.UINT,
]
user32.GetMessageW.restype = wintypes.BOOL
user32.TranslateMessage.argtypes = [ctypes.POINTER(wintypes.MSG)]
user32.TranslateMessage.restype = wintypes.BOOL
user32.DispatchMessageW.argtypes = [ctypes.POINTER(wintypes.MSG)]
user32.DispatchMessageW.restype = LRESULT
user32.PostQuitMessage.argtypes = [ctypes.c_int]
user32.PostQuitMessage.restype = None
user32.PostMessageW.argtypes = [
    wintypes.HWND,
    wintypes.UINT,
    wintypes.WPARAM,
    wintypes.LPARAM,
]
user32.PostMessageW.restype = wintypes.BOOL
user32.RegisterHotKey.argtypes = [
    wintypes.HWND,
    ctypes.c_int,
    wintypes.UINT,
    wintypes.UINT,
]
user32.RegisterHotKey.restype = wintypes.BOOL
user32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
user32.UnregisterHotKey.restype = wintypes.BOOL
user32.EnumDisplayMonitors.argtypes = [
    wintypes.HDC,
    ctypes.POINTER(wintypes.RECT),
    MONITORENUMPROC,
    wintypes.LPARAM,
]
user32.EnumDisplayMonitors.restype = wintypes.BOOL
user32.GetSystemMetrics.argtypes = [ctypes.c_int]
user32.GetSystemMetrics.restype = ctypes.c_int
user32.MessageBoxW.argtypes = [
    wintypes.HWND,
    wintypes.LPCWSTR,
    wintypes.LPCWSTR,
    wintypes.UINT,
]
user32.MessageBoxW.restype = ctypes.c_int
user32.SetProcessDPIAware.argtypes = []
user32.SetProcessDPIAware.restype = wintypes.BOOL
user32.RegisterWindowMessageW.argtypes = [wintypes.LPCWSTR]
user32.RegisterWindowMessageW.restype = wintypes.UINT
user32.CreatePopupMenu.argtypes = []
user32.CreatePopupMenu.restype = wintypes.HMENU
user32.AppendMenuW.argtypes = [
    wintypes.HMENU,
    wintypes.UINT,
    ctypes.c_size_t,
    wintypes.LPCWSTR,
]
user32.AppendMenuW.restype = wintypes.BOOL
user32.TrackPopupMenu.argtypes = [
    wintypes.HMENU,
    wintypes.UINT,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    wintypes.HWND,
    ctypes.c_void_p,
]
user32.TrackPopupMenu.restype = ctypes.c_int
user32.DestroyMenu.argtypes = [wintypes.HMENU]
user32.DestroyMenu.restype = wintypes.BOOL
user32.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
user32.GetCursorPos.restype = wintypes.BOOL
user32.GetClientRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
user32.GetClientRect.restype = wintypes.BOOL
user32.GetDlgItem.argtypes = [wintypes.HWND, ctypes.c_int]
user32.GetDlgItem.restype = wintypes.HWND
user32.SetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPCWSTR]
user32.SetWindowTextW.restype = wintypes.BOOL
user32.EnableWindow.argtypes = [wintypes.HWND, wintypes.BOOL]
user32.EnableWindow.restype = wintypes.BOOL
user32.SendMessageW.argtypes = [
    wintypes.HWND,
    wintypes.UINT,
    wintypes.WPARAM,
    wintypes.LPARAM,
]
user32.SendMessageW.restype = LRESULT
user32.SystemParametersInfoW.argtypes = [
    wintypes.UINT,
    wintypes.UINT,
    ctypes.c_void_p,
    wintypes.UINT,
]
user32.SystemParametersInfoW.restype = wintypes.BOOL
user32.AdjustWindowRectEx.argtypes = [
    ctypes.POINTER(wintypes.RECT),
    wintypes.DWORD,
    wintypes.BOOL,
    wintypes.DWORD,
]
user32.AdjustWindowRectEx.restype = wintypes.BOOL
user32.SetWindowsHookExW.argtypes = [
    ctypes.c_int,
    HOOKPROC,
    wintypes.HINSTANCE,
    wintypes.DWORD,
]
user32.SetWindowsHookExW.restype = wintypes.HANDLE
user32.CallNextHookEx.argtypes = [
    wintypes.HANDLE,
    ctypes.c_int,
    wintypes.WPARAM,
    wintypes.LPARAM,
]
user32.CallNextHookEx.restype = LRESULT
user32.UnhookWindowsHookEx.argtypes = [wintypes.HANDLE]
user32.UnhookWindowsHookEx.restype = wintypes.BOOL
user32.GetKeyState.argtypes = [ctypes.c_int]
user32.GetKeyState.restype = ctypes.c_short
user32.MessageBeep.argtypes = [wintypes.UINT]
user32.MessageBeep.restype = wintypes.BOOL
user32.GetDC.argtypes = [wintypes.HWND]
user32.GetDC.restype = wintypes.HDC
user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
user32.ReleaseDC.restype = ctypes.c_int
gdi32.CreateFontW.argtypes = [ctypes.c_int] * 13 + [wintypes.LPCWSTR]
gdi32.CreateFontW.restype = wintypes.HANDLE
gdi32.DeleteObject.argtypes = [wintypes.HANDLE]
gdi32.DeleteObject.restype = wintypes.BOOL
gdi32.GetDeviceCaps.argtypes = [wintypes.HDC, ctypes.c_int]
gdi32.GetDeviceCaps.restype = ctypes.c_int
if hasattr(user32, "SetProcessDpiAwarenessContext"):
    user32.SetProcessDpiAwarenessContext.argtypes = [ctypes.c_void_p]
    user32.SetProcessDpiAwarenessContext.restype = wintypes.BOOL
if hasattr(user32, "GetDpiForWindow"):
    user32.GetDpiForWindow.argtypes = [wintypes.HWND]
    user32.GetDpiForWindow.restype = wintypes.UINT

shell32.Shell_NotifyIconW.argtypes = [wintypes.DWORD, ctypes.POINTER(NOTIFYICONDATAW)]
shell32.Shell_NotifyIconW.restype = wintypes.BOOL

kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
kernel32.GetModuleHandleW.restype = wintypes.HMODULE
kernel32.CreateMutexW.argtypes = [wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR]
kernel32.CreateMutexW.restype = wintypes.HANDLE
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
kernel32.CloseHandle.restype = wintypes.BOOL
kernel32.SetConsoleCtrlHandler.argtypes = [CONSOLE_CTRL_HANDLER, wintypes.BOOL]
kernel32.SetConsoleCtrlHandler.restype = wintypes.BOOL


# --- 异常类型 ---
class ConfigError(Exception):
    """配置文件或命令行参数错误。"""


class StartupError(Exception):
    """启动或运行失败。"""


# --- 快捷键解析 ---
MODIFIER_NAMES = {
    "CTRL": MOD_CONTROL,
    "CONTROL": MOD_CONTROL,
    "ALT": MOD_ALT,
    "SHIFT": MOD_SHIFT,
    "WIN": MOD_WIN,
    "WINDOWS": MOD_WIN,
    "META": MOD_WIN,
    "SUPER": MOD_WIN,
}

SPECIAL_KEYS = {
    "SPACE": 0x20,
    "TAB": 0x09,
    "ENTER": 0x0D,
    "RETURN": 0x0D,
    "ESC": VK_ESCAPE,
    "ESCAPE": VK_ESCAPE,
    "BACKSPACE": 0x08,
    "BACK": 0x08,
    "DELETE": 0x2E,
    "DEL": 0x2E,
    "INSERT": 0x2D,
    "INS": 0x2D,
    "HOME": 0x24,
    "END": 0x23,
    "PAGEUP": 0x21,
    "PGUP": 0x21,
    "PAGEDOWN": 0x22,
    "PGDN": 0x22,
    "UP": 0x26,
    "ARROWUP": 0x26,
    "DOWN": 0x28,
    "ARROWDOWN": 0x28,
    "LEFT": 0x25,
    "ARROWLEFT": 0x25,
    "RIGHT": 0x27,
    "ARROWRIGHT": 0x27,
    "PAUSE": 0x13,
    "BREAK": 0x13,
    "CAPSLOCK": 0x14,
    "NUMLOCK": 0x90,
    "SCROLLLOCK": 0x91,
    "PRINTSCREEN": 0x2C,
    "SNAPSHOT": 0x2C,
    "APPS": 0x5D,
    "MENU": 0x5D,
    "PLUS": 0xBB,
    "MINUS": 0xBD,
    "COMMA": 0xBC,
    "PERIOD": 0xBE,
    "DOT": 0xBE,
    "SLASH": 0xBF,
    "BACKTICK": 0xC0,
    "TILDE": 0xC0,
    "GRAVE": 0xC0,
    "LBRACKET": 0xDB,
    "LEFTBRACKET": 0xDB,
    "BACKSLASH": 0xDC,
    "RBRACKET": 0xDD,
    "RIGHTBRACKET": 0xDD,
    "QUOTE": 0xDE,
    "SEMICOLON": 0xBA,
    "NUMPAD0": 0x60,
    "NUMPAD1": 0x61,
    "NUMPAD2": 0x62,
    "NUMPAD3": 0x63,
    "NUMPAD4": 0x64,
    "NUMPAD5": 0x65,
    "NUMPAD6": 0x66,
    "NUMPAD7": 0x67,
    "NUMPAD8": 0x68,
    "NUMPAD9": 0x69,
    "MULTIPLY": 0x6A,
    "ADD": 0x6B,
    "SUBTRACT": 0x6D,
    "DECIMAL": 0x6E,
    "DIVIDE": 0x6F,
    "VOLUMEUP": 0xAF,
    "VOLUMEDOWN": 0xAE,
    "VOLUMEMUTE": 0xAD,
    "MEDIANEXT": 0xB0,
    "MEDIAPREV": 0xB1,
    "MEDIASTOP": 0xB2,
    "MEDIAPLAY": 0xB3,
}

_FKEY_RE = re.compile(r"F([1-9]|1[0-9]|2[0-4])")


def _normalize_token(token: str) -> str:
    return re.sub(r"[\s_-]+", "", token).upper()


def _key_to_vk(key: str) -> Optional[int]:
    if key in SPECIAL_KEYS:
        return SPECIAL_KEYS[key]
    if len(key) == 1 and ("A" <= key <= "Z" or "0" <= key <= "9"):
        return ord(key)
    match = _FKEY_RE.fullmatch(key)
    if match:
        return 0x70 + int(match.group(1)) - 1
    return None


def parse_hotkey(spec: str) -> tuple[int, int]:
    """解析 "Ctrl+Alt+B" 这类快捷键，返回 (修饰键掩码, 虚拟键码)。"""
    if not isinstance(spec, str):
        raise ValueError("快捷键必须是字符串")
    text = spec.strip()
    if not text:
        raise ValueError("快捷键不能为空")

    raw_tokens = text.split("+")
    if any(not token.strip() for token in raw_tokens):
        raise ValueError("快捷键格式应为 修饰键+主键，例如 Ctrl+Alt+B")
    tokens = [_normalize_token(token) for token in raw_tokens]

    mods = 0
    for token in tokens[:-1]:
        if token not in MODIFIER_NAMES:
            raise ValueError(f"无法识别的修饰键 {token!r}（主键必须放在最后）")
        mods |= MODIFIER_NAMES[token]

    key = tokens[-1]
    if key in MODIFIER_NAMES:
        raise ValueError("缺少主键，例如 Ctrl+Alt+B")
    vk = _key_to_vk(key)
    if vk is None:
        raise ValueError(f"无法识别的按键 {key!r}")
    return mods, vk


VK_DISPLAY_NAMES = {
    0x08: "Backspace",
    0x09: "Tab",
    0x0D: "Enter",
    0x13: "Pause",
    0x14: "CapsLock",
    0x1B: "Esc",
    0x20: "Space",
    0x21: "PageUp",
    0x22: "PageDown",
    0x23: "End",
    0x24: "Home",
    0x25: "Left",
    0x26: "Up",
    0x27: "Right",
    0x28: "Down",
    0x2C: "PrintScreen",
    0x2D: "Insert",
    0x2E: "Delete",
    0x5D: "Apps",
    0x60: "Numpad0",
    0x61: "Numpad1",
    0x62: "Numpad2",
    0x63: "Numpad3",
    0x64: "Numpad4",
    0x65: "Numpad5",
    0x66: "Numpad6",
    0x67: "Numpad7",
    0x68: "Numpad8",
    0x69: "Numpad9",
    0x6A: "Multiply",
    0x6B: "Add",
    0x6D: "Subtract",
    0x6E: "Decimal",
    0x6F: "Divide",
    0x90: "NumLock",
    0x91: "ScrollLock",
    0xAD: "VolumeMute",
    0xAE: "VolumeDown",
    0xAF: "VolumeUp",
    0xB0: "MediaNext",
    0xB1: "MediaPrev",
    0xB2: "MediaStop",
    0xB3: "MediaPlay",
    0xBA: "Semicolon",
    0xBB: "Plus",
    0xBC: "Comma",
    0xBD: "Minus",
    0xBE: "Period",
    0xBF: "Slash",
    0xC0: "Backtick",
    0xDB: "LBracket",
    0xDC: "Backslash",
    0xDD: "RBracket",
    0xDE: "Quote",
}

# 不按修饰键也不会影响正常打字/操作、可以单独作为快捷键的键
_SINGLE_KEY_OK = (
    set(range(0x70, 0x88))  # F1-F24
    | {0x13, 0x2C, 0xAD, 0xAE, 0xAF, 0xB0, 0xB1, 0xB2, 0xB3}
)


def vk_to_name(vk: int) -> Optional[str]:
    """把虚拟键码转换为可用于快捷键写法的名称，不支持的键返回 None。"""
    if 0x41 <= vk <= 0x5A or 0x30 <= vk <= 0x39:
        return chr(vk)
    if 0x70 <= vk <= 0x87:
        return f"F{vk - 0x70 + 1}"
    return VK_DISPLAY_NAMES.get(vk)


def format_hotkey(mods: int, vk: int) -> str:
    """把 (修饰键掩码, 虚拟键码) 转成 "Ctrl+Alt+B" 形式的文本。"""
    parts: list[str] = []
    if mods & MOD_CONTROL:
        parts.append("Ctrl")
    if mods & MOD_ALT:
        parts.append("Alt")
    if mods & MOD_SHIFT:
        parts.append("Shift")
    if mods & MOD_WIN:
        parts.append("Win")
    parts.append(vk_to_name(vk) or f"VK_{vk:02X}")
    return "+".join(parts)


def format_modifiers(mods: int) -> str:
    parts: list[str] = []
    if mods & MOD_CONTROL:
        parts.append("Ctrl")
    if mods & MOD_ALT:
        parts.append("Alt")
    if mods & MOD_SHIFT:
        parts.append("Shift")
    if mods & MOD_WIN:
        parts.append("Win")
    return "+".join(parts)


# --- 配置 ---
@dataclass
class Config:
    hotkey: str = DEFAULT_HOTKEY
    hide_cursor: bool = True
    toggle_key: tuple[int, int] = (0, 0)
    config_path: Optional[Path] = None


def resolve_config(args: argparse.Namespace) -> Config:
    """读取配置文件并合并命令行参数，返回校验后的配置。"""
    if args.config is not None:
        config_path = args.config
        if not config_path.is_file():
            raise ConfigError(f"找不到配置文件：{config_path}")
    else:
        config_path = Path(__file__).resolve().parent / CONFIG_FILENAME

    raw: object = None
    if config_path.is_file():
        try:
            with config_path.open("r", encoding="utf-8-sig") as handle:
                raw = json.load(handle)
        except json.JSONDecodeError as exc:
            raise ConfigError(
                f"配置文件 {config_path} 不是有效的 JSON："
                f"第 {exc.lineno} 行第 {exc.colno} 列，{exc.msg}"
            ) from exc
        except OSError as exc:
            raise ConfigError(f"无法读取配置文件 {config_path}：{exc}") from exc
        if not isinstance(raw, dict):
            raise ConfigError(f"配置文件 {config_path} 的顶层必须是 JSON 对象（{{ ... }}）。")

    config = Config()

    if raw is not None:
        known_keys = {"hotkey", "hide_cursor"}
        for key in raw:
            if key not in known_keys:
                log(f"提示：忽略未知配置项 {key!r}")

        if "hotkey" in raw:
            value = raw["hotkey"]
            if not isinstance(value, str) or not value.strip():
                raise ConfigError('配置项 hotkey 必须是非空字符串，例如 "Ctrl+Alt+B"。')
            config.hotkey = value.strip()

        if "hide_cursor" in raw:
            value = raw["hide_cursor"]
            if not isinstance(value, bool):
                raise ConfigError("配置项 hide_cursor 必须是 true 或 false。")
            config.hide_cursor = value

    if args.hotkey is not None:
        config.hotkey = args.hotkey

    if args.no_hide_cursor:
        config.hide_cursor = False

    try:
        config.toggle_key = parse_hotkey(config.hotkey)
    except ValueError as exc:
        raise ConfigError(f"切换快捷键 {config.hotkey!r} 无效：{exc}") from exc

    modifier_mask = MOD_ALT | MOD_CONTROL | MOD_SHIFT | MOD_WIN
    if (config.toggle_key[0] & modifier_mask) == 0:
        log(f"提示：切换快捷键 {config.hotkey!r} 没有修饰键，该按键会被程序全局占用。")

    config.config_path = config_path.resolve()
    return config


def save_hotkey_to_config(config: Config, hotkey: str) -> None:
    """把新的快捷键写回 config.json，保留文件中其他已有配置项。"""
    path = config.config_path
    if path is None:
        raise OSError("未找到配置文件路径")

    data: dict = {}
    file_exists = path.is_file()
    if file_exists:
        try:
            with path.open("r", encoding="utf-8-sig") as handle:
                loaded = json.load(handle)
        except json.JSONDecodeError as exc:
            raise ConfigError(
                f"配置文件不是有效的 JSON：第 {exc.lineno} 行第 {exc.colno} 列，{exc.msg}"
            ) from exc
        except OSError as exc:
            raise ConfigError(f"无法读取配置文件：{exc}") from exc
        if isinstance(loaded, dict):
            data = loaded

    data["hotkey"] = hotkey
    if not file_exists:
        data.setdefault("hide_cursor", config.hide_cursor)

    temp_path = path.with_name(path.name + ".tmp")
    try:
        with temp_path.open("w", encoding="utf-8", newline="\n") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
        os.replace(temp_path, path)
    except OSError:
        try:
            temp_path.unlink()
        except OSError:
            pass
        raise


# --- 小工具 ---
def log(message: str = "") -> None:
    if sys.stdout is None:
        return
    try:
        print(message, flush=True)
    except (OSError, ValueError):
        pass


def _format_win_error(code: int) -> str:
    if not code:
        return "未知错误"
    try:
        text = ctypes.FormatError(code).strip()
    except Exception:
        text = ""
    return f"{text}（错误码 {code}）" if text else f"错误码 {code}"


def show_error(message: str) -> None:
    if sys.stderr is not None:
        try:
            print(f"错误：{message}", file=sys.stderr, flush=True)
        except (OSError, ValueError):
            pass
        return
    try:
        user32.MessageBoxW(None, message, APP_TITLE, MB_OK | MB_ICONERROR)
    except Exception:
        pass


def enable_dpi_awareness() -> None:
    """让窗口坐标使用物理像素，避免高 DPI 或多显示器下黑屏窗口错位。"""
    if hasattr(user32, "SetProcessDpiAwarenessContext"):
        try:
            if user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4)):
                return
        except OSError:
            pass
    try:
        shcore = ctypes.WinDLL("shcore", use_last_error=True)
        shcore.SetProcessDpiAwareness.argtypes = [ctypes.c_int]
        shcore.SetProcessDpiAwareness.restype = ctypes.c_long
        if shcore.SetProcessDpiAwareness(2) == 0:
            return
    except (AttributeError, OSError):
        pass
    try:
        user32.SetProcessDPIAware()
    except OSError:
        pass


# --- 黑屏程序 ---
class BlackoutApp:
    def __init__(self, config: Config) -> None:
        self.config = config
        self.controller_hwnd: Optional[int] = None
        self.overlays: list[int] = []

        self._hinst = kernel32.GetModuleHandleW(None)
        self._black_brush = gdi32.GetStockObject(BLACK_BRUSH)
        self._arrow_cursor = user32.LoadCursorW(None, ctypes.c_void_p(IDC_ARROW))
        self._overlay_proc = WNDPROC(self._overlay_wndproc)
        self._controller_proc = WNDPROC(self._controller_wndproc)
        self._dialog_proc = WNDPROC(self._hotkey_dialog_wndproc)
        self._monitor_proc = MONITORENUMPROC(self._on_monitor)
        self._pending_monitors: list[tuple[int, int, int, int]] = []
        self._kb_hook_proc = HOOKPROC(self._keyboard_hook_proc)

        self._taskbar_created_msg = user32.RegisterWindowMessageW("TaskbarCreated")
        self._tray_icon: Optional[int] = None
        self._tray_icon_owned = False
        self._tray_added = False
        self._tray_menu_open = False
        self._restart_requested = False

        # “自定义快捷键”对话框状态
        self._hotkey_dialog_hwnd: Optional[int] = None
        self._dialog_was_active = False
        self._dialog_applied = False
        self._dialog_candidate: Optional[tuple[int, int]] = None
        self._dialog_pending_candidate: Optional[tuple[int, int]] = None
        self._dialog_pending_error = ""
        self._dialog_mods_down: set[int] = set()
        self._dialog_font: Optional[int] = None
        self._dialog_font_bold: Optional[int] = None
        self._kb_hook: Optional[int] = None

        self._classes: list[str] = []
        self._registered: set[int] = set()
        self._console_handler_cb: Optional[CONSOLE_CTRL_HANDLER] = None
        self._console_handler_installed = False
        self._cleaned = False

    # ----- 生命周期 -----
    def run(self) -> int:
        try:
            self._load_tray_icon()
            self._register_window_classes()
            self._create_controller()
            self._install_console_handler()
            self._register_hotkeys()
            self._add_tray_icon()
            self._announce()
            return self._message_loop()
        finally:
            self._cleanup()

    def _register_window_classes(self) -> None:
        if not self._hinst:
            raise StartupError("无法获取程序模块句柄。")

        overlay = WNDCLASSW()
        overlay.style = CS_HREDRAW | CS_VREDRAW
        overlay.lpfnWndProc = self._overlay_proc
        overlay.hInstance = self._hinst
        overlay.hCursor = self._arrow_cursor
        overlay.hbrBackground = self._black_brush
        overlay.lpszClassName = OVERLAY_CLASS_NAME
        ctypes.set_last_error(0)
        if not user32.RegisterClassW(ctypes.byref(overlay)):
            raise StartupError(
                f"注册黑屏窗口类失败：{_format_win_error(ctypes.get_last_error())}"
            )
        self._classes.append(OVERLAY_CLASS_NAME)

        controller = WNDCLASSW()
        controller.style = 0
        controller.lpfnWndProc = self._controller_proc
        controller.hInstance = self._hinst
        controller.lpszClassName = CONTROLLER_CLASS_NAME
        ctypes.set_last_error(0)
        if not user32.RegisterClassW(ctypes.byref(controller)):
            raise StartupError(
                f"注册消息窗口类失败：{_format_win_error(ctypes.get_last_error())}"
            )
        self._classes.append(CONTROLLER_CLASS_NAME)

        dialog = WNDCLASSW()
        dialog.style = CS_HREDRAW | CS_VREDRAW
        dialog.lpfnWndProc = self._dialog_proc
        dialog.hInstance = self._hinst
        dialog.hIcon = self._tray_icon
        dialog.hCursor = self._arrow_cursor
        # 系统颜色画刷：COLOR_BTNFACE + 1
        dialog.hbrBackground = wintypes.HBRUSH(COLOR_BTNFACE + 1)
        dialog.lpszClassName = DIALOG_CLASS_NAME
        ctypes.set_last_error(0)
        if not user32.RegisterClassW(ctypes.byref(dialog)):
            raise StartupError(
                f"注册快捷键对话框类失败：{_format_win_error(ctypes.get_last_error())}"
            )
        self._classes.append(DIALOG_CLASS_NAME)

    def _create_controller(self) -> None:
        # 使用不可见的顶层窗口（而不是 message-only 窗口），
        # 这样能收到 Explorer 重启时广播的 TaskbarCreated 消息，自动重建托盘图标。
        ctypes.set_last_error(0)
        hwnd = user32.CreateWindowExW(
            0,
            CONTROLLER_CLASS_NAME,
            APP_TITLE,
            0,
            0,
            0,
            0,
            0,
            None,
            None,
            self._hinst,
            None,
        )
        if not hwnd:
            raise StartupError(
                f"创建消息窗口失败：{_format_win_error(ctypes.get_last_error())}"
            )
        self.controller_hwnd = hwnd

    def _install_console_handler(self) -> None:
        def handler(ctrl_type: int) -> bool:
            if ctrl_type in (
                CTRL_C_EVENT,
                CTRL_BREAK_EVENT,
                CTRL_CLOSE_EVENT,
                CTRL_LOGOFF_EVENT,
                CTRL_SHUTDOWN_EVENT,
            ):
                hwnd = self.controller_hwnd
                if hwnd:
                    user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
                return True
            return False

        self._console_handler_cb = CONSOLE_CTRL_HANDLER(handler)
        self._console_handler_installed = bool(
            kernel32.SetConsoleCtrlHandler(self._console_handler_cb, True)
        )

    def _register_hotkeys(self) -> None:
        toggle_mods, toggle_vk = self.config.toggle_key
        ctypes.set_last_error(0)
        if not user32.RegisterHotKey(
            self.controller_hwnd, HOTKEY_TOGGLE, toggle_mods | MOD_NOREPEAT, toggle_vk
        ):
            code = ctypes.get_last_error()
            if code == ERROR_HOTKEY_ALREADY_REGISTERED:
                detail = "已被其他程序占用，或被 Windows 保留"
            else:
                detail = _format_win_error(code)
            raise StartupError(
                f"切换快捷键 {self.config.hotkey!r} 注册失败：{detail}。\n"
                "请修改 config.json 中的 hotkey 后重试，或用 --hotkey 临时指定其他快捷键。"
            )
        self._registered.add(HOTKEY_TOGGLE)

    def _announce(self) -> None:
        log(f"{APP_TITLE} 已启动")
        log(f"  切换黑屏：{self.config.hotkey}")
        log("  黑屏时按空格键即可恢复显示")
        log("  系统托盘图标：左键切换黑屏；右键菜单可自定义快捷键或退出程序")
        log("  按 Ctrl+C 或关闭此窗口也可退出程序")

    # ----- 系统托盘 -----
    def _load_tray_icon(self) -> None:
        icon_path = Path(__file__).resolve().parent / ICON_FILENAME
        small_w = user32.GetSystemMetrics(SM_CXSMICON) or 16
        small_h = user32.GetSystemMetrics(SM_CYSMICON) or 16
        if icon_path.is_file():
            ctypes.set_last_error(0)
            hicon = user32.LoadImageW(
                None,
                str(icon_path),
                IMAGE_ICON,
                small_w,
                small_h,
                LR_LOADFROMFILE,
            )
            if hicon:
                self._tray_icon = hicon
                self._tray_icon_owned = True
                return
            log(
                f"警告：加载托盘图标 {icon_path.name} 失败"
                f"（{_format_win_error(ctypes.get_last_error())}），改用系统默认图标。"
            )
        self._tray_icon = user32.LoadIconW(None, ctypes.c_void_p(IDI_APPLICATION))
        self._tray_icon_owned = False

    def _make_notify_data(self) -> NOTIFYICONDATAW:
        data = NOTIFYICONDATAW()
        data.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
        data.hWnd = self.controller_hwnd
        data.uID = TRAY_ICON_ID
        return data

    def _tray_tip(self) -> str:
        return f"{APP_TITLE} - {self.config.hotkey} 切换黑屏；右键菜单"

    def _add_tray_icon(self) -> None:
        if not self.controller_hwnd or self._tray_added:
            return
        data = self._make_notify_data()
        data.uFlags = NIF_MESSAGE | NIF_ICON | NIF_TIP
        data.uCallbackMessage = WM_TRAYICON
        data.hIcon = self._tray_icon
        data.szTip = self._tray_tip()
        ctypes.set_last_error(0)
        if shell32.Shell_NotifyIconW(NIM_ADD, ctypes.byref(data)):
            self._tray_added = True
        else:
            log(
                "警告：添加系统托盘图标失败"
                f"（{_format_win_error(ctypes.get_last_error())}）。"
                "任务栏启动后会自动重试。"
            )

    def _remove_tray_icon(self) -> None:
        if self._tray_added and self.controller_hwnd:
            data = self._make_notify_data()
            shell32.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(data))
            self._tray_added = False

    def _request_quit(self) -> None:
        user32.PostQuitMessage(0)

    def _request_restart(self) -> None:
        self._restart_requested = True
        user32.PostQuitMessage(0)

    def _show_tray_menu(self) -> None:
        if not self.controller_hwnd or self._tray_menu_open or self._hotkey_dialog_hwnd:
            return
        menu = user32.CreatePopupMenu()
        if not menu:
            return
        self._tray_menu_open = True
        command = 0
        try:
            user32.AppendMenuW(
                menu,
                MF_STRING,
                IDM_TOGGLE,
                f"切换黑屏\t{self.config.hotkey}",
            )
            user32.AppendMenuW(menu, MF_STRING, IDM_CUSTOMIZE, "自定义快捷键...")
            user32.AppendMenuW(menu, MF_SEPARATOR, 0, None)
            user32.AppendMenuW(menu, MF_STRING, IDM_RESTART, "重启(&R)")
            user32.AppendMenuW(menu, MF_STRING, IDM_QUIT, "退出(&X)")
            point = wintypes.POINT()
            user32.GetCursorPos(ctypes.byref(point))
            # 托盘菜单的常规做法：先把隐藏的宿主窗口提到前台，菜单关闭后再发一条空消息。
            user32.SetForegroundWindow(self.controller_hwnd)
            command = user32.TrackPopupMenu(
                menu,
                TPM_RETURNCMD | TPM_RIGHTBUTTON | TPM_NONOTIFY,
                point.x,
                point.y,
                0,
                self.controller_hwnd,
                None,
            )
            user32.PostMessageW(self.controller_hwnd, WM_NULL, 0, 0)
        finally:
            user32.DestroyMenu(menu)
            self._tray_menu_open = False
        if command == IDM_TOGGLE:
            self._toggle_blackout()
        elif command == IDM_CUSTOMIZE:
            self._open_hotkey_dialog()
        elif command == IDM_RESTART:
            self._request_restart()
        elif command == IDM_QUIT:
            self._request_quit()

    def _update_tray_tip(self) -> None:
        if not self._tray_added or not self.controller_hwnd:
            return
        data = self._make_notify_data()
        data.uFlags = NIF_TIP
        data.szTip = self._tray_tip()
        shell32.Shell_NotifyIconW(NIM_MODIFY, ctypes.byref(data))

    # ----- 自定义快捷键对话框 -----
    def _ensure_toggle_registered(self, mods: int, vk: int) -> bool:
        if HOTKEY_TOGGLE in self._registered:
            return True
        ctypes.set_last_error(0)
        if user32.RegisterHotKey(
            self.controller_hwnd, HOTKEY_TOGGLE, mods | MOD_NOREPEAT, vk
        ):
            self._registered.add(HOTKEY_TOGGLE)
            return True
        return False

    def _restore_current_hotkey(self) -> None:
        """取消自定义后恢复 config 中原有的切换快捷键。"""
        if (
            self._cleaned
            or not self.controller_hwnd
            or HOTKEY_TOGGLE in self._registered
        ):
            return
        mods, vk = self.config.toggle_key
        if not self._ensure_toggle_registered(mods, vk):
            log(
                f"警告：恢复原快捷键 {self.config.hotkey!r} 失败"
                f"（{_format_win_error(ctypes.get_last_error())}）。"
                "请通过托盘菜单重新设置快捷键。"
            )

    def _dpi_scale(self) -> float:
        dpi = 0
        if hasattr(user32, "GetDpiForWindow") and self.controller_hwnd:
            try:
                dpi = int(user32.GetDpiForWindow(self.controller_hwnd))
            except OSError:
                dpi = 0
        if not dpi:
            hdc = user32.GetDC(None)
            if hdc:
                try:
                    dpi = gdi32.GetDeviceCaps(hdc, LOGPIXELSX)
                finally:
                    user32.ReleaseDC(None, hdc)
        if not dpi:
            dpi = 96
        return max(1.0, dpi / 96.0)

    def _dialog_control_text(self, control_id: int, text: str) -> None:
        hwnd = self._hotkey_dialog_hwnd
        if not hwnd:
            return
        control = user32.GetDlgItem(hwnd, control_id)
        if control:
            user32.SetWindowTextW(control, text)

    def _set_dialog_save_enabled(self, enabled: bool) -> None:
        hwnd = self._hotkey_dialog_hwnd
        if not hwnd:
            return
        control = user32.GetDlgItem(hwnd, IDC_HOTKEY_SAVE)
        if control:
            user32.EnableWindow(control, enabled)

    def _set_dialog_status(self, text: str, error: bool = False) -> None:
        self._dialog_control_text(IDC_HOTKEY_STATUS, text)
        if error:
            user32.MessageBeep(MB_ICONWARNING)

    def _open_hotkey_dialog(self) -> None:
        if self._hotkey_dialog_hwnd or not self.controller_hwnd:
            return

        if HOTKEY_TOGGLE in self._registered:
            user32.UnregisterHotKey(self.controller_hwnd, HOTKEY_TOGGLE)
            self._registered.discard(HOTKEY_TOGGLE)

        self._dialog_was_active = False
        self._dialog_applied = False
        self._dialog_candidate = None
        self._dialog_pending_candidate = None
        self._dialog_pending_error = ""
        self._dialog_mods_down = set()

        scale = self._dpi_scale()
        client_w = int(round(420 * scale))
        client_h = int(round(220 * scale))
        style = WS_POPUP | WS_CAPTION | WS_SYSMENU
        ex_style = WS_EX_TOOLWINDOW | WS_EX_TOPMOST | WS_EX_DLGMODALFRAME
        rect = wintypes.RECT(0, 0, client_w, client_h)
        user32.AdjustWindowRectEx(ctypes.byref(rect), style, False, ex_style)
        win_w = rect.right - rect.left
        win_h = rect.bottom - rect.top

        work = wintypes.RECT()
        if not user32.SystemParametersInfoW(SPI_GETWORKAREA, 0, ctypes.byref(work), 0):
            work.left = 0
            work.top = 0
            work.right = user32.GetSystemMetrics(SM_CXSCREEN)
            work.bottom = user32.GetSystemMetrics(SM_CYSCREEN)
        x = work.left + ((work.right - work.left) - win_w) // 2
        y = work.top + ((work.bottom - work.top) - win_h) // 2

        ctypes.set_last_error(0)
        hwnd = user32.CreateWindowExW(
            ex_style,
            DIALOG_CLASS_NAME,
            "自定义快捷键",
            style,
            x,
            y,
            win_w,
            win_h,
            None,
            None,
            self._hinst,
            None,
        )
        if not hwnd:
            error_text = _format_win_error(ctypes.get_last_error())
            self._cleanup_dialog_resources()
            self._restore_current_hotkey()
            log(f"无法打开自定义快捷键窗口：{error_text}")
            return

        self._hotkey_dialog_hwnd = hwnd
        self._install_keyboard_hook()
        user32.ShowWindow(hwnd, SW_SHOW)
        user32.SetForegroundWindow(hwnd)
        user32.SetFocus(hwnd)

    def _install_keyboard_hook(self) -> None:
        ctypes.set_last_error(0)
        hook = user32.SetWindowsHookExW(
            WH_KEYBOARD_LL, self._kb_hook_proc, self._hinst, 0
        )
        if not hook:
            log(
                "警告：安装键盘钩子失败"
                f"（{_format_win_error(ctypes.get_last_error())}），"
                "黑屏时可能无法用空格键唤醒，快捷键录制也可能无法接收按键。"
            )
            return
        self._kb_hook = hook

    def _uninstall_keyboard_hook(self) -> None:
        if self._kb_hook:
            user32.UnhookWindowsHookEx(self._kb_hook)
            self._kb_hook = None

    def _mods_from_down_set(self) -> int:
        down = self._dialog_mods_down
        mods = 0
        if down & {VK_CONTROL, VK_LCONTROL, VK_RCONTROL}:
            mods |= MOD_CONTROL
        if down & {VK_MENU, VK_LMENU, VK_RMENU}:
            mods |= MOD_ALT
        if down & {VK_SHIFT, VK_LSHIFT, VK_RSHIFT}:
            mods |= MOD_SHIFT
        if down & {VK_LWIN, VK_RWIN}:
            mods |= MOD_WIN
        return mods

    def _post_dialog_message(self, message: int) -> None:
        hwnd = self._hotkey_dialog_hwnd
        if hwnd:
            user32.PostMessageW(hwnd, message, 0, 0)

    def _capture_key_down(self, vk: int, mods: int) -> None:
        """处理一次非修饰键按下：验证并生成候选快捷键，或给出错误提示。"""
        hwnd = self._hotkey_dialog_hwnd
        if not hwnd:
            return
        if vk == VK_ESCAPE and mods == 0:
            self._post_dialog_message(WM_HOTKEY_CANCEL)
            return
        if vk == VK_RETURN and mods == 0:
            if self._dialog_candidate is not None:
                self._post_dialog_message(WM_HOTKEY_SAVE)
            return

        if vk_to_name(vk) is None:
            self._dialog_pending_error = "不支持这个按键，请换一个按键组合。"
            self._post_dialog_message(WM_HOTKEY_ERROR)
            return
        if mods == 0 and vk not in _SINGLE_KEY_OK:
            self._dialog_pending_error = (
                "为避免影响正常打字和操作，请至少使用一个修饰键"
                "（Ctrl / Alt / Shift / Win）；F1–F24 等特殊键除外。"
            )
            self._post_dialog_message(WM_HOTKEY_ERROR)
            return

        self._dialog_pending_candidate = (mods, vk)
        self._post_dialog_message(WM_HOTKEY_CAPTURED)

    def _handle_hook_key(self, vk: int, is_down: bool) -> None:
        if vk in MODIFIER_VKS:
            if is_down:
                self._dialog_mods_down.add(vk)
            else:
                self._dialog_mods_down.discard(vk)
            self._post_dialog_message(WM_HOTKEY_MODS)
            return
        if not is_down:
            return
        self._capture_key_down(vk, self._mods_from_down_set())

    def _keyboard_hook_proc(self, ncode: int, wparam: int, lparam: int) -> int:
        try:
            if ncode == HC_ACTION:
                if self._hotkey_dialog_hwnd:
                    kb = ctypes.cast(lparam, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
                    vk = int(kb.vkCode)
                    if wparam in (WM_KEYDOWN, WM_SYSKEYDOWN):
                        self._handle_hook_key(vk, True)
                    elif wparam in (WM_KEYUP, WM_SYSKEYUP):
                        self._handle_hook_key(vk, False)
                    # 对话框打开期间吞掉所有键盘消息，避免触发其他程序的快捷键或系统按键。
                    return 1
                if self.overlays:
                    kb = ctypes.cast(lparam, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
                    if int(kb.vkCode) == VK_SPACE:
                        if wparam in (WM_KEYDOWN, WM_SYSKEYDOWN):
                            # 黑屏时只有空格键可以唤醒，并吞掉这次按键，避免传给下面的程序。
                            if self.controller_hwnd:
                                user32.PostMessageW(
                                    self.controller_hwnd, WM_BLACKOUT_WAKE, 0, 0
                                )
                            return 1
                        if wparam in (WM_KEYUP, WM_SYSKEYUP):
                            return 1
        except Exception as exc:
            self._report_internal_error(exc)
        return user32.CallNextHookEx(None, ncode, wparam, lparam)

    def _apply_hotkey_from_dialog(self) -> None:
        hwnd = self._hotkey_dialog_hwnd
        if not hwnd or not self.controller_hwnd:
            return
        if self._dialog_candidate is None:
            self._set_dialog_status("请先按下新的快捷键组合。", error=True)
            self._set_dialog_save_enabled(False)
            return

        mods, vk = self._dialog_candidate
        # 先释放当前已注册的切换热键（对话框打开时通常已释放；保存失败回滚后可能仍占着）。
        if HOTKEY_TOGGLE in self._registered:
            user32.UnregisterHotKey(self.controller_hwnd, HOTKEY_TOGGLE)
            self._registered.discard(HOTKEY_TOGGLE)
        ctypes.set_last_error(0)
        if not user32.RegisterHotKey(
            self.controller_hwnd, HOTKEY_TOGGLE, mods | MOD_NOREPEAT, vk
        ):
            code = ctypes.get_last_error()
            if code == ERROR_HOTKEY_ALREADY_REGISTERED:
                detail = "已被其他程序占用，或被 Windows 保留"
            else:
                detail = _format_win_error(code)
            self._set_dialog_status(
                f"无法使用该快捷键：{detail}。请换一个组合。", error=True
            )
            return
        self._registered.add(HOTKEY_TOGGLE)

        new_text = format_hotkey(mods, vk)
        try:
            save_hotkey_to_config(self.config, new_text)
        except (OSError, ConfigError) as exc:
            user32.UnregisterHotKey(self.controller_hwnd, HOTKEY_TOGGLE)
            self._registered.discard(HOTKEY_TOGGLE)
            self._restore_current_hotkey()
            self._set_dialog_status(f"保存配置文件失败：{exc}", error=True)
            return

        self.config.hotkey = new_text
        self.config.toggle_key = (mods, vk)
        self._dialog_applied = True
        self._update_tray_tip()
        log(f"快捷键已更新为：{new_text}")
        user32.DestroyWindow(hwnd)

    def _cleanup_dialog_resources(self) -> None:
        self._uninstall_keyboard_hook()
        self._hotkey_dialog_hwnd = None
        self._dialog_was_active = False
        self._dialog_mods_down = set()
        if self._dialog_font:
            gdi32.DeleteObject(self._dialog_font)
            self._dialog_font = None
        if self._dialog_font_bold:
            gdi32.DeleteObject(self._dialog_font_bold)
            self._dialog_font_bold = None
        if not self._dialog_applied:
            self._restore_current_hotkey()

    def _create_dialog_font(self, pixel_height: int, weight: int) -> Optional[int]:
        font = gdi32.CreateFontW(
            -max(1, pixel_height),
            0,
            0,
            0,
            weight,
            0,
            0,
            0,
            DEFAULT_CHARSET,
            OUT_DEFAULT_PRECIS,
            CLIP_DEFAULT_PRECIS,
            CLEARTYPE_QUALITY,
            DEFAULT_PITCH | FF_DONTCARE,
            "Microsoft YaHei UI",
        )
        return int(font) if font else None

    def _create_dialog_controls(self, hwnd: int) -> bool:
        rect = wintypes.RECT()
        if not user32.GetClientRect(hwnd, ctypes.byref(rect)):
            return False
        cw = max(1, rect.right - rect.left)
        ch = max(1, rect.bottom - rect.top)
        scale = cw / 420.0

        def px(value: float) -> int:
            return int(round(value * scale))

        self._dialog_font = self._create_dialog_font(px(15), FW_NORMAL)
        self._dialog_font_bold = self._create_dialog_font(px(23), FW_SEMIBOLD)
        font = self._dialog_font
        font_bold = self._dialog_font_bold or font

        margin = px(24)
        content_w = max(1, cw - 2 * margin)

        def add_control(
            class_name: str,
            text: str,
            style: int,
            ex_style: int,
            x: int,
            y: int,
            width: int,
            height: int,
            control_id: int,
            control_font: Optional[int],
        ) -> Optional[int]:
            ctypes.set_last_error(0)
            child = user32.CreateWindowExW(
                ex_style,
                class_name,
                text,
                WS_CHILD | WS_VISIBLE | style,
                x,
                y,
                width,
                height,
                hwnd,
                wintypes.HMENU(control_id),
                self._hinst,
                None,
            )
            if not child:
                return None
            if control_font:
                user32.SendMessageW(child, WM_SETFONT, control_font, 1)
            return child

        controls = [
            (
                "STATIC",
                "请按下新的快捷键组合（例如 Ctrl+Alt+B）：",
                SS_LEFT | SS_NOPREFIX,
                0,
                margin,
                px(20),
                content_w,
                px(24),
                IDC_HOTKEY_HINT,
                font,
            ),
            (
                "STATIC",
                "请按下快捷键…",
                SS_CENTER | SS_CENTERIMAGE | SS_NOPREFIX,
                WS_EX_CLIENTEDGE,
                margin,
                px(52),
                content_w,
                px(58),
                IDC_HOTKEY_DISPLAY,
                font_bold,
            ),
            (
                "STATIC",
                "按 Esc 取消；点击“保存”后立即生效，无需重启程序。",
                SS_LEFT | SS_NOPREFIX,
                0,
                margin,
                px(122),
                content_w,
                px(36),
                IDC_HOTKEY_STATUS,
                font,
            ),
        ]
        for class_name, text, style, ex_style, x, y, width, height, cid, fnt in controls:
            if not add_control(
                class_name, text, style, ex_style, x, y, width, height, cid, fnt
            ):
                return False

        button_w = px(92)
        button_h = px(34)
        gap = px(12)
        cancel_x = cw - margin - button_w
        save_x = cancel_x - gap - button_w
        button_y = ch - px(24) - button_h

        save = add_control(
            "BUTTON",
            "保存",
            BS_DEFPUSHBUTTON,
            0,
            save_x,
            button_y,
            button_w,
            button_h,
            IDC_HOTKEY_SAVE,
            font,
        )
        if not save:
            return False
        user32.EnableWindow(save, False)

        cancel = add_control(
            "BUTTON",
            "取消",
            BS_PUSHBUTTON,
            0,
            cancel_x,
            button_y,
            button_w,
            button_h,
            IDC_HOTKEY_CANCEL,
            font,
        )
        return bool(cancel)

    def _hotkey_dialog_wndproc(
        self, hwnd: int, msg: int, wparam: int, lparam: int
    ) -> int:
        try:
            if msg == WM_CREATE:
                self._hotkey_dialog_hwnd = hwnd
                if not self._create_dialog_controls(hwnd):
                    return -1
                return 0
            if msg == WM_ACTIVATE:
                if (wparam & 0xFFFF) == WA_INACTIVE:
                    if self._dialog_was_active:
                        user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
                else:
                    self._dialog_was_active = True
                return 0
            if msg == WM_COMMAND:
                control_id = wparam & 0xFFFF
                notification = (wparam >> 16) & 0xFFFF
                if notification == BN_CLICKED:
                    if control_id == IDC_HOTKEY_SAVE:
                        self._apply_hotkey_from_dialog()
                        return 0
                    if control_id == IDC_HOTKEY_CANCEL:
                        user32.DestroyWindow(hwnd)
                        return 0
                return 0
            if msg == WM_HOTKEY_CAPTURED:
                candidate = self._dialog_pending_candidate
                if candidate is not None:
                    self._dialog_candidate = candidate
                    self._dialog_control_text(
                        IDC_HOTKEY_DISPLAY, format_hotkey(candidate[0], candidate[1])
                    )
                    self._set_dialog_save_enabled(True)
                    self._set_dialog_status(
                        "按“保存”应用该快捷键，或继续按下其他组合。"
                    )
                return 0
            if msg == WM_HOTKEY_MODS:
                if self._dialog_candidate is None:
                    mods = self._mods_from_down_set()
                    text = (
                        format_modifiers(mods) + "+…" if mods else "请按下快捷键…"
                    )
                    self._dialog_control_text(IDC_HOTKEY_DISPLAY, text)
                return 0
            if msg == WM_HOTKEY_ERROR:
                self._set_dialog_status(self._dialog_pending_error, error=True)
                return 0
            if msg == WM_HOTKEY_SAVE:
                self._apply_hotkey_from_dialog()
                return 0
            if msg == WM_HOTKEY_CANCEL:
                user32.DestroyWindow(hwnd)
                return 0
            if msg in (WM_KEYDOWN, WM_SYSKEYDOWN) and not self._kb_hook:
                # 钩子安装失败时的兜底：窗口有焦点时仍能捕获按键。
                vk = int(wparam)
                mods = 0
                if user32.GetKeyState(VK_CONTROL) & 0x8000:
                    mods |= MOD_CONTROL
                if user32.GetKeyState(VK_MENU) & 0x8000:
                    mods |= MOD_ALT
                if user32.GetKeyState(VK_SHIFT) & 0x8000:
                    mods |= MOD_SHIFT
                if (user32.GetKeyState(VK_LWIN) | user32.GetKeyState(VK_RWIN)) & 0x8000:
                    mods |= MOD_WIN
                if vk not in MODIFIER_VKS:
                    self._capture_key_down(vk, mods)
                return 0
            if msg == WM_CLOSE:
                user32.DestroyWindow(hwnd)
                return 0
            if msg == WM_NCDESTROY:
                self._cleanup_dialog_resources()
                return user32.DefWindowProcW(hwnd, msg, wparam, lparam)
        except Exception as exc:
            self._report_internal_error(exc)
            return 0
        return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

    def _message_loop(self) -> int:
        msg = wintypes.MSG()
        while True:
            ctypes.set_last_error(0)
            result = user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
            if result == -1:
                raise StartupError(
                    f"消息循环出错：{_format_win_error(ctypes.get_last_error())}"
                )
            if result == 0:
                return 0
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))

    def _cleanup(self) -> None:
        if self._cleaned:
            return
        self._cleaned = True

        try:
            self._hide_blackout()
        except Exception:
            pass

        if self._hotkey_dialog_hwnd:
            user32.DestroyWindow(self._hotkey_dialog_hwnd)
        self._cleanup_dialog_resources()

        self._remove_tray_icon()

        hwnd = self.controller_hwnd
        if hwnd:
            for hotkey_id in list(self._registered):
                user32.UnregisterHotKey(hwnd, hotkey_id)
            self._registered.clear()
            self.controller_hwnd = None
            user32.DestroyWindow(hwnd)

        if self._console_handler_installed and self._console_handler_cb is not None:
            kernel32.SetConsoleCtrlHandler(self._console_handler_cb, False)
            self._console_handler_installed = False

        for class_name in reversed(self._classes):
            user32.UnregisterClassW(class_name, self._hinst)
        self._classes.clear()

        if self._tray_icon and self._tray_icon_owned:
            user32.DestroyIcon(self._tray_icon)
        self._tray_icon = None
        self._tray_icon_owned = False

    # ----- 窗口过程 -----
    def _controller_wndproc(
        self, hwnd: int, msg: int, wparam: int, lparam: int
    ) -> int:
        try:
            if msg == WM_HOTKEY:
                if wparam == HOTKEY_TOGGLE:
                    self._toggle_blackout()
                elif wparam == HOTKEY_ESCAPE:
                    self._hide_blackout()
                return 0
            if msg == WM_BLACKOUT_WAKE:
                self._hide_blackout()
                return 0
            if msg == WM_TRAYICON:
                if self._hotkey_dialog_hwnd:
                    # 自定义快捷键窗口打开时不响应托盘切换，避免黑屏盖住对话框。
                    user32.SetForegroundWindow(self._hotkey_dialog_hwnd)
                    return 0
                if lparam == WM_LBUTTONUP:
                    self._toggle_blackout()
                elif lparam in (WM_RBUTTONUP, WM_CONTEXTMENU):
                    self._show_tray_menu()
                return 0
            if msg == WM_COMMAND:
                command = wparam & 0xFFFF
                if command == IDM_TOGGLE:
                    self._toggle_blackout()
                elif command == IDM_CUSTOMIZE:
                    self._open_hotkey_dialog()
                elif command == IDM_RESTART:
                    self._request_restart()
                elif command == IDM_QUIT:
                    self._request_quit()
                return 0
            if msg == WM_CLOSE:
                user32.DestroyWindow(hwnd)
                return 0
            if msg == WM_DESTROY:
                # 清理阶段销毁窗口时不能再 PostQuitMessage，
                # 否则残留的 WM_QUIT 会让“重启”后新建实例的消息循环立刻退出。
                if not self._cleaned:
                    user32.PostQuitMessage(0)
                return 0
            if self._taskbar_created_msg and msg == self._taskbar_created_msg:
                # Explorer 重启后托盘图标会消失，需要重新添加。
                self._tray_added = False
                self._add_tray_icon()
                return 0
        except Exception as exc:
            self._report_internal_error(exc)
            return 0
        return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

    def _overlay_wndproc(self, hwnd: int, msg: int, wparam: int, lparam: int) -> int:
        try:
            if msg == WM_SETCURSOR:
                if self.config.hide_cursor:
                    user32.SetCursor(None)
                    return 1
                return user32.DefWindowProcW(hwnd, msg, wparam, lparam)
            if msg in (WM_KEYDOWN, WM_SYSKEYDOWN) and wparam == VK_SPACE:
                self._hide_blackout()
                return 0
            if msg == WM_CLOSE:
                self._hide_blackout()
                return 0
        except Exception as exc:
            self._report_internal_error(exc)
            return 0
        return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

    def _on_monitor(
        self, hmon: int, hdc: int, rect_ptr: ctypes.POINTER(wintypes.RECT), lparam: int
    ) -> bool:
        rect = rect_ptr.contents
        self._pending_monitors.append(
            (
                int(rect.left),
                int(rect.top),
                int(rect.right - rect.left),
                int(rect.bottom - rect.top),
            )
        )
        return True

    def _report_internal_error(self, exc: Exception) -> None:
        if sys.stderr is not None:
            try:
                print(f"运行中出错：{exc}", file=sys.stderr, flush=True)
            except (OSError, ValueError):
                pass

    # ----- 黑屏切换 -----
    def _get_monitor_rects(self) -> list[tuple[int, int, int, int]]:
        self._pending_monitors = []
        ctypes.set_last_error(0)
        ok = user32.EnumDisplayMonitors(None, None, self._monitor_proc, 0)
        if ok and self._pending_monitors:
            return list(self._pending_monitors)

        width = user32.GetSystemMetrics(SM_CXSCREEN)
        height = user32.GetSystemMetrics(SM_CYSCREEN)
        if width > 0 and height > 0:
            return [(0, 0, width, height)]
        raise StartupError(
            f"无法获取显示器信息：{_format_win_error(ctypes.get_last_error())}"
        )

    @staticmethod
    def _find_primary_overlay(
        monitors: list[tuple[int, int, int, int]], windows: list[int]
    ) -> Optional[int]:
        for (x, y, width, height), hwnd in zip(monitors, windows):
            if x <= 0 < x + width and y <= 0 < y + height:
                return hwnd
        return windows[0] if windows else None

    def _toggle_blackout(self) -> None:
        if self.overlays:
            self._hide_blackout()
        else:
            self._show_blackout()

    def _show_blackout(self) -> None:
        if self.overlays:
            return

        monitors = self._get_monitor_rects()
        created: list[int] = []
        try:
            for x, y, width, height in monitors:
                ctypes.set_last_error(0)
                hwnd = user32.CreateWindowExW(
                    WS_EX_TOPMOST | WS_EX_TOOLWINDOW,
                    OVERLAY_CLASS_NAME,
                    "",
                    WS_POPUP,
                    x,
                    y,
                    width,
                    height,
                    None,
                    None,
                    self._hinst,
                    None,
                )
                if not hwnd:
                    raise StartupError(
                        f"创建黑屏窗口失败：{_format_win_error(ctypes.get_last_error())}"
                    )
                created.append(hwnd)
        except Exception:
            for hwnd in created:
                user32.DestroyWindow(hwnd)
            raise

        self.overlays = created

        # 先无激活地显示所有黑屏窗口，再激活主显示器窗口（用于接收空格键）。
        for hwnd in created:
            user32.SetWindowPos(
                hwnd,
                HWND_TOPMOST,
                0,
                0,
                0,
                0,
                SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_SHOWWINDOW,
            )

        primary_hwnd = self._find_primary_overlay(monitors, created)
        if primary_hwnd:
            user32.SetWindowPos(
                primary_hwnd,
                HWND_TOPMOST,
                0,
                0,
                0,
                0,
                SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW,
            )
            user32.SetForegroundWindow(primary_hwnd)
            user32.SetFocus(primary_hwnd)

        if self.config.hide_cursor:
            user32.SetCursor(None)

        # 即使焦点没能落到黑屏窗口，空格键也能全局唤醒。
        if not self._kb_hook:
            self._install_keyboard_hook()

    def _hide_blackout(self) -> None:
        if HOTKEY_ESCAPE in self._registered:
            if self.controller_hwnd:
                user32.UnregisterHotKey(self.controller_hwnd, HOTKEY_ESCAPE)
            self._registered.discard(HOTKEY_ESCAPE)

        if not self._hotkey_dialog_hwnd:
            self._uninstall_keyboard_hook()

        windows, self.overlays = self.overlays, []
        for hwnd in windows:
            user32.DestroyWindow(hwnd)

        if windows and self.config.hide_cursor and self._arrow_cursor:
            user32.SetCursor(self._arrow_cursor)


# --- 单实例 ---
def acquire_single_instance() -> Optional[int]:
    """成功时返回互斥量句柄；已有实例运行时返回 None。"""
    ctypes.set_last_error(0)
    handle = kernel32.CreateMutexW(None, False, MUTEX_NAME)
    error = ctypes.get_last_error()
    if not handle:
        raise StartupError(f"创建单实例互斥量失败：{_format_win_error(error)}")
    if error == ERROR_ALREADY_EXISTS:
        kernel32.CloseHandle(handle)
        return None
    return handle


# --- 命令行入口 ---
def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="screen_blackout.py",
        description="按自定义全局快捷键，在全屏黑屏与正常显示之间切换（仅 Windows）。",
    )
    parser.add_argument(
        "--config",
        type=Path,
        metavar="PATH",
        help=f"配置文件路径（默认：程序所在目录的 {CONFIG_FILENAME}）",
    )
    parser.add_argument(
        "--hotkey",
        metavar="KEYS",
        help=f"临时覆盖切换黑屏的快捷键（默认：{DEFAULT_HOTKEY}），例如 Ctrl+Alt+B",
    )
    parser.add_argument(
        "--no-hide-cursor",
        action="store_true",
        help="黑屏时不隐藏鼠标指针",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {APP_VERSION}",
    )
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_arg_parser().parse_args(argv)

    try:
        config = resolve_config(args)
    except ConfigError as exc:
        show_error(str(exc))
        return 1

    enable_dpi_awareness()

    try:
        mutex_handle = acquire_single_instance()
    except StartupError as exc:
        show_error(str(exc))
        return 1

    if mutex_handle is None:
        show_error(
            "程序已经在运行中。\n"
            "如需重新启动，请右键单击系统托盘图标并选择“重启(R)”，"
            "或先选择“退出(X)”后再启动。"
        )
        return 1

    try:
        while True:
            try:
                app = BlackoutApp(config)
                exit_code = app.run()
            except StartupError as exc:
                show_error(str(exc))
                return 1
            except KeyboardInterrupt:
                return 0

            if not app._restart_requested:
                return exit_code

            # “重启(R)”：旧实例已完全清理，重新读取配置后在同一进程中启动新实例。
            log("正在重启...")
            try:
                config = resolve_config(args)
            except ConfigError as exc:
                show_error(str(exc))
                return 1
    finally:
        kernel32.CloseHandle(mutex_handle)


if __name__ == "__main__":
    raise SystemExit(main())
