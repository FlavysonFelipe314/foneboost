"""Ícone ao lado do relógio, com ações rápidas no botão direito."""
import threading

from PIL import Image, ImageEnhance

import pystray
from pystray import Menu, MenuItem as Item

from ..caminhos import ASSETS


def picture(on):
    """O ícone do app; em cinza quando o efeito está desligado."""
    with Image.open(ASSETS / "icone.png") as image:
        image = image.convert("RGBA").resize((64, 64), Image.LANCZOS)
    if not on:
        alpha = image.getchannel("A")
        image = ImageEnhance.Brightness(image.convert("L").convert("RGBA")).enhance(0.85)
        image.putalpha(alpha)
    return image


class SafeIcon(pystray.Icon):
    """O clique e a interface refazem o menu em linhas de execução diferentes; aqui, uma por vez."""
    _menu_lock, _closing = threading.RLock(), False

    def _update_menu(self):
        with self._menu_lock:
            if not self._closing:
                super()._update_menu()

    def _stop(self):
        with self._menu_lock:
            self._closing = True
        super()._stop()


class Tray:
    """`act(nome, *args)` leva cada escolha para a interface."""

    def __init__(self, core, act):
        self.core, self.state = core, None

        def presets():
            for name in core.presets():
                yield Item(name, lambda _, item: act("preset", item.text),
                           checked=lambda item: core.sound["preset"] == item.text, radio=True)
        self.icon = SafeIcon("FoneBoost", picture(False), "FoneBoost", Menu(
            Item("Painel rápido", lambda: act("quick"), default=True),
            Item("Abrir FoneBoost", lambda: act("open")),
            Menu.SEPARATOR,
            Item("Efeito ligado", lambda: act("power"), checked=lambda _: core.engine.running,
                 enabled=lambda _: core.device is not None),
            Item("Mudo", lambda: act("mute"), checked=lambda _: core.muted),
            Item("Automático (IA)", lambda: act("auto"), checked=lambda _: core.data["auto"]),
            Item("Perfil de som", Menu(presets)),
            Menu.SEPARATOR,
            Item("Sair", lambda: act("quit"))))

    def start(self):
        self.icon.run_detached()

    def refresh(self):
        core, d = self.core, self.core.device
        state = (core.engine.running, d and d["name"], d and d["battery"], round(core.volume * 100), core.muted,
                 core.data["auto"], core.sound["preset"])
        if state == self.state:
            return
        if self.state is None or state[0] != self.state[0]:
            self.icon.icon = picture(state[0])
        self.state = state
        parts = [d["name"] if d else "Nenhum fone", *([f"bateria {d['battery']}%"] if d and d["battery"] is not None else []),
                 "mudo" if core.muted else f"volume {state[3]}%"]
        self.icon.title = ("FoneBoost: " + ", ".join(parts))[:127]
        self.icon.update_menu()

    def notify(self, text):
        self.icon.notify(text, "FoneBoost")

    def stop(self):
        self.icon.stop()
