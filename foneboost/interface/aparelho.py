"""Tela do fone: aparência, dados e troca de aparelho."""

import flet as ft

from . import desenhos
from .tema import title_of


class Aparelho:
    def device_page(self):
        c, core, d = self.c, self.core, self.core.device
        if not d:
            hero = self.card(ft.Row([self.art(None, 200), ft.Column([
                self.text("Nenhum fone conectado", 24, weight=ft.FontWeight.W_700, display=True),
                self.text("Conecte pelo Bluetooth ou pelo cabo. O FoneBoost reconhece e cria um perfil só dele.",
                          14, c["muted"], width=380)], spacing=6)], spacing=24))
        else:
            look = core.data["art"].setdefault(d["label"], {})

            def paint(name):
                look.update(color=name, photo=None)
                core.touch()
                self.render()
            dots = ft.Row([ft.Container(
                width=26, height=26, border_radius=13, bgcolor=colors[1], tooltip=name,
                border=ft.Border.all(3, c["accent"] if look.get("color", "Preto") == name and not look.get("photo")
                                     else c["line"]), on_click=lambda _, n=name: paint(n))
                for name, colors in desenhos.COLORS.items()], spacing=8)
            noise = {True: "Tem cancelamento ativo. Ele é ligado no próprio fone ou no app da marca.",
                     False: "Este modelo não tem cancelamento ativo do som ambiente.",
                     None: "Não sei se este modelo tem cancelamento ativo."}[d["anc"]]
            facts = [("Marca", d["brand"] or "Não identificada"), ("Tipo", d["kind_label"]),
                     ("Conexão", "Bluetooth" if d["bluetooth"] else "Direta no PC"),
                     ("Bateria", f"{d['battery']}%" if d["battery"] is not None else "Não informada"),
                     ("Ruído externo", noise)]
            hero = self.card(ft.Row([
                ft.Column([ft.Container(self.art(d, 300), width=340, height=260, border_radius=20,
                                        bgcolor=c["soft"], alignment=ft.Alignment.CENTER),
                           ft.Row([dots, self.button("Usar foto", ft.Icons.ADD_PHOTO_ALTERNATE_OUTLINED, self.pick_photo)],
                                  width=340, alignment=ft.MainAxisAlignment.SPACE_BETWEEN)], spacing=14),
                ft.Column([self.text(title_of(d), 26, weight=ft.FontWeight.W_700, display=True), ft.Container(height=6),
                           *[ft.Row([self.text(k, 14, c["muted"], width=112), self.text(v, 14, expand=True,
                                     weight=ft.FontWeight.W_500)], vertical_alignment=ft.CrossAxisAlignment.START)
                             for k, v in facts]], spacing=12, expand=True)],
                spacing=28, vertical_alignment=ft.CrossAxisAlignment.START))

        def item(o):
            on = bool(d and o["guid"] == d["guid"])
            return ft.Container(ft.Row([
                self.art(o, 58), ft.Column([
                    self.text(title_of(o), 14, weight=ft.FontWeight.W_600),
                    self.text("Em uso agora" if on else "Clique para usar", 12, c["accent"] if on else c["muted"])],
                    spacing=0, expand=True),
                ft.Icon(ft.Icons.CHECK_CIRCLE_ROUNDED if on else ft.Icons.CHEVRON_RIGHT_ROUNDED, size=20,
                        color=c["accent"] if on else c["muted"])], spacing=14),
                padding=ft.Padding(12, 8, 16, 8), border_radius=16, bgcolor=c["tint"] if on else c["soft"], expand=1,
                on_click=None if on else lambda _: core.select(o["label"]))
        rows = [ft.Row([item(o) for o in core.outputs[i:i + 2]], spacing=12) for i in range(0, len(core.outputs), 2)]
        return ft.Column([hero, self.card(ft.Column([
            self.heading("Aparelhos ligados", "Cada um guarda o próprio volume, equalizador e efeitos."), *rows],
            spacing=12))], spacing=16, scroll=ft.ScrollMode.AUTO)

    async def pick_photo(self, _):
        files = await self.picker.pick_files(dialog_title="Escolha uma foto do fone",
                                             file_type=ft.FilePickerFileType.IMAGE)
        if files and self.core.device:
            self.core.data["art"].setdefault(self.core.device["label"], {})["photo"] = files[0].path
            self.core.touch()
            self.render()
