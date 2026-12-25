"""Parte sem interface: cálculo do som, registro do Windows e perfis prontos."""
import cmath
import math
import winreg

BANDS = [31, 62, 125, 250, 500, 1000, 2000, 4000, 8000, 16000]
Q = 1.41
SAMPLE_RATE = 48000
MAX_GAIN = 12.0
NAME_KEY = "{b3f8fa53-0004-438e-9003-51a46e139bfc},6"
CONNECTION_KEY = "{a45c254e-df1c-4efd-8020-67d146a850e0},2"

PRESETS = {
    "Neutro": [0] * 10,
    "Mais presença": [0, 0, 0, 0, 1, 2.5, 4, 3, 1, 0],
    "Música": [3, 2.5, 1.5, 0, -1, 0, 1, 2, 2.5, 2],
    "Graves fortes": [6, 5, 3.5, 1.5, 0, 0, 0, 0, 0.5, 0.5],
    "Voz": [-4, -3, -1, 0, 2, 3.5, 4, 2.5, 0, -1],
    "Filmes": [3, 3, 1.5, 0, 1, 2, 2.5, 2, 1, 1],
    "Jogos": [-1, 0, 0, -1, 0, 1.5, 3.5, 4, 2.5, 1],
}


def sections(gains, rate):
    """Um filtro (b0, b1, b2, 1, a1, a2) por banda."""
    out = []
    for fc, gain in zip(BANDS, gains):
        a = 10 ** (gain / 40)
        w = 2 * math.pi * min(fc, rate * 0.45) / rate
        alpha, c = math.sin(w) / (2 * Q), math.cos(w)
        a0 = 1 + alpha / a
        out.append([(1 + alpha * a) / a0, -2 * c / a0, (1 - alpha * a) / a0,
                    1.0, -2 * c / a0, (1 - alpha / a) / a0])
    return out


def response(gains, freq):
    """Ganho total do equalizador, em dB, na frequência dada."""
    z = cmath.exp(-2j * math.pi * freq / SAMPLE_RATE)
    return sum(20 * math.log10(abs((b0 + b1 * z + b2 * z * z) / (1 + a1 * z + a2 * z * z)))
               for b0, b1, b2, _, a1, a2 in sections(gains, SAMPLE_RATE))


CURVE_FREQS = [20 * 1000 ** (i / 160) for i in range(161)]


def curve(gains):
    return [response(gains, f) for f in CURVE_FREQS]


def _open(path):
    return winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path, 0,
                          winreg.KEY_READ | winreg.KEY_WOW64_64KEY)


def _value(key, name, default=None):
    try:
        return winreg.QueryValueEx(key, name)[0]
    except OSError:
        return default
