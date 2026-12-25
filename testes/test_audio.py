"""Efeitos e fila de som, com sinais gerados."""
import unittest

import numpy as np

from foneboost.audio import equalizador
from foneboost.audio.efeitos import CEILING, RATE, Processor
from foneboost.audio.fila import Fifo


def tone(freq, seconds=1.0, level=0.2):
    wave = level * np.sin(2 * np.pi * freq * np.arange(int(RATE * seconds)) / RATE)
    return np.stack([wave, wave], axis=1).astype("f4")


def run(processor, x, block=480):
    return np.concatenate([processor.process(x[i:i + block]) for i in range(0, len(x), block)])


class Audio(unittest.TestCase):
    def test_reforco_maximo_nao_passa_do_teto(self):
        out = run(Processor({"boost": equalizador.MAX_GAIN}), tone(220, level=0.9))
        self.assertLessEqual(np.abs(out).max(), CEILING + 1e-3)

    def test_reforco_aumenta_o_volume(self):
        x = tone(440, level=0.05)
        gain = np.std(run(Processor({"boost": 6.0}), x)[RATE // 2:]) / np.std(x)
        self.assertAlmostEqual(20 * np.log10(gain), 6, delta=0.6)

    def test_trocar_de_perfil_nao_da_estalo(self):
        processor, x, out = Processor({}), tone(300, 2), []
        for i in range(0, len(x), 480):
            if i == RATE:
                processor.configure({"gains": equalizador.PRESETS["Voz"]})
            out.append(processor.process(x[i:i + 480]))
        self.assertLess(np.abs(np.diff(np.concatenate(out)[RATE // 2:, 0], 3)).max(), 2e-3)

    def test_limpar_vozes_reduz_chiado(self):
        noise = np.random.default_rng(0).normal(0, 0.02, (RATE * 2, 2)).astype("f4")
        out = run(Processor({"clean": 0.9}), noise)
        self.assertLess(np.std(out[RATE:]), 0.5 * np.std(noise))

    def test_silencio_longo_nao_estala_na_volta(self):
        processor, x = Processor({"gains": equalizador.PRESETS["Música"], "boost": 6.0}), tone(300, 1)
        fade = np.linspace(0, 1, RATE)[:, None]
        out = run(processor, np.concatenate([x * fade[::-1], np.zeros((RATE * 2, 2), "f4"), x * fade]).astype("f4"))
        self.assertLess(np.abs(np.diff(out[2000:, 0], 3)).max(), 2e-3)
        self.assertGreater(np.abs(out[-RATE // 4:]).max(), 0.1)

    def test_limpeza_passa_de_mono_para_estereo_sem_corte(self):
        rng, voice = np.random.default_rng(1), tone(200, 2, 0.1)
        wide = voice + rng.normal(0, 0.004, voice.shape).astype("f4")
        out = run(Processor({"clean": 0.9}), np.concatenate([voice, wide]))
        self.assertGreater(np.abs(out[len(voice):len(voice) + 4800]).max(), 0.03)

    def test_fila_entrega_sem_faltas(self):
        fifo, x = Fifo(44100), tone(440, 3)
        for i in range(0, len(x) - 480, 480):
            fifo.push(x[i:i + 480])
            fifo.pull(441)
        self.assertEqual((fifo.underruns, fifo.skips), (0, 0))


if __name__ == "__main__":
    unittest.main()
