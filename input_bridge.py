"""Fixed game controls through Windows scan codes; no drivers required."""
from __future__ import annotations

import ctypes
from ctypes import wintypes
import os
from pathlib import Path

# action: (hardware scan code, extended key). Letters are physical US key positions.
KEYS = {
    "up": (0x48, True), "down": (0x50, True),
    "left": (0x4B, True), "right": (0x4D, True),
    "a": (0x14, False),       # T: attack
    "b": (0x15, False),       # Y: special
    "x": (0x22, False),       # G: jump
    "y": (0x30, False),       # B: second jump button
    "l": (0x23, False),       # H: left shield
    "r": (0x31, False),       # N: right shield
    "z": (0x13, False),       # R: grab
    "start": (0x2F, False),   # V
    "walk": (0x2E, False),    # C: main stick modifier
    "c_up": (0x12, False),    # E: right stick up
    "c_down": (0x21, False),  # F: right stick down
    "c_left": (0x10, False),  # Q: right stick left
    "c_right": (0x2D, False), # X: right stick right
}


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD),
                ("dwExtraInfo", ctypes.c_size_t)]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG),
                ("mouseData", wintypes.DWORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [("uMsg", wintypes.DWORD), ("wParamL", wintypes.WORD),
                ("wParamH", wintypes.WORD)]


class INPUTUNION(ctypes.Union):
    _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT), ("hi", HARDWAREINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("data", INPUTUNION)]


class WindowsInput:
    def __init__(self):
        if os.name != "nt":
            raise RuntimeError("El puente de teclado necesita Windows.")
        self.user32 = ctypes.WinDLL("user32", use_last_error=True)
        self.kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self.user32.SendInput.argtypes = (wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int)
        self.user32.SendInput.restype = wintypes.UINT
        self.user32.GetForegroundWindow.restype = wintypes.HWND
        self.user32.GetWindowThreadProcessId.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.DWORD))
        self.kernel32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
        self.kernel32.OpenProcess.restype = wintypes.HANDLE
        self.kernel32.QueryFullProcessImageNameW.argtypes = (
            wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD))
        self.kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
        self.held: set[str] = set()
        self.emulator = "cemu"

    def set_emulator(self, emulator: str):
        if emulator not in {"cemu", "dolphin"}:
            raise ValueError("Emulador no válido")
        self.release()
        self.emulator = emulator

    def accepts_process(self, name: str) -> bool:
        names = {"cemu": {"cemu.exe"}, "dolphin": {"dolphin.exe", "dolphinqt2.exe"}}
        return name.lower() in names[self.emulator]

    def foreground(self) -> tuple[bool, str]:
        pid = wintypes.DWORD()
        self.user32.GetWindowThreadProcessId(self.user32.GetForegroundWindow(), ctypes.byref(pid))
        handle = self.kernel32.OpenProcess(0x1000, False, pid.value)
        if not handle:
            return False, ""
        try:
            length = wintypes.DWORD(32768)
            path = ctypes.create_unicode_buffer(length.value)
            if not self.kernel32.QueryFullProcessImageNameW(handle, 0, path, ctypes.byref(length)):
                return False, ""
            name = Path(path.value).name.lower()
            allowed = self.accepts_process(name)
            return allowed, name
        finally:
            self.kernel32.CloseHandle(handle)

    def _send(self, action: str, down: bool):
        scan, extended = KEYS[action]
        flags = 0x0008 | (0x0001 if extended else 0) | (0 if down else 0x0002)
        event = INPUT(type=1, data=INPUTUNION(ki=KEYBDINPUT(0, scan, flags, 0, 0)))
        if self.user32.SendInput(1, ctypes.byref(event), ctypes.sizeof(INPUT)) != 1:
            raise OSError(ctypes.get_last_error(), "Windows no aceptó la entrada. Abre el emulador sin administrador.")

    def apply(self, actions: set[str]):
        # Release first. Held state only tracks events that Windows accepted.
        for action in sorted(self.held - actions):
            self._send(action, False)
            self.held.remove(action)
        for action in sorted(actions - self.held):
            self._send(action, True)
            self.held.add(action)

    def release(self):
        self.apply(set())
