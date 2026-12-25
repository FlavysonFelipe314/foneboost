"""Fila entre a captura e o fone, com conversão de taxa e correção de relógio."""
import threading

import numpy as np

from .efeitos import RATE

TARGET_MS = 50      # reserva de som contra engasgos; cresce sozinha se faltar
MAX_TARGET_MS = 150
TAPS, PHASES = 24, 512


def _sinc_table(cutoff):
    t = np.arange(TAPS) - (TAPS // 2 - 1)
    d = t[None, :] - np.arange(PHASES + 1)[:, None] / PHASES
    h = np.sinc(d * cutoff) * np.cos(np.pi * d / (TAPS + 1)) ** 2
    return (h / h.sum(axis=1, keepdims=True)).astype("f4")


class Resampler:
    """Converte a taxa de um fluxo contínuo, com posição fracionária."""

    def __init__(self, source, dest, channels):
        self.step = source / dest
        self.table = _sinc_table(min(1.0, dest / source) * (0.96 if dest < source else 1))
        self.buf, self.pos = np.zeros((0, channels), "f4"), 0.0

    def push(self, block):
        self.buf = np.concatenate([self.buf, block])

    def take(self, n, ratio):
        where = self.pos + np.arange(n) * ratio
        base = where.astype(int)
        phase = ((where - base) * PHASES + 0.5).astype(int)
        out = np.einsum("nt,ntc->nc", self.table[phase], self.buf[base[:, None] + np.arange(TAPS)])
        end = self.pos + n * ratio
        self.buf, self.pos = self.buf[int(end):], end - int(end)
        return out.astype("f4")

    def convert(self, block):
        """Devolve tudo o que já dá para converter."""
        self.push(block)
        n = int((len(self.buf) - self.pos - TAPS) / self.step)
        return self.take(n, self.step) if n > 0 else self.buf[:0]


class Fifo:
    """Fila que converte a taxa e corrige a diferença de relógio até o aparelho."""

    def __init__(self, dest, channels=2):
        self.channels, self.target = channels, int(RATE * TARGET_MS / 1000)
        self.r, self.lock = Resampler(RATE, dest, channels), threading.Lock()
        self.reset()

    def reset(self):
        with self.lock:
            self.r.buf, self.r.pos, self.primed = self.r.buf[:0], 0.0, False
            self.fill = self.goal = float(self.target)
            self.underruns = self.skips = 0

    def push(self, block):
        with self.lock:
            self.r.push(block)
            if len(self.r.buf) > self.target * 5:
                self.r.buf, self.r.pos = self.r.buf[-self.target - TAPS:], 0.0
                self.skips += 1

    def pull(self, n):
        out = np.zeros((n, self.channels), "f4")
        r, need = self.r, n * self.r.step
        with self.lock:
            have = len(r.buf) - r.pos
            fresh = not self.primed
            if fresh:
                if have < self.target + need:
                    return out
                self.primed, self.fill, self.goal = True, have, have
            self.fill += (have - self.fill) * 0.02
            drift = max(-0.002, min(0.002, (self.fill - self.goal) / RATE * 0.05))
            if have < need * (1 + drift) + TAPS + 1:
                self.primed = False
                self.underruns += 1
                # Só vale aumentar a reserva se havia música quando faltou som.
                if len(r.buf) and np.abs(r.buf[-480:]).max() > 1e-4:
                    self.target = min(int(self.target * 1.4), int(RATE * MAX_TARGET_MS / 1000))
                tail = r.buf[int(r.pos):][:n]
                out[:len(tail)] = tail * np.linspace(1, 0, len(tail))[:, None]
                r.buf, r.pos = r.buf[:0], 0.0
                return out
            out = r.take(n, r.step * (1 + drift))
        if fresh:
            out *= np.linspace(0, 1, n)[:, None]
        return out
