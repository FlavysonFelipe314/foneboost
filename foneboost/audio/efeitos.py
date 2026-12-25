"""Efeitos aplicados ao som: equalizador, limpeza, palco, nivelador e limitador."""
import importlib.util
import sys
import threading
import types

import numpy as np

from ..caminhos import LIBS
from . import equalizador
from .ruido import Denoiser

RATE = 48000
CEILING = 10 ** (-0.5 / 20)
STEP = 120          # o limitador trabalha em passos de 2,5 ms


def _load_filter():
    """Carrega só o filtro compilado; a scipy.signal inteira demora a abrir."""
    package = types.ModuleType("scipy")  # evita carregar o resto da biblioteca
    package.__path__ = [str(LIBS / "scipy")]
    sys.modules.setdefault("scipy", package)
    path = next((LIBS / "scipy/signal").glob("_sosfilt.cp313-*.pyd"))
    spec = importlib.util.spec_from_file_location("_sosfilt", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module._sosfilt


_sosfilt = _load_filter()


def sosfilt(sos, x, state):
    """Filtra (n, canais); `state` é (canais, bandas, 2) e é atualizado no lugar."""
    y = np.array(x.T, dtype="f8", order="C")
    _sosfilt(sos, y, state)
    return y.T.copy()


class Leveler:
    """Aproxima trechos baixos e altos, sem levantar o silêncio."""
    TARGET, FLOOR = -20.0, -52.0

    def __init__(self, rate=RATE):
        self.level, self.gain = -60.0, 0.0
        self.fast, self.slow = (1 - np.exp(-STEP / rate / s) for s in (0.02, 0.6))

    def process(self, x, amount):
        """`x` tem um múltiplo de STEP amostras."""
        power = (x.reshape(-1, STEP * x.shape[1]) ** 2).mean(axis=1)
        knots = [self.gain]
        for db in 10 * np.log10(power + 1e-12):
            self.level += (db - self.level) * (self.fast if db > self.level else self.slow)
            goal = 0.0
            if amount and self.level > self.FLOOR:
                goal = max(-9.0, min(12.0, (self.TARGET - self.level) * 0.7)) * amount
            self.gain += (goal - self.gain) * (self.fast if goal < self.gain else self.slow)
            knots.append(self.gain)
        if max(map(abs, knots)) < 0.01:
            return x
        curve = np.interp(np.arange(1, len(x) + 1) / STEP, np.arange(len(knots)), knots)
        return x * (10 ** (curve / 20))[:, None]


class Limiter:
    """Segura os picos olhando um passo à frente, em vez de cortar a onda."""

    def __init__(self, channels, rate=RATE):
        self.held = np.zeros((STEP, channels))
        self.env = self.held_env = self.last = 1.0
        self.reduction = 0.0
        self.release = 1 - np.exp(-STEP / rate / 0.15)

    def process(self, y):
        n = len(y)
        knots = [self.last]
        for peak in np.abs(y).reshape(-1, STEP * y.shape[1]).max(axis=1):
            need = min(1.0, CEILING / peak) if peak > 0 else 1.0
            self.env = min(need, self.env + (1 - self.env) * self.release)
            knots.append(min(self.held_env, self.env))
            self.held_env = self.env
        self.last = knots[-1]
        self.reduction = -20 * np.log10(min(knots))
        delayed = np.concatenate([self.held, y])
        self.held = delayed[n:]
        curve = np.interp(np.arange(1, n + 1) / STEP, np.arange(len(knots)), knots)
        return delayed[:n] * curve[:, None]


def _crossover(freq, high):
    """Linkwitz-Riley de 4ª ordem: os dois lados somados devolvem o som original."""
    w = 2 * np.pi * freq / RATE
    c, alpha = np.cos(w), np.sin(w) / np.sqrt(2)
    b = [(1 + c) / 2, -(1 + c), (1 + c) / 2] if high else [(1 - c) / 2, 1 - c, (1 - c) / 2]
    row = np.array([*b, 1 + alpha, -2 * c, 1 - alpha]) / (1 + alpha)
    return np.array([row, row])


class Glue:
    """Reduz cada faixa devagar, para a batida do grave não abaixar a música toda."""
    SPLIT, ROOM = 170, (0.60, 0.90)

    def __init__(self, channels, rate=RATE):
        self.filters = [_crossover(self.SPLIT, high) for high in (False, True)]
        self.states = [np.zeros((channels, 2, 2)) for _ in range(2)]
        self.gain, self.hold, self.reduction = [1.0, 1.0], [0, 0], 0.0
        self.attack = 1 - np.exp(-STEP / rate / 0.012)
        self.release = 1 - np.exp(-STEP / rate / 1.6)
        self.wait = int(0.6 * rate / STEP)

    def process(self, y):
        n, out, lowest = len(y), 0, 1.0
        for i, room in enumerate(self.ROOM):
            band = sosfilt(self.filters[i], y, self.states[i])
            knots = [self.gain[i]]
            for peak in np.abs(band).reshape(-1, STEP * y.shape[1]).max(axis=1):
                need = min(1.0, room / peak) if peak > 0 else 1.0
                if need < self.gain[i]:
                    self.gain[i] += (need - self.gain[i]) * self.attack
                    self.hold[i] = self.wait
                elif self.hold[i]:
                    self.hold[i] -= 1
                else:
                    self.gain[i] += (need - self.gain[i]) * self.release
                knots.append(self.gain[i])
            lowest = min(lowest, *knots)
            curve = np.interp(np.arange(1, n + 1) / STEP, np.arange(len(knots)), knots)
            out = out + band * curve[:, None]
        self.reduction = -20 * np.log10(lowest)
        return out


class Scope:
    """Guarda os últimos instantes de som para desenhar as ondas."""

    def __init__(self, size=4096):
        self.data = np.zeros(size, "f4")

    def push(self, mono):
        self.data = np.concatenate([self.data[len(mono):], mono[-len(self.data):]])


DEFAULTS = {"gains": [0.0] * 10, "boost": 0.0, "level": 0.0, "clean": 0.0,
            "width": 1.0, "balance": 0.0}


class Processor:
    def __init__(self, settings, channels=2):
        self.channels, self.lock = channels, threading.Lock()
        self.state = np.zeros((channels, len(equalizador.BANDS), 2))
        self.leveler, self.glue, self.limiter = Leveler(), Glue(channels), Limiter(channels)
        self.cleaners, self.mix, self.heard, self.amount = None, 0.0, 0, 0.0
        self.last_sos, self.tap, self.ready = None, None, None
        self.rest, self.quiet, self.twin = np.zeros((0, channels), "f4"), 0, False
        self.scope = Scope()
        self.configure(settings)
        self.now = self.goal

    def configure(self, settings):
        s = {**DEFAULTS, **settings}
        sos = np.array(equalizador.sections(s["gains"], RATE))
        gain = 10 ** (s["boost"] / 20)
        side = (gain * min(1, 1 - s["balance"]), gain * min(1, 1 + s["balance"]))
        # A rede aquece aqui, fora do caminho do som: o primeiro uso lê o modelo do disco.
        ready = None
        if s["clean"] > 0 and self.cleaners is None:
            ready = [Denoiser() for _ in range(self.channels)]
            for cleaner in ready:
                cleaner.process(np.random.default_rng(0).normal(0, 0.001, 4800).astype("f4"))
        with self.lock:
            self.ready = ready or self.ready
            self.s, self.sos = s, sos
            self.goal = np.array(side if self.channels == 2 else [gain])

    @property
    def reduction(self):
        return self.glue.reduction + self.limiter.reduction

    def process(self, block):
        """Aceita qualquer tamanho e devolve múltiplos de 10 ms."""
        x = np.concatenate([self.rest, block])
        n = len(x) // 480 * 480
        self.rest = x[n:]
        if not n:
            return x[:0]
        x = x[:n]
        with self.lock:
            s, sos, goal = self.s, self.sos, self.goal
        if self.tap:
            self.tap(x)
        # Nada tocando há um segundo: os filtros já se esvaziaram, então não há o que calcular.
        self.quiet = self.quiet + n if not x.any() else 0
        if self.quiet > RATE:
            self.now, self.last_sos = goal, sos
            self.scope.push(x.mean(axis=1))
            return np.zeros_like(x)
        fade = (np.arange(1, n + 1) / n)[:, None]
        # O redutor só roda quando pedido: aquece por 0,1 s e entra (e sai) sem estalo.
        if s["clean"] > 0 or self.mix > 0:
            if self.cleaners is None:
                self.cleaners, self.ready = self.ready or [Denoiser() for _ in range(self.channels)], None
                self.heard = 0
            self.amount = s["clean"] or self.amount
            # Gravação mono (quase toda aula ou chamada): uma rede serve aos dois lados.
            twin = self.channels == 2 and np.abs(x[:, 0] - x[:, 1]).max() < 1e-4
            if self.twin and not twin:
                self.heard = 0          # a segunda rede ficou para trás; aquece antes de entrar
            self.twin = twin
            if twin:
                wet = np.repeat(self.cleaners[0].process(x[:, 0], self.amount)[:, None], 2, axis=1)
            else:
                wet = np.stack([c.process(x[:, i], self.amount) for i, c in enumerate(self.cleaners)], axis=1)
            goal_mix = 1.0 if s["clean"] > 0 and self.heard >= 4800 else 0.0
            mix = self.mix + (goal_mix - self.mix) * fade
            x, self.mix, self.heard = x * (1 - mix) + wet * mix, goal_mix, self.heard + n
        else:
            self.cleaners = None
        # Equalizador novo entra aos poucos, saindo do mesmo ponto do antigo.
        old = self.last_sos
        old_state = self.state.copy() if old is not None and old is not sos else None
        y = sosfilt(sos, x, self.state)
        if old_state is not None:
            y = sosfilt(old, x, old_state) * (1 - fade) + y * fade
        self.last_sos = sos
        if self.channels == 2 and s["width"] != 1:
            mid, side = (y[:, 0] + y[:, 1]) / 2, (y[:, 0] - y[:, 1]) / 2 * s["width"]
            y = np.stack([mid + side, mid - side], axis=1)
        y = self.leveler.process(y, s["level"])
        y = y * (self.now + (goal - self.now) * fade)
        self.now = goal
        out = self.limiter.process(self.glue.process(y)).astype("f4")
        self.scope.push(out.mean(axis=1))
        return out
