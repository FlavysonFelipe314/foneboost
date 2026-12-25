"""Redução de ruído por rede neural (RNNoise), feita no próprio PC."""
import ctypes as C

import numpy as np

from ..caminhos import LIBS

FRAME = 480
_ptr = C.POINTER(C.c_float)
_lib = C.CDLL(str(LIBS / "rnnoise/rnnoise.dll"))
_lib.rnnoise_create.argtypes, _lib.rnnoise_create.restype = [C.c_void_p], C.c_void_p
_lib.rnnoise_destroy.argtypes, _lib.rnnoise_destroy.restype = [C.c_void_p], None
_lib.rnnoise_process_frame.argtypes = [C.c_void_p, _ptr, _ptr]
_lib.rnnoise_process_frame.restype = C.c_float
DELAY = 960  # atraso medido do filtro (20 ms), para somar original e limpo em fase


class Denoiser:
    """Um canal em 48 kHz, em blocos múltiplos de 480 amostras."""

    def __init__(self):
        self.state = _lib.rnnoise_create(None)
        self.dry = np.zeros(DELAY, "f4")
        self.voice = 0.0

    def __del__(self):
        if getattr(self, "state", None):
            _lib.rnnoise_destroy(self.state)
            self.state = None

    def process(self, x, amount=1.0):
        wet = np.ascontiguousarray(x, "f4") * 32768
        for i in range(0, len(wet), FRAME):
            p = wet[i:].ctypes.data_as(_ptr)
            self.voice = _lib.rnnoise_process_frame(self.state, p, p)
        wet /= 32768
        dry = np.concatenate([self.dry, x])
        self.dry = dry[len(x):].astype("f4")
        return wet * amount + dry[:len(x)] * (1 - amount)
