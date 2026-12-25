"""Peças reaproveitadas pelas telas: textos, cartões, botões e controles."""
import os

import flet as ft
import flet.canvas as cv

from . import desenhos
from .tema import DISPLAY, FONT


class Pecas:
    def text(self, value, size=14, color=None, weight=None, display=False, **kw):
        return ft.Text(value, size=size, color=color or self.c["ink"], weight=weight or ft.FontWeight.W_400,
                       font_family=DISPLAY if display else FONT, **kw)

    def card(self, content, padding=22, **kw):
        kw.setdefault("bgcolor", self.c["surface"])
        return ft.Container(content, padding=padding, border_radius=22, **kw)

    def heading(self, title, note=None, trailing=None):
        words = [self.text(title, 16, weight=ft.FontWeight.W_600, display=True)]
        if note:
            words.append(self.text(note, 13, self.c["muted"]))
        return ft.Row([ft.Column(words, spacing=2, expand=True), *([trailing] if trailing else [])],
                      vertical_alignment=ft.CrossAxisAlignment.START)

    def chip(self, label, selected, on_click):
        c = self.c
        return ft.Container(
            self.text(label, 13, c["on"] if selected else c["ink"],
                      ft.FontWeight.W_600 if selected else ft.FontWeight.W_500),
            bgcolor=c["accent"] if selected else c["soft"], border_radius=99, on_click=on_click,
            padding=ft.Padding(15, 8, 15, 9), animate=ft.Animation(160, ft.AnimationCurve.EASE_OUT))

    def button(self, label, icon, on_click, primary=False, disabled=False, expand=None):
        c = self.c
        fg = c["muted"] if disabled else c["on"] if primary else c["ink"]
        return ft.Container(
            ft.Row([ft.Icon(icon, size=18, color=fg), self.text(label, 14, fg, ft.FontWeight.W_600)],
                   spacing=8, tight=True, alignment=ft.MainAxisAlignment.CENTER),
            bgcolor=c["accent"] if primary and not disabled else c["soft"], border_radius=14, height=42,
            padding=ft.Padding(16, 0, 18, 0), on_click=None if disabled else on_click, expand=expand,
            opacity=0.55 if disabled else 1)

    def slider(self, value, low, high, step, on_change, two_sided=False):
        def snapped(e):
            on_change(round(round(e.control.value / step) * step, 2))
        return ft.Slider(value=value, min=low, max=high,
                         active_color=self.c["line" if two_sided else "accent"], inactive_color=self.c["line"],
                         thumb_color=self.c["accent"], padding=ft.Padding(4, 6, 4, 6),
                         on_change=snapped)

    def switch(self, value, on_change):
        c = self.c
        return ft.Switch(value=value, on_change=lambda e: on_change(e.control.value),
                         active_color="#FFFFFF", active_track_color=c["accent"],
                         inactive_thumb_color=c["muted"], inactive_track_color=c["soft"],
                         track_outline_color=ft.Colors.TRANSPARENT)

    def art(self, device, size):
        look = self.core.data["art"].get(device["label"], {}) if device else {}
        if look.get("photo") and os.path.exists(look["photo"]):
            return ft.Image(src=look["photo"], width=size, height=size * 0.775, fit=ft.BoxFit.CONTAIN,
                            border_radius=18)
        return ft.Image(src=desenhos.art(device["shape"] if device else "buds", look.get("color", "Preto")),
                        width=size, height=size * 0.775, fit=ft.BoxFit.CONTAIN)

    def canvas(self, name, height, **kw):
        def resized(e):
            self.sizes[name] = (e.width, e.height)
        self.live[name] = cv.Canvas(shapes=[], height=height, on_resize=resized, expand=True, **kw)
        return self.live[name]

    def toast(self, message):
        c = self.c
        self.page.show_dialog(ft.SnackBar(
            ft.Text(message, color=c["bg"], font_family=FONT, size=14), bgcolor=c["ink"],
            behavior=ft.SnackBarBehavior.FLOATING, duration=3500, width=460,
            shape=ft.RoundedRectangleBorder(radius=14)))

    def battery(self, value, color):
        icon = (ft.Icons.BATTERY_FULL_ROUNDED if value > 85 else ft.Icons.BATTERY_5_BAR_ROUNDED if value > 55
                else ft.Icons.BATTERY_3_BAR_ROUNDED if value > 20 else ft.Icons.BATTERY_ALERT_ROUNDED)
        return ft.Row([ft.Icon(icon, size=17, color=color), self.text(f"{value}%", 14, color, ft.FontWeight.W_500)],
                      spacing=4, tight=True)
