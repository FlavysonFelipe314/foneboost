"""A janela do FoneBoost: junta as telas, a navegação e o ciclo de atualização."""
import asyncio
import contextlib
import ctypes
import os
import time
from collections import deque

import flet as ft
import numpy as np

from ..caminhos import ASSETS
from .tema import FONT, FULL, PAGES, THEMES
from .pecas import Pecas
from .inicio import Inicio
from .equalizacao import Equalizacao
from .estudio import Estudio
from .aparelho import Aparelho
from .ondas import Ondas
from .painel import Painel
from .ajustes import Ajustes


LINGER = 40  # segundos escondida até a janela ser encerrada e devolver a memória
LOGO = (ASSETS / "icone.png").read_bytes()


class Interface(Pecas, Inicio, Equalizacao, Estudio, Aparelho, Ondas, Painel, Ajustes):
    def __init__(self, page, base):
        self.page, self.base, self.core = page, base, base.core
        core = self.core
        self.view, self.rev = "inicio", -1
        self.c = THEMES[core.data["theme"]]
        self.wave = deque([0.0] * 120, maxlen=120)
        self.voice_wave = deque([(0.0, 0.0)] * 110, maxlen=110)
        self.bars = np.zeros(48)
        self.live, self.sizes, self.grab = {}, {}, None
        self.closing, self.hidden, self.hidden_at = False, False, 0.0
        self.quick, self.dragging = False, 0.0
        self.media, self.media_rev = core.media, -1
        self.hwnd, self.focused, self.shown_at = 0, False, 0.0
        self.hotkey, self.recording, self.hotkey_error = base.hotkey, False, base.hotkey_error
        self.picker = ft.FilePicker()

    def go(self, view):
        self.view = view
        if self.recording:
            return self.stop_recording()
        self.render()

    def toggle_theme(self, _=None):
        data = self.core.data
        data["theme"] = "dark" if data["theme"] == "light" else "light"
        self.c = THEMES[data["theme"]]
        self.core.touch()
        self.render()

    def nav(self):
        c, items = self.c, []
        for key, label, icon in PAGES:
            on = key == self.view
            items.append(ft.Container(
                ft.Row([ft.Icon(icon, size=20, color=c["accent"] if on else c["muted"]),
                        self.text(label, 14, c["ink"] if on else c["muted"],
                                  ft.FontWeight.W_600 if on else ft.FontWeight.W_500)], spacing=12),
                height=44, padding=ft.Padding(14, 0, 14, 0), border_radius=14, ink=True,
                bgcolor=c["surface"] if on else None, on_click=lambda _, k=key: self.go(k)))
        dark = self.core.data["theme"] == "dark"
        return ft.Container(ft.Column([
            ft.Row([ft.Image(src=LOGO, width=34, height=34),
                    self.text("FoneBoost", 18, weight=ft.FontWeight.W_700, display=True)], spacing=10),
            ft.Container(height=20), *items, ft.Container(expand=True),
            ft.Container(ft.Row([
                ft.Icon(ft.Icons.LIGHT_MODE_OUTLINED if dark else ft.Icons.DARK_MODE_OUTLINED, size=19,
                        color=c["muted"]),
                self.text("Tema claro" if dark else "Tema escuro", 13, c["muted"], ft.FontWeight.W_500)],
                spacing=12), height=42, padding=ft.Padding(14, 0, 14, 0), border_radius=14, ink=True,
                on_click=self.toggle_theme),
        ], spacing=4), width=206, padding=ft.Padding(18, 6, 8, 18))

    def titlebar(self):
        c, w = self.c, self.page.window

        def minimize(_):
            w.minimized = True

        def control(icon, action, tip):
            return ft.IconButton(icon, icon_size=16, icon_color=c["muted"], tooltip=tip, on_click=action,
                                 width=40, height=32)
        return ft.Row([ft.WindowDragArea(ft.Container(height=38), expand=True),
                       control(ft.Icons.REMOVE_ROUNDED, minimize, "Minimizar"),
                       control(ft.Icons.CLOSE_ROUNDED, self.close, "Fechar"), ft.Container(width=6)],
                      spacing=0)

    def render(self):
        if self.quick:
            return self.render_quick()
        self.media_rev = self.media.rev
        c = self.c
        self.live, self.rev = {}, self.core.rev
        self.page.bgcolor = c["bg"]
        self.page.theme_mode = ft.ThemeMode.DARK if self.core.data["theme"] == "dark" else ft.ThemeMode.LIGHT
        body = {"inicio": self.home, "eq": self.equalizer, "voz": self.voice, "fone": self.device_page,
                "ajustes": self.settings_page}[self.view]()
        self.page.controls = [ft.Column([
            self.titlebar(),
            ft.Row([self.nav(), ft.Container(body, expand=True, padding=ft.Padding(14, 0, 24, 22))],
                   expand=True, spacing=0, vertical_alignment=ft.CrossAxisAlignment.STRETCH)],
            spacing=0, expand=True)]
        self.page.update()

    async def act(self, name, *args):
        """Ações vindas do ícone da barra e do atalho."""
        core = self.core
        if name == "quick":
            if (self.quick and not self.hidden) or time.monotonic() - self.hidden_at < 0.4:
                return self.hide()
            self.quick = True
            self.render()
            await self.place(True)
            await self.reveal()
        elif name == "open":
            was_quick, self.quick = self.quick, False
            self.render()
            if was_quick:
                await self.place(False)
            await self.reveal()
        elif name == "preset":
            core.use_preset(args[0])
            if not self.hidden:
                self.render()

    async def reveal(self):
        self.hidden, self.focused, self.shown_at = False, False, time.monotonic()
        self.core.engine.watch(not self.quick)
        self.page.window.visible, self.page.window.minimized = True, False
        self.page.update()
        await self.page.window.to_front()
        if self.quick:
            user = ctypes.windll.user32
            user.SetForegroundWindow(ctypes.c_void_p(self.window_handle()))
            user.GetAsyncKeyState(1), user.GetAsyncKeyState(2)  # esquece o clique que abriu o painel
            await asyncio.sleep(0.05)
            self.dock()

    def hide(self):
        self.hidden, self.hidden_at = True, time.monotonic()
        self.core.engine.watch(False)
        self.page.window.visible = False
        self.page.update()

    async def tick(self):
        core, note_at = self.core, 0
        while not self.closing:
            await asyncio.sleep(0.25 if self.hidden else 0.045)
            try:
                if self.hidden and not core.data["instant"] and time.monotonic() - self.hidden_at > LINGER:
                    return await self.leave()
                while not (self.hidden or self.quick or core.toasts.empty()):
                    self.toast(core.toasts.get())
                if core.rev != self.rev and self.grab is None and not self.hidden:
                    self.render()
                core.sync_volume()
                if self.hidden or self.page.window.minimized:
                    continue
                if (self.quick or self.view == "inicio") and time.monotonic() - self.dragging > 1 and \
                        self.shown != (round(core.volume * 100), core.muted):
                    self.show_volume()
                if self.media.rev != self.media_rev and self.grab is None and time.monotonic() - self.dragging > 1:
                    if self.quick and bool(self.media.now) != self.tall:
                        await self.place(True)
                    if self.quick or self.view == "inicio":
                        self.render()
                    self.media_rev = self.media.rev
                if self.quick:
                    if self.clicked_away():
                        self.hide()
                    continue
                proc = core.engine.proc if core.engine.running else None
                self.wave.append(self.loudness(proc.scope.data[-2160:]) if proc else 0.0)
                v = core.voice
                if self.view == "voz":
                    on = v.running and v.proc
                    self.voice_wave.append((self.loudness(v.raw_scope.data[-2160:]),
                                            self.loudness(v.proc.scope.data[-2160:])) if on else (0.0, 0.0))
                    state = (v.recording, v.playing)
                    if state != getattr(self, "voice_state", state):
                        self.render()
                    self.voice_state = state
                    if v.recording:
                        self.rec_label.value = self.rec_text()
                        self.rec_label.update()
                if self.view == "eq":
                    self.spectrum(proc.scope.data[-2048:] if proc else np.zeros(2048, "f4"))
                for name, draw in (("hero", self.draw_hero), ("eq", self.draw_eq), ("voz", self.draw_voice)):
                    canvas, size = self.live.get(name), self.sizes.get(name)
                    if canvas and size and size[0] > 40:
                        shapes = draw(size)
                        if shapes != canvas.shapes:
                            canvas.shapes = shapes
                            canvas.update()
                note_at += 1
                if self.view == "inicio" and note_at % 8 == 0 and self.note.value != self.limiter_note():
                    self.note.value = self.limiter_note()
                    self.note.update()
            except RuntimeError:
                if self.closing:
                    return
                raise

    async def close(self, _=None):
        """Fechar só esconde: o som continua, e o ícone da barra traz tudo de volta."""
        self.hide()
        if not self.core.data["tray_hint"]:
            self.core.data["tray_hint"] = True
            self.core.touch()
            self.base.tray.notify("Continuo aqui, ao lado do relógio. Para encerrar, use o botão direito e Sair.")

    async def leave(self):
        """Encerra só a janela; o som, o ícone e o atalho continuam em `segundo_plano`."""
        if not self.closing:
            self.closing = True
            self.base.window_left(self)
            with contextlib.suppress(RuntimeError):  # a janela some antes de responder
                await self.page.window.destroy()

    async def on_window(self, e):
        if e.type == ft.WindowEventType.CLOSE:
            await self.close()
        elif e.type == ft.WindowEventType.BLUR and self.quick and not self.hidden:
            self.hide()

    async def open(self, first="open"):
        page, w = self.page, self.page.window
        page.title, page.padding, page.spacing = "FoneBoost", 0, 0
        page.theme = page.dark_theme = ft.Theme(font_family=FONT, color_scheme_seed="#E04410")
        (w.width, w.height), w.min_width, w.min_height = FULL, 1080, 700
        w.title_bar_hidden = w.title_bar_buttons_hidden = w.prevent_close = True
        icon = str(ASSETS / "icone.ico")
        if os.path.exists(icon):
            w.icon = icon
        w.on_event = self.on_window
        page.services.append(self.picker)
        page.on_keyboard_event = self.on_key
        self.hidden = True  # nasce fora da vista, já no tamanho certo
        if first == "open":
            self.render()
            await w.center()
            await self.reveal()
        else:
            await self.act(first)
        page.run_task(self.tick)
