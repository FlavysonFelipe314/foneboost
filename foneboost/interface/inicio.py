"""Tela inicial: volume, reforço, perfis, efeitos e o que está tocando."""
import time

import flet as ft

from ..audio import equalizador
from ..ia import decisao
from .tema import signed, title_of


class Inicio:
    def home(self):
        c, core, d = self.c, self.core, self.core.device
        on, white, grey = core.engine.running, "#FFFFFF", "#A9B0BD"
        if d:
            facts = [self.text(" · ".join(filter(None, [d["brand"], d["kind_label"]])), 14, grey)]
            if d["battery"] is not None:
                facts.append(self.battery(d["battery"], grey))
            name = title_of(d)
        else:
            name, facts = "Nenhum fone conectado", [self.text("Conecte o fone ao PC. Ele aparece aqui sozinho.", 14, grey)]
        power = ft.Container(
            ft.Row([ft.Icon(ft.Icons.POWER_SETTINGS_NEW_ROUNDED, size=20, color=c["on"] if not on else "#15171D"),
                    self.text("Desligar efeito" if on else "Ligar efeito", 15, c["on"] if not on else "#15171D",
                              ft.FontWeight.W_600)], spacing=9, tight=True),
            bgcolor=white if on else c["accent"], border_radius=16, height=48, padding=ft.Padding(18, 0, 22, 0),
            on_click=(lambda _: core.power(not core.data["on"])) if d else None, opacity=1 if d else 0.4)
        compare = ft.Container(
            self.text("Ouvir original" if not core.bypass else "Voltar ao meu som", 14, white, ft.FontWeight.W_500),
            border_radius=16, height=48, padding=ft.Padding(18, 0, 18, 0), alignment=ft.Alignment.CENTER,
            bgcolor="#2EFFFFFF" if core.bypass else "#17FFFFFF", on_click=self.compare, visible=on)
        hero = ft.Container(ft.Stack([
            ft.Container(self.canvas("hero", 150), left=0, right=0, bottom=0, height=150),
            ft.Container(self.art(d, 376), right=22, top=12, opacity=1 if d else 0.35),
            ft.Container(self.player("#1FFFFFFF", white, grey), left=22, bottom=20, width=430),
            ft.Container(ft.Column([
                self.text(name, 32, white, ft.FontWeight.W_700, display=True, max_lines=2,
                          overflow=ft.TextOverflow.ELLIPSIS),
                ft.Row(facts, spacing=16), ft.Container(height=14),
                ft.Row([power, compare], spacing=10)], spacing=6), left=32, top=28, width=460),
        ]), height=322, border_radius=28, clip_behavior=ft.ClipBehavior.HARD_EDGE,
            gradient=ft.LinearGradient([c["hero"], c["hero2"]], begin=ft.Alignment.TOP_LEFT,
                                       end=ft.Alignment.BOTTOM_RIGHT))

        self.note = self.text(self.limiter_note(), 13, c["muted"])

        volume = self.card(ft.Column([*self.levels(), self.note], spacing=4), expand=5, height=190)
        sound = self.card(ft.Column([self.heading("Perfil de som", self.auto_note(), self.auto_switch()),
                                   self.preset_chips()], spacing=12),
                          expand=6, height=190)
        tiles = ft.Row([
            self.effect("level", ft.Icons.COMPRESS_ROUNDED, "Nivelar volume",
                        "Sobe trechos baixos e segura os altos", 0.8, 0.0),
            self.effect("width", ft.Icons.SURROUND_SOUND_OUTLINED, "Palco amplo",
                        "Abre o som entre os dois lados", 1.6, 1.0),
            self.effect("clean", ft.Icons.RECORD_VOICE_OVER_OUTLINED, "Limpar vozes",
                        "Para chamadas e aulas, não para música", 0.9, 0.0)], spacing=16)
        return ft.Column([hero, ft.Row([volume, sound], spacing=16), tiles], spacing=16,
                         scroll=ft.ScrollMode.AUTO)

    def levels(self):
        """Volume do fone (0 a 100%) e o reforço além dele."""
        c, core = self.c, self.core
        self.volume_label = self.text("", 18, weight=ft.FontWeight.W_700, display=True)
        self.boost_label = self.text(f"{signed(core.profile['boost'])} dB", 18, weight=ft.FontWeight.W_700, display=True)
        self.mute_icon = ft.IconButton(ft.Icons.VOLUME_UP_ROUNDED, icon_size=20, width=38, height=38,
                                       on_click=lambda _: (core.set_mute(not core.muted), self.show_volume(True)))

        def volume(v):
            self.dragging = time.monotonic()
            core.set_volume(v / 100)
            self.show_volume(moving=True)

        def boost(v):
            core.set(boost=v)
            self.boost_label.value = f"{signed(v)} dB"
        self.volume_slider = self.slider(core.volume * 100, 0, 100, 1, volume)
        self.show_volume(silent=True)

        def row(icon, label, value, slider):
            return ft.Row([icon, ft.Column([
                ft.Row([self.text(label, 14, weight=ft.FontWeight.W_600), value],
                       alignment=ft.MainAxisAlignment.SPACE_BETWEEN), slider], spacing=0, expand=True)], spacing=8)
        extra = ft.Container(ft.Icon(ft.Icons.ROCKET_LAUNCH_OUTLINED, size=20, color=c["muted"]), width=38, height=38,
                             alignment=ft.Alignment.CENTER)
        return [row(self.mute_icon, "Volume", self.volume_label, self.volume_slider),
                row(extra, "Reforço", self.boost_label, self.slider(core.profile["boost"], 0, equalizador.MAX_GAIN, 0.5, boost))]

    def show_volume(self, update=False, moving=False, silent=False):
        core, c = self.core, self.c
        percent = round(core.volume * 100)
        self.volume_label.value = "Mudo" if core.muted else f"{percent}%"
        self.mute_icon.icon = ft.Icons.VOLUME_OFF_ROUNDED if core.muted else ft.Icons.VOLUME_UP_ROUNDED
        self.mute_icon.icon_color = c["accent"] if core.muted else c["muted"]
        self.mute_icon.tooltip = "Tirar do mudo" if core.muted else "Silenciar"
        if not moving:
            self.volume_slider.value = percent
        self.shown = (percent, core.muted)
        if not silent:
            for control in (self.volume_label, self.mute_icon, *([] if moving else [self.volume_slider])):
                control.update()

    def player(self, bgcolor, ink, muted):
        """Capa, título e botões do que está tocando; some quando nada toca."""
        now, press = self.media.now, self.media.press
        if not now:
            return ft.Container()
        if now["cover"]:
            cover = ft.Image(src=now["cover"], width=52, height=52, fit=ft.BoxFit.COVER, border_radius=11,
                             gapless_playback=True)
        else:
            cover = ft.Container(ft.Icon(ft.Icons.MUSIC_NOTE_ROUNDED, size=22, color=muted), width=52, height=52,
                                 border_radius=11, bgcolor="#22808080", alignment=ft.Alignment.CENTER)

        def key(icon, action, tip, size=24):
            return ft.IconButton(icon, icon_size=size, icon_color=ink, width=38, height=38, padding=0, tooltip=tip,
                                 disabled=not now[action], opacity=1 if now[action] else 0.3,
                                 on_click=lambda _: press(action))
        return ft.Container(ft.Row([
            cover, ft.Column([
                self.text(now["title"], 14, ink, ft.FontWeight.W_600, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                self.text(" · ".join(filter(None, [now["artist"], now["app"]])), 12, muted, max_lines=1,
                          overflow=ft.TextOverflow.ELLIPSIS)], spacing=1, expand=True),
            ft.Row([key(ft.Icons.SKIP_PREVIOUS_ROUNDED, "previous", "Anterior"),
                    key(ft.Icons.PAUSE_ROUNDED if now["playing"] else ft.Icons.PLAY_ARROW_ROUNDED, "toggle",
                        "Pausar" if now["playing"] else "Tocar", 30),
                    key(ft.Icons.SKIP_NEXT_ROUNDED, "next", "Próxima")], spacing=0)], spacing=12),
            bgcolor=bgcolor, border_radius=18, padding=ft.Padding(10, 10, 8, 10))

    def compare(self, _=None):
        self.core.set_bypass(not self.core.bypass)
        self.render()

    def effect(self, key, icon, title, note, on_value, off_value):
        c, core = self.c, self.core
        active = core.sound[key] != off_value

        def change(value):
            core.set(**{key: on_value if value else off_value})
            self.render()
        return self.card(ft.Row([
            ft.Container(ft.Icon(icon, size=20, color=c["accent"] if active else c["muted"]), width=42, height=42,
                         border_radius=13, bgcolor=c["tint"] if active else c["soft"], alignment=ft.Alignment.CENTER),
            ft.Column([self.text(title, 14, weight=ft.FontWeight.W_600),
                       self.text(note, 12, c["muted"], max_lines=2)], spacing=1, expand=True,
                      alignment=ft.MainAxisAlignment.CENTER),
            self.switch(active, change)], spacing=12), padding=ft.Padding(16, 12, 10, 12), expand=1, height=92)

    def limiter_note(self):
        engine = self.core.engine
        held = engine.proc.reduction if engine.running else 0
        if not engine.running:
            return "Ligue o efeito para ouvir a diferença."
        if self.core.bypass:
            return "Você está ouvindo o som original."
        if held < 0.5:
            return "Som limpo, com folga para subir."
        if held < 6:
            return f"Limitador segurando {held:.0f} dB nos picos."
        return f"Limitador segurando {held:.0f} dB. Subir mais quase não muda."

    def auto_note(self):
        core = self.core
        if not core.data["auto"]:
            return "Escolha um, ou deixe a IA ajustar pelo que toca"
        if not core.engine.running:
            return "Automático: ligue o efeito para a IA ouvir"
        return f"IA ouviu: {decisao.SCENES[core.scene][0]}" if core.scene else "IA ouvindo, som neutro até ter certeza"

    def set_auto(self, on):
        self.core.set_auto(on)
        self.render()

    def auto_switch(self):
        return ft.Row([self.text("Automático", 13, self.c["muted"], ft.FontWeight.W_500),
                       self.switch(self.core.data["auto"], self.set_auto)], spacing=6, tight=True)

    def preset_chips(self, auto=False):
        core, p = self.core, self.core.sound

        def pick(name):
            core.use_preset(name)
            self.render()
        first = [self.chip("Automático", core.data["auto"], lambda _: self.set_auto(not core.data["auto"]))] if auto else []
        chosen = None if auto and core.data["auto"] else p["preset"]
        return ft.Row([*first, *(self.chip(n, chosen == n, lambda _, n=n: pick(n)) for n in core.presets())],
                      wrap=True, spacing=8, run_spacing=8)
