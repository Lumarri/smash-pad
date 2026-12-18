"""Integration check: Windows must deliver and release the actual scan codes."""
from pathlib import Path
import ctypes
from ctypes import wintypes
import os
import sys
import tkinter as tk

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from input_bridge import WindowsInput

sink = WindowsInput()
window = tk.Tk()
window.title("Smash Pad - Prueba automatica")
window.geometry("360x100")
tk.Label(window, text="Comprobando teclas del mando...\nEsta ventana se cerrara sola.").pack(pady=20)
events = []
window.bind("<KeyPress>", lambda event: events.append(("down", event.keysym)))
window.bind("<KeyRelease>", lambda event: events.append(("up", event.keysym)))
def focus_and_send():
    window.focus_force()
    window.update()
    user = sink.user32
    user.GetParent.argtypes = (wintypes.HWND,)
    user.GetParent.restype = wintypes.HWND
    user.SetForegroundWindow.argtypes = (wintypes.HWND,)
    user.SetFocus.argtypes = (wintypes.HWND,)
    user.AttachThreadInput.argtypes = (wintypes.DWORD, wintypes.DWORD, wintypes.BOOL)
    target = user.GetParent(window.winfo_id()) or window.winfo_id()
    foreground_thread = user.GetWindowThreadProcessId(user.GetForegroundWindow(), None)
    current_thread = sink.kernel32.GetCurrentThreadId()
    attached = foreground_thread != current_thread and user.AttachThreadInput(current_thread, foreground_thread, True)
    try:
        user.SetForegroundWindow(target)
        user.SetFocus(window.winfo_id())
    finally:
        if attached:
            user.AttachThreadInput(current_thread, foreground_thread, False)
    window.update()
    pid = wintypes.DWORD()
    sink.user32.GetWindowThreadProcessId(sink.user32.GetForegroundWindow(), ctypes.byref(pid))
    assert pid.value == os.getpid(), ("Windows did not focus the test window; no keys sent", pid.value)
    sink.apply({"a", "up"})

window.after(100, window.focus_force)
window.after(250, focus_and_send)
window.after(400, sink.release)
window.after(650, window.destroy)
try:
    window.mainloop()
finally:
    sink.release()
for event in [("down", "t"), ("up", "t"), ("down", "Up"), ("up", "Up")]:
    assert event in events, (event, events)
assert not sink.held
print("PASS: Windows received T and Up scan codes, and both key releases.")
