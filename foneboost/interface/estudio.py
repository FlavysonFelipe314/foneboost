"""Tela de voz: microfone, gravação e comparação."""

import flet as ft

from ..audio import voz
from .tema import signed


class Estudio:
    def voice(self):
        c, core, v = self.c, self.core, self.core.voice
        s, mic = v.settings, core.mic

        def pick_mic(e):
            core.set_mic(e.control.value)
            self.render()
        select = ft.Dropdown(
            value=mic["label"] if mic else None, on_select=pick_mic, expand=True, border_radius=14, dense=True,
            border_color=c["line"], bgcolor=c["surface"], text_size=14, focused_border_color=c["accent"],
            options=[ft.DropdownOption(key=m["label"], text=("Fone: " if m["bluetooth"] else "Microfone do PC: ") + m["name"]) for m in core.mics])
        warn = "Usar o microfone do fone reduz a qualidade do som que você ouve." if mic and mic["bluetooth"] else \
            "Cinza é o som captado. Laranja é a sua voz tratada."
        live = self.card(ft.Column([
            self.heading("Sua voz ao vivo", warn, self.button(
                "Desligar microfone" if v.running else "Ligar microfone",
                ft.Icons.MIC_OFF_OUTLINED if v.running else ft.Icons.MIC_NONE_ROUNDED,
                lambda _: core.voice_power(not v.running), primary=not v.running, disabled=not mic)),
            ft.Container(self.canvas("voz", 176), bgcolor=c["soft"], border_radius=18, padding=ft.Padding(14, 0, 14, 0)),
            ft.Row([select, self.text("Me ouvir no fone", 14), self.switch(core.monitor, core.set_monitor)],
                   spacing=12)], spacing=14))

        self.clean_label = self.text(f"{s['clean'] * 100:.0f}%", 14, weight=ft.FontWeight.W_600)
        self.vboost_label = self.text(f"{signed(s['boost'])} dB", 14, weight=ft.FontWeight.W_600)

        def clean(value):
            core.set_voice(clean=value)
            self.clean_label.value = f"{value * 100:.0f}%"

        def gain(value):
            core.set_voice(boost=value)
            self.vboost_label.value = f"{signed(value)} dB"

        def tone(name):
            core.set_voice(tone=name)
            self.render()

        def row(label, value):
            return ft.Row([self.text(label, 14, weight=ft.FontWeight.W_500), value],
                          alignment=ft.MainAxisAlignment.SPACE_BETWEEN)
        treat = self.card(ft.Column([
            self.heading("Tratamento"),
            row("Bloquear ruído", self.clean_label), self.slider(s["clean"], 0, 1, 0.05, clean),
            row("Volume da voz", self.vboost_label), self.slider(s["boost"], 0, 12, 0.5, gain),
            ft.Row([self.chip(n, s["tone"] == n, lambda _, n=n: tone(n)) for n in voz.TONES], spacing=8)],
            spacing=8), expand=1, height=268)

        has = bool(v.takes["raw"]) and not v.recording
        self.rec_label = self.text(self.rec_text(), 13, c["muted"])

        def record(_):
            if v.recording:
                v.recording = False
            else:
                v.record()
            self.render()

        def play(which):
            if v.playing == which:
                v.stop_playing()
                self.render()
            else:
                core.play_take(which)

        def save(_):
            path = v.save()
            self.toast(f"Salvo em Músicas › FoneBoost: {path.name}")

        def play_button(which, label):
            on = v.playing == which
            return self.button("Parar" if on else label, ft.Icons.STOP_ROUNDED if on else ft.Icons.PLAY_ARROW_ROUNDED,
                               lambda _: play(which), disabled=not has, expand=1)
        cable = core.virtual
        calls = ("Escolha “CABLE Output” como microfone no Discord, Zoom ou Meet." if cable else
                 "Para levar a voz tratada ao Discord, Zoom ou Meet, é preciso instalar um cabo de áudio virtual, como o VB-CABLE.")
        test = self.card(ft.Column([
            self.heading("Grave e compare"), self.rec_label,
            self.button("Parar gravação" if v.recording else "Gravar", ft.Icons.STOP_ROUNDED if v.recording
                        else ft.Icons.FIBER_MANUAL_RECORD_ROUNDED, record, primary=v.running, disabled=not v.running),
            ft.Row([play_button("raw", "Original"), play_button("clean", "Tratada"),
                    self.button("Salvar", ft.Icons.DOWNLOAD_ROUNDED, save, disabled=not has, expand=1)], spacing=8),
            ft.Container(ft.Row([ft.Icon(ft.Icons.CHECK_CIRCLE_ROUNDED if cable else ft.Icons.INFO_OUTLINE_ROUNDED,
                                         size=18, color=c["good"] if cable else c["muted"]),
                                 self.text(calls, 12, c["muted"], expand=True)], spacing=10),
                         padding=ft.Padding(0, 6, 0, 0))], spacing=10), expand=1, height=268)
        return ft.Column([live, ft.Row([treat, test], spacing=16)], spacing=16, scroll=ft.ScrollMode.AUTO)

    def rec_text(self):
        v = self.core.voice
        if v.recording:
            return f"Gravando: {v.seconds():.0f} s de {voz.MAX_SECONDS} s"
        if v.takes["raw"]:
            return f"{v.seconds():.0f} s gravados. Nada sai do seu PC."
        return "Ligue o microfone e fale um pouco." if not v.running else "Pronto para gravar."
