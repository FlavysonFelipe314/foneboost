"""Atalho de teclado que funciona em qualquer programa."""
import ctypes
import queue
import threading
from ctypes import wintypes

PADRAO = "Ctrl+Alt+B"
MODIFIERS = {"Ctrl": 0x2, "Alt": 0x1, "Shift": 0x4, "Win": 0x8}
KEYS = {**{chr(c): c for c in range(ord("A"), ord("Z") + 1)}, **{str(n): 0x30 + n for n in range(10)},
        **{f"F{n}": 0x6F + n for n in range(1, 13)},
        "Espaço": 0x20, "Insert": 0x2D, "Home": 0x24, "End": 0x23, "Page Up": 0x21, "Page Down": 0x22,
        "Seta para cima": 0x26, "Seta para baixo": 0x28, "Seta para a esquerda": 0x25, "Seta para a direita": 0x27}
# Nomes que o Flet usa para as teclas.
FLET = {" ": "Espaço", "Space": "Espaço", "Arrow Up": "Seta para cima", "Arrow Down": "Seta para baixo",
        "Arrow Left": "Seta para a esquerda", "Arrow Right": "Seta para a direita"}
_NO_REPEAT, _WM_HOTKEY, _WM_APPLY = 0x4000, 0x0312, 0x8001


def from_event(key, ctrl, alt, shift, meta):
    """Combinação apertada, ou None enquanto só há Ctrl, Alt, Shift ou Win."""
    name = FLET.get(key, key.upper() if len(key) == 1 else key.removeprefix("Numpad "))
    if name not in KEYS:
        return None
    held = [m for m, on in zip(MODIFIERS, (ctrl, alt, shift, meta)) if on]
    return "+".join([*held, name])


def problem(combo):
    """Motivo para recusar a combinação, ou None."""
    *held, key = combo.split("+")
    if key not in KEYS or any(m not in MODIFIERS for m in held):
        return "Essa tecla não pode ser usada."
    if not set(held) & {"Ctrl", "Alt", "Win"} and not key.startswith("F"):
        return "Junte Ctrl, Alt ou Win, para não atrapalhar a digitação."
    if held == ["Ctrl"] and key in set("ACVXZSFNPTW"):
        return "Esse atalho já é usado por quase todo programa."
    if combo in ("Alt+F4", "Ctrl+Alt+Delete"):
        return "Esse atalho é do Windows."
    return None


class Hotkey:
    """Registra uma combinação por vez; o Windows avisa a linha de execução que registrou."""

    def __init__(self, pressed):
        self.pressed, self.combo = pressed, None
        self.user = ctypes.WinDLL("user32", use_last_error=True)
        self.user.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
        self.orders, self.answers = queue.Queue(), queue.Queue()
        self.ident, ready = 0, threading.Event()
        threading.Thread(target=self._loop, args=(ready,), daemon=True).start()
        ready.wait(3)

    def _loop(self, ready):
        message = wintypes.MSG()
        self.user.PeekMessageW(ctypes.byref(message), None, 0, 0, 0)  # cria a fila de mensagens
        self.ident = ctypes.windll.kernel32.GetCurrentThreadId()
        ready.set()
        while self.user.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
            if message.message == _WM_HOTKEY:
                self.pressed()
            elif message.message == _WM_APPLY:
                self.user.UnregisterHotKey(None, 1)
                combo = self.orders.get()
                good = True
                if combo:
                    *held, key = combo.split("+")
                    flags = _NO_REPEAT | sum(MODIFIERS[m] for m in held)
                    good = bool(self.user.RegisterHotKey(None, 1, flags, KEYS[key]))
                self.answers.put(good)

    def set(self, combo):
        """Troca o atalho; None desliga. Devolve False se outro programa já usa."""
        self.orders.put(combo)
        self.user.PostThreadMessageW(self.ident, _WM_APPLY, 0, 0)
        try:
            good = self.answers.get(timeout=2)
        except queue.Empty:
            return False
        self.combo = combo if good else None
        return good
