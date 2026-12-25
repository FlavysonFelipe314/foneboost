"""Painel rápido, encostado na barra de tarefas."""
import asyncio
import ctypes
import time
from ctypes import wintypes

import flet as ft

from .tema import FULL, QUICK, title_of


class AppBar(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("window", wintypes.HWND), ("message", wintypes.UINT),
                ("edge", wintypes.UINT), ("rect", wintypes.RECT), ("param", wintypes.LPARAM)]


class Painel:
    def render_quick(self):
        c, core, d = self.c, self.core, self.core.device
        self.live, self.rev, self.media_rev = {}, core.rev, self.media.rev
        self.page.bgcolor = c["surface"]
        self.page.theme_mode = ft.ThemeMode.DARK if core.data["theme"] == "dark" else ft.ThemeMode.LIGHT
        on = core.engine.running
        facts = [self.text("Efeito ligado" if on else "Efeito desligado", 12, c["accent"] if on else c["muted"])]
        if d and d["battery"] is not None:
            facts.append(self.battery(d["battery"], c["muted"]))
        head = ft.Row([self.art(d, 64), ft.Column([
            self.text(title_of(d) if d else "Nenhum fone", 16, weight=ft.FontWeight.W_700, display=True,
                      max_lines=1, overflow=ft.TextOverflow.ELLIPSIS), ft.Row(facts, spacing=10)], spacing=0, expand=True),
            ft.Switch(value=on, disabled=not d, on_change=lambda e: core.power(e.control.value),
                      active_color="#FFFFFF", active_track_color=c["accent"], inactive_thumb_color=c["muted"],
                      inactive_track_color=c["soft"], track_outline_color=ft.Colors.TRANSPARENT)], spacing=10)

        def toggle(key, icon, label, on_value, off_value):
            active = core.sound[key] != off_value

            def flip(_):
                core.set(**{key: off_value if active else on_value})
                self.render()
            return ft.Container(ft.Column([
                ft.Icon(icon, size=20, color=c["accent"] if active else c["muted"]),
                self.text(label, 12, c["ink"] if active else c["muted"], ft.FontWeight.W_500)], spacing=3,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER, alignment=ft.MainAxisAlignment.CENTER),
                bgcolor=c["tint"] if active else c["soft"], border_radius=14, height=62, expand=1, on_click=flip,
                alignment=ft.Alignment.CENTER)
        self.page.controls = [ft.Container(ft.Column([
            head, *([self.player(c["soft"], c["ink"], c["muted"])] if self.media.now else []),
            *self.levels(), self.preset_chips(auto=True),
            ft.Row([toggle("level", ft.Icons.COMPRESS_ROUNDED, "Nivelar", 0.8, 0.0),
                    toggle("width", ft.Icons.SURROUND_SOUND_OUTLINED, "Palco amplo", 1.6, 1.0),
                    toggle("clean", ft.Icons.RECORD_VOICE_OVER_OUTLINED, "Limpar vozes", 0.9, 0.0)], spacing=8),
            ft.Row([self.button("Abrir FoneBoost", ft.Icons.OPEN_IN_FULL_ROUNDED,
                                lambda _: self.page.run_task(self.act, "open"), expand=1)])],
            spacing=12, scroll=ft.ScrollMode.HIDDEN), padding=18, expand=True)]
        self.page.update()

    async def place(self, quick):
        """Troca o tamanho da janela; o painel rápido fica junto do relógio."""
        w = self.page.window
        width, height = QUICK if quick else FULL
        if quick and self.media.now:
            height += 84
        self.tall = bool(self.media.now)
        w.always_on_top = w.skip_task_bar = quick
        w.min_width, w.min_height = (width, height) if quick else (1080, 700)
        w.resizable = not quick
        self.page.update()          # o limite mínimo precisa valer antes do novo tamanho
        await asyncio.sleep(0.05)
        w.width, w.height = width, height
        self.page.update()
        if quick:
            # Com o PC ocupado, o novo limite mínimo demora: confere e insiste.
            for _ in range(25):
                await asyncio.sleep(0.04)
                if self.dock(width, height):
                    break
        else:
            await w.center()

    def dock(self, width=0, height=0):
        """Encosta o painel na barra de tarefas, sem cobri-la, em qualquer lado da tela."""
        handle, user = ctypes.c_void_p(self.window_handle()), ctypes.windll.user32
        area, box, bar = wintypes.RECT(), wintypes.RECT(), AppBar()
        user.SystemParametersInfoW(0x30, 0, ctypes.byref(area), 0)
        bar.size = ctypes.sizeof(bar)
        # A área livre do Windows nem sempre desconta a barra (ex.: ocultação automática).
        if ctypes.windll.shell32.SHAppBarMessage(5, ctypes.byref(bar)):
            r = bar.rect
            if bar.edge == 3:
                area.bottom = min(area.bottom, r.top)
            elif bar.edge == 2:
                area.right = min(area.right, r.left)
            elif bar.edge == 1:
                area.top = max(area.top, r.bottom)
            else:
                area.left = max(area.left, r.right)
        if width:
            scale = (user.GetDpiForWindow(handle) or 96) / 96
            width, height = round(width * scale), round(height * scale)
            user.SetWindowPos(handle, None, 0, 0, width, height, 0x0002 | 0x0004 | 0x0010)
        user.GetWindowRect(handle, ctypes.byref(box))
        good = not width or abs(box.right - box.left - width) <= 2 and abs(box.bottom - box.top - height) <= 2
        width, height, gap = box.right - box.left, box.bottom - box.top, 12
        x = area.left + gap if bar.edge == 0 else area.right - width - gap
        y = area.top + gap if bar.edge == 1 else area.bottom - height - gap
        user.SetWindowPos(handle, None, int(x), int(max(area.top, y)), 0, 0, 0x0001 | 0x0004 | 0x0010)
        return good

    def window_handle(self):
        """Janela do Flet, para saber do foco e dos cliques fora dela."""
        if not self.hwnd:
            import psutil
            pids = {p.pid for p in psutil.Process().children() if p.name().lower() == "flet.exe"}
            user, pid, kind = ctypes.windll.user32, wintypes.DWORD(), ctypes.create_unicode_buffer(64)

            @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
            def each(handle, _):
                user.GetWindowThreadProcessId(ctypes.c_void_p(handle), ctypes.byref(pid))
                user.GetClassNameW(ctypes.c_void_p(handle), kind, 64)
                if pid.value in pids and kind.value.startswith("FLUTTER_RUNNER"):
                    self.hwnd = handle  # vale também enquanto ela ainda está oculta
                return True
            user.EnumWindows(each, None)
        return self.hwnd

    def clicked_away(self):
        """Verdadeiro quando o painel perdeu o foco ou houve clique fora dele."""
        handle, user = self.window_handle(), ctypes.windll.user32
        if not handle or time.monotonic() - self.shown_at < 0.35:
            return False
        front = user.GetForegroundWindow() & 0xFFFFFFFF == handle & 0xFFFFFFFF
        if front:
            self.focused = True
        elif self.focused:
            return True
        if (user.GetAsyncKeyState(1) | user.GetAsyncKeyState(2)) & 0x8001:
            point, box = wintypes.POINT(), wintypes.RECT()
            user.GetCursorPos(ctypes.byref(point))
            user.GetWindowRect(ctypes.c_void_p(handle), ctypes.byref(box))
            return not (box.left <= point.x < box.right and box.top <= point.y < box.bottom)
        return False
