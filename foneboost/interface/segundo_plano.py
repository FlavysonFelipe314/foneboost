"""O que fica sempre de pé: ícone, atalho e avisos. A janela só existe enquanto alguém a usa."""
import ctypes
import gc
import threading

from ..sistema import atalho
from .bandeja import Tray


class Background:
    def __init__(self, core):
        self.core, self.window, self.closing = core, None, False
        self.request, self.wake = None, threading.Event()
        self.tray = Tray(core, self.act)
        self.hotkey = atalho.Hotkey(lambda: self.act("quick"))
        self.hotkey_error, combo = None, core.data["hotkey"]
        if combo and not self.hotkey.set(combo):
            self.hotkey_error = f"{combo} já é usado por outro programa. Escolha outro."
        self.kernel = ctypes.WinDLL("kernel32")
        self.kernel.CreateEventW.restype = ctypes.c_void_p
        self.kernel.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
        self.called = self.kernel.CreateEventW(None, False, False, "FoneBoost-abrir")
        self.asked_out = self.kernel.CreateEventW(None, False, False, "FoneBoost-fechar")

    def act(self, name, *args):
        """Ação do ícone ou do atalho; pode vir de qualquer linha de execução."""
        core, window = self.core, self.window
        if name == "quit":
            self.closing = True
            self.wake.set()
            if window:
                window.page.run_task(window.leave)
        elif name == "power":
            core.power(not core.data["on"])
        elif name == "mute":
            core.set_mute(not core.muted)
        elif name == "auto":
            core.set_auto(not core.data["auto"])
        elif window:
            window.page.run_task(window.act, name, *args)
        elif name == "preset":
            core.use_preset(args[0])
        else:
            self.request = name
            self.wake.set()

    def _watch(self):
        """Quatro vezes por segundo: ícone em dia, avisos e pedido para abrir de novo."""
        while not self.closing:
            if self.kernel.WaitForSingleObject(self.called, 250) == 0:
                self.act("open")
            if self.kernel.WaitForSingleObject(self.asked_out, 0) == 0:
                self.act("quit")
            self.core.sync_volume()
            self.tray.refresh()
            window = self.window
            while (not window or window.hidden or window.quick) and not self.core.toasts.empty():
                self.tray.notify(self.core.toasts.get())

    def window_left(self, window):
        if self.window is window:
            self.window = None

    def run(self, show):
        """`show(pedido)` abre a janela e só volta quando ela é encerrada."""
        self.tray.start()
        watcher = threading.Thread(target=self._watch, daemon=True)
        watcher.start()
        request = "open"
        while not self.closing:
            show(request)
            self.window = None
            gc.collect()
            self.wake.wait()
            self.wake.clear()
            request, self.request = self.request or "open", None
        watcher.join(1)
        self.tray.stop()
