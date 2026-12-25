"""O YAMNet (Google, Apache 2.0) ouve o PC. Nenhum áudio é gravado nem enviado."""
import csv

import numpy as np

from ..caminhos import ASSETS

FOLDER = ASSETS / "ia"
RATE = 16000
WINDOW, STEP = 1.0, 0.5  # ouve o último segundo, duas vezes por segundo
FRAME, HOP, FFT, MELS, PATCH, PATCH_HOP = 400, 160, 512, 64, 96, 48
GROUPS = {
    "fala": ("Speech", "Conversation", "Narration, monologue", "Speech synthesizer"),
    "musica": ("Music", "Musical instrument", "Singing"),
    "plateia": ("Clapping", "Cheering", "Applause", "Crowd"),
}


def _mel_matrix():
    """64 faixas mel (HTK) de 125 a 7500 Hz, como no treino do YAMNet."""
    def mel(f):
        return 1127.0 * np.log1p(np.asarray(f) / 700.0)
    bins = mel(np.linspace(0, RATE / 2, FFT // 2 + 1))[:, None]
    edges = np.linspace(mel(125), mel(7500), MELS + 2)
    low, mid, high = edges[:-2], edges[1:-1], edges[2:]
    out = np.maximum(0, np.minimum((bins - low) / (mid - low), (high - bins) / (high - mid)))
    out[0] = 0
    return out.astype("f4")


_MEL = _mel_matrix()
_WINDOW = (0.5 - 0.5 * np.cos(2 * np.pi * np.arange(FRAME) / FRAME)).astype("f4")
_t = np.arange(-48, 49)
_LOWPASS = np.sinc(_t * 2 * 7600 / 48000) * np.hanning(99)[1:-1]
_LOWPASS = (_LOWPASS / _LOWPASS.sum()).astype("f4")


def to_16k(x):
    """48 kHz para 16 kHz, com filtro contra dobra de frequências."""
    return np.convolve(x, _LOWPASS, "same")[::3]


def patches(x):
    """Som mono em 16 kHz para os quadros [n, 96, 64] que a rede espera."""
    need = FRAME + HOP * (PATCH - 1)
    x = np.pad(x, (0, max(0, need - len(x))))
    frames = np.lib.stride_tricks.sliding_window_view(x, FRAME)[::HOP] * _WINDOW
    mel = np.log(np.abs(np.fft.rfft(frames, FFT)).astype("f4") @ _MEL + 0.001)
    return np.stack([mel[i:i + PATCH] for i in range(0, len(mel) - PATCH + 1, PATCH_HOP)]).astype("f4")


class Ear:
    """Recebe som e devolve a força de cada grupo, de 0 a 1."""

    def __init__(self):
        import onnxruntime as ort
        options = ort.SessionOptions()
        options.intra_op_num_threads = options.inter_op_num_threads = 1
        options.enable_cpu_mem_arena = False  # menos memória parada
        self.net = ort.InferenceSession(str(FOLDER / "yamnet.fp16.onnx"), options,
                                        providers=["CPUExecutionProvider"])
        with open(FOLDER / "yamnet_classes.csv", encoding="utf-8") as file:
            self.names = [row["display_name"] for row in csv.DictReader(file)]
        self.index = {g: [self.names.index(n) for n in names] for g, names in GROUPS.items()}

    def scores(self, x16):
        return self.net.run(None, {"patches": patches(x16)})[0].mean(axis=0)

    def groups(self, x16):
        # Player com volume baixo chega fraquinho aqui; a rede precisa de um nível normal.
        level = float(np.sqrt(np.mean(x16 * x16))) + 1e-9
        s = self.scores(x16 * min(60.0, max(1.0, 0.03 / level)))
        return {g: float(s[i].max()) for g, i in self.index.items()}
