"""Tela do equalizador, com a curva que se arrasta."""
import math

import flet as ft

from ..audio import equalizador
from .tema import FMAX, FMIN, GRAPH_DB, signed


class Equalizacao:
    @staticmethod
    def fx(freq, width):
        return width * math.log(freq / FMIN) / math.log(FMAX / FMIN)

    @staticmethod
    def gy(gain, height):
        return height / 2 - gain / GRAPH_DB * (height / 2)

    def equalizer(self):
        c, core, p = self.c, self.core, self.core.sound
        graph = ft.GestureDetector(self.canvas("eq", 330), on_pan_down=self.eq_down, on_pan_update=self.eq_move,
                                   on_pan_end=self.eq_up, on_double_tap_down=self.eq_zero, drag_interval=16,
                                   mouse_cursor=ft.MouseCursor.CLICK, expand=True)
        self.values = [self.text(signed(g), 14, weight=ft.FontWeight.W_600, text_align=ft.TextAlign.CENTER)
                       for g in p["gains"]]
        legend = ft.Row([ft.Column([v, self.text(f"{f // 1000}k" if f >= 1000 else str(f), 12, c["muted"])],
                                   spacing=0, horizontal_alignment=ft.CrossAxisAlignment.CENTER, expand=1)
                         for f, v in zip(equalizador.BANDS, self.values)], spacing=0)
        custom = p["preset"] in core.data["custom"]
        tools = ft.Row([
            *([self.button("Excluir", ft.Icons.DELETE_OUTLINE_ROUNDED, self.delete_preset)] if custom else []),
            self.button("Zerar", ft.Icons.RESTART_ALT_ROUNDED, lambda _: (core.use_preset("Neutro"), self.render())),
            self.button("Salvar perfil", ft.Icons.BOOKMARK_ADD_OUTLINED, self.save_preset, primary=True)], spacing=8)
        self.balance_label = self.text(self.balance_text(p["balance"]), 13, c["muted"])

        def balance(v):
            v = 0.0 if abs(v) < 0.06 else v
            core.set(balance=v)
            self.balance_label.value = self.balance_text(v)
        return ft.Column([
            self.card(ft.Column([
                self.heading("Equalizador", "Arraste os pontos. Dois cliques zeram uma faixa.", tools),
                ft.Row([graph]), legend], spacing=12)),
            ft.Row([
                self.card(ft.Column([self.heading("Perfis"), self.preset_chips()], spacing=14), expand=6, height=158),
                self.card(ft.Column([
                    ft.Row([self.text("Equilíbrio", 16, weight=ft.FontWeight.W_600, display=True), self.balance_label],
                           alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                    self.slider(p["balance"], -1, 1, 0.05, balance, two_sided=True),
                    ft.Row([self.text("Esquerdo", 12, c["muted"]), self.text("Direito", 12, c["muted"])],
                           alignment=ft.MainAxisAlignment.SPACE_BETWEEN)], spacing=6), expand=4, height=158)],
                spacing=16)], spacing=16, scroll=ft.ScrollMode.AUTO)

    @staticmethod
    def balance_text(v):
        return "Centro" if v == 0 else f"{abs(v) * 100:.0f}% {'esquerda' if v < 0 else 'direita'}"

    def eq_set(self, position, zero=False):
        w, h = self.sizes.get("eq", (0, 0))
        if not w or self.grab is None:
            return
        gain = 0.0 if zero else round((h / 2 - position.y) / (h / 2) * GRAPH_DB * 2) / 2
        gain = max(-equalizador.MAX_GAIN, min(equalizador.MAX_GAIN, gain))
        gains = list(self.core.sound["gains"])
        if gains[self.grab] != gain:
            gains[self.grab] = gain
            self.core.set(gains=gains, preset="Personalizado")
            self.values[self.grab].value = signed(gain)
            self.values[self.grab].update()

    def eq_down(self, e):
        w, _ = self.sizes.get("eq", (0, 0))
        if w:
            x = e.local_position.x
            self.grab = min(range(10), key=lambda i: abs(self.fx(equalizador.BANDS[i], w) - x))

    def eq_move(self, e):
        self.eq_set(e.local_position)

    def eq_up(self, _):
        self.grab = None
        self.render()

    def eq_zero(self, e):
        self.eq_down(e)
        self.eq_set(e.local_position, zero=True)
        self.eq_up(e)

    def save_preset(self, _):
        c, core = self.c, self.core
        field = ft.TextField(label="Nome do perfil", autofocus=True, border_radius=12, max_length=22,
                             focused_border_color=c["accent"], cursor_color=c["accent"])

        def save(_):
            name = (field.value or "").strip()
            if not name or name in equalizador.PRESETS or name == "Personalizado":
                field.error = "Escolha outro nome" if name else "Digite um nome"
                field.update()
                return
            core.data["custom"][name] = list(core.sound["gains"])
            core.set(preset=name)
            self.page.pop_dialog()
            self.render()
        field.on_submit = save
        self.page.show_dialog(ft.AlertDialog(
            title=self.text("Salvar perfil", 20, weight=ft.FontWeight.W_600, display=True), content=field,
            bgcolor=c["surface"], shape=ft.RoundedRectangleBorder(radius=22),
            actions=[self.button("Cancelar", ft.Icons.CLOSE_ROUNDED, lambda _: self.page.pop_dialog()),
                     self.button("Salvar", ft.Icons.CHECK_ROUNDED, save, primary=True)]))

    def delete_preset(self, _):
        name = self.core.profile["preset"]
        self.core.data["custom"].pop(name, None)
        self.core.set(preset="Personalizado")
        self.toast(f"Perfil “{name}” excluído")
        self.render()
