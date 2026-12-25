"""Desenho das ondas, da curva e do espectro."""
import math

import flet as ft
import flet.canvas as cv
import numpy as np

from ..audio import efeitos, equalizador
from .tema import FMAX, FMIN, GRAPH_DB, WINDOW


class Ondas:
    @staticmethod
    def stroke(color, width, gradient=None):
        return ft.Paint(color=color, stroke_width=width, stroke_cap=ft.StrokeCap.ROUND, gradient=gradient,
                        stroke_join=ft.StrokeJoin.ROUND, style=ft.PaintingStyle.STROKE)

    @staticmethod
    def mirrored(values, width, height, floor=1.5):
        """Barras espelhadas, como num gravador; a mais nova fica à direita."""
        gap, out = width / len(values), []
        for i, v in enumerate(values):
            x, h = (i + 0.5) * gap, max(floor, v * height * 0.46)
            out += [cv.Path.MoveTo(x, height / 2 - h), cv.Path.LineTo(x, height / 2 + h)]
        return out

    @staticmethod
    def loudness(samples):
        peak = float(np.abs(samples).max()) if len(samples) else 0.0
        return max(0.0, min(1.0, (20 * math.log10(peak + 1e-6) + 48) / 46))

    def draw_hero(self, size):
        w, h = size
        a = self.c["accent"]
        fade = ft.PaintLinearGradient((0, 0), (w, 0), ["#00" + a[1:], "#D0" + a[1:], "#38" + a[1:]], [0.0, 0.42, 1.0])
        return [cv.Path(self.mirrored(self.wave, w, h), self.stroke(a, max(2, w / 120 * 0.46), fade))]

    def draw_eq(self, size):
        c, (w, h) = self.c, size
        gains = self.core.sound["gains"]
        shapes = [cv.Line(0, self.gy(g, h), w, self.gy(g, h), self.stroke(c["line"], 1)) for g in (-12, -6, 0, 6, 12)]
        step = w / len(self.bars)
        path = []
        for i, v in enumerate(self.bars):
            if v > 0.01:
                x = (i + 0.5) * step
                path += [cv.Path.MoveTo(x, h - 3), cv.Path.LineTo(x, h - 3 - v * (h - 20))]
        if path:
            shapes.append(cv.Path(path, self.stroke("#2E" + c["accent"][1:], step * 0.62)))
        freqs = [FMIN * (FMAX / FMIN) ** (i / 90) for i in range(91)]
        key = tuple(gains)
        if getattr(self, "curve_key", None) != key:
            self.curve_key = key
            self.curve = [equalizador.response(gains, f) for f in freqs]
        pts = [(self.fx(f, w), self.gy(max(-GRAPH_DB, min(GRAPH_DB, g)), h)) for f, g in zip(freqs, self.curve)]
        line = [cv.Path.MoveTo(*pts[0]), *[cv.Path.LineTo(*p) for p in pts[1:]]]
        shapes.append(cv.Path(line, self.stroke(c["accent"], 3)))
        for i, (f, g) in enumerate(zip(equalizador.BANDS, gains)):
            x, y = self.fx(f, w), self.gy(g, h)
            shapes += [cv.Circle(x, y, 11 if i == self.grab else 8.5, ft.Paint(color=c["accent"])),
                       cv.Circle(x, y, 5.5 if i == self.grab else 4.5, ft.Paint(color="#FFFFFF"))]
        return shapes

    def draw_voice(self, size):
        c, (w, h) = self.c, size
        raw, clean = zip(*self.voice_wave)
        bar = w / len(raw) * 0.5
        grey = "#5D6573" if self.core.data["theme"] == "dark" else "#B4BBC8"
        shapes = [cv.Path(self.mirrored(raw, w, h), self.stroke(grey, bar))]
        if max(clean) > 0:
            shapes.append(cv.Path(self.mirrored(clean, w, h, 0.5), self.stroke(c["accent"], bar)))
        return shapes

    def spectrum(self, samples):
        mag = np.abs(np.fft.rfft(samples * WINDOW)) / 512
        edges = np.geomspace(FMIN, FMAX, len(self.bars) + 1) / efeitos.RATE * 2048
        top = np.array([mag[int(a):max(int(a) + 1, int(b))].max() for a, b in zip(edges, edges[1:])])
        tilt = np.linspace(-6, 10, len(top))
        goal = np.clip((20 * np.log10(top + 1e-6) + tilt + 66) / 66, 0, 1)
        self.bars = np.maximum(goal, self.bars * 0.82)
