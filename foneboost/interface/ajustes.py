"""Tela de ajustes: atalho do painel rápido, aparência e informações."""
import webbrowser

import flet as ft

from .. import __version__
from ..sistema import atalho

SITE = "https://github.com/FlavysonFelipe314/foneboost"


class Ajustes:
    def record_hotkey(self, _=None):
        self.recording, self.hotkey_error = True, None
        self.hotkey.set(None)  # senão o atalho atual abriria o painel no meio da escolha
        self.render()

    def stop_recording(self, _=None):
        self.recording = False
        if self.core.data["hotkey"]:
            self.hotkey.set(self.core.data["hotkey"])
        self.render()

    def on_key(self, e):
        if not self.recording:
            return
        if e.key == "Escape":
            return self.stop_recording()
        combo = atalho.from_event(e.key, e.ctrl, e.alt, e.shift, e.meta)
        if combo:
            self.choose_hotkey(combo)

    def choose_hotkey(self, combo):
        self.hotkey_error = combo and atalho.problem(combo)
        if not self.hotkey_error and not self.hotkey.set(combo):
            self.hotkey_error = f"{combo} já é usado por outro programa. Tente outro."
        if self.hotkey_error:
            self.recording = True
        else:
            self.recording = False
            self.core.data["hotkey"] = combo
            self.core.touch()
        self.render()

    def toggle_instant(self, _=None):
        self.core.data["instant"] = not self.core.data["instant"]
        self.core.touch()
        self.render()

    def keycaps(self, combo):
        c = self.c
        return ft.Row([ft.Container(self.text(part, 15, weight=ft.FontWeight.W_600), bgcolor=c["soft"],
                                    border=ft.Border.all(1, c["line"]), border_radius=10,
                                    padding=ft.Padding(14, 8, 14, 8)) for part in combo.split("+")], spacing=8)

    def settings_page(self):
        c, core = self.c, self.core
        combo = core.data["hotkey"]
        if self.recording:
            shown = ft.Container(self.text("Aperte a combinação que você quer usar", 15, c["accent"], ft.FontWeight.W_600),
                                 bgcolor=c["tint"], border_radius=12, padding=ft.Padding(16, 10, 16, 10))
            actions = [self.button("Cancelar", ft.Icons.CLOSE_ROUNDED, self.stop_recording)]
        else:
            shown = self.keycaps(combo) if combo else self.text("Desligado", 15, c["muted"])
            actions = [self.button("Mudar atalho" if combo else "Criar atalho", ft.Icons.KEYBOARD_ROUNDED,
                                   self.record_hotkey, primary=True)]
            if combo != atalho.PADRAO:
                actions.append(self.button(f"Usar {atalho.PADRAO}", ft.Icons.RESTART_ALT_ROUNDED,
                                           lambda _: self.choose_hotkey(atalho.PADRAO)))
            if combo:
                actions.append(self.button("Desligar", ft.Icons.BLOCK_ROUNDED, lambda _: self.choose_hotkey(None)))
        note = self.hotkey_error or "Funciona em qualquer programa. Aperte de novo para fechar o painel."
        keys = self.card(ft.Column([
            self.heading("Atalho do painel rápido", "Abre volume, reforço e perfis sem sair do que você está fazendo."),
            ft.Row([shown], height=44), ft.Row(actions, spacing=8),
            self.text(note, 13, c["accent"] if self.hotkey_error else c["muted"])], spacing=14))
        look = self.card(ft.Row([
            ft.Column([self.text("Tema escuro", 16, weight=ft.FontWeight.W_600),
                       self.text("Mais confortável à noite.", 13, c["muted"])], spacing=2, expand=True),
            self.switch(core.data["theme"] == "dark", self.toggle_theme)]))
        fast = self.card(ft.Row([
            ft.Column([self.text("Painel instantâneo", 16, weight=ft.FontWeight.W_600),
                       self.text("Deixa a janela pronta na memória (uns 250 MB a mais). Desligado, o painel "
                                 "leva uns 2 segundos para abrir depois de um tempo parado.", 13, c["muted"])],
                      spacing=2, expand=True),
            self.switch(core.data["instant"], self.toggle_instant)], spacing=20))
        about = self.card(ft.Column([
            self.heading(f"FoneBoost {__version__}", "Todo o som é tratado neste computador. Nada é gravado nem enviado sem você pedir."),
            self.text("Usa YAMNet (Google) para reconhecer o que toca, RNNoise (Xiph.Org) para limpar vozes e "
                      "Flet na interface. As licenças acompanham o app.", 13, c["muted"]),
            ft.Row([self.button("Ver no GitHub", ft.Icons.CODE_ROUNDED, lambda _: webbrowser.open(SITE))])], spacing=12))
        return ft.Column([keys, fast, look, about], spacing=16, scroll=ft.ScrollMode.AUTO)
