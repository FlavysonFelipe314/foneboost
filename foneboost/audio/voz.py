"""Estúdio de voz: microfone com redução de ruído, tom, volume nivelado e gravação."""
import threading
import time
import wave
from pathlib import Path

import numpy as np
import pyaudiowpatch as pa

from .efeitos import RATE, Processor, Scope
from .fila import Fifo, Resampler
from .saida import find_output, open_stream

TONES = {  # 31 62 125 250 500 1k 2k 4k 8k 16k
    "Natural": [-12, -8, -2, 0, 0, 0, 0, 0, 0, 0],
    "Clara": [-12, -12, -5, -3, -1, 1, 3, 4, 2, 1],
    "Podcast": [-12, -6, 3, 2, -2, -1, 1.5, 3, 2, 0],
    "Encorpada": [-12, 0, 5, 3, 0, -1, 0, 1, 0, 0],
}
MAX_SECONDS = 60
FOLDER = Path.home() / "Music" / "FoneBoost"


class Voice:
    def __init__(self):
        self.running = self.recording = False
        self.settings = {"clean": 0.9, "tone": "Natural", "level": 0.6, "boost": 0.0}
        self.audio = self.player = None
        self.streams, self.fifos = [], {}
        self.raw_scope, self.proc = Scope(), None
        self.takes = {"raw": [], "clean": []}
        self.playing = None

    def _processor_settings(self):
        s = self.settings
        return {"gains": TONES[s["tone"]], "clean": s["clean"], "level": s["level"], "boost": s["boost"]}

    def configure(self, **changes):
        self.settings.update(changes)
        if self.proc:
            self.proc.configure(self._processor_settings())

    def start(self, mic, monitor=None, virtual=None):
        """Liga o microfone; `monitor` e `virtual` são saídas opcionais."""
        self.stop()
        try:
            self.audio = pa.PyAudio()
            api = self.audio.get_host_api_info_by_type(pa.paWASAPI)["index"]
            info = next((d for d in self.audio.get_device_info_generator()
                         if d["hostApi"] == api and d["maxInputChannels"] and
                         not d.get("isLoopbackDevice") and d["name"] == mic["system_name"]), None)
            if not info:
                raise OSError("este microfone não está disponível")
            self.proc = Processor(self._processor_settings(), channels=1)
            self.channels = min(2, int(info["maxInputChannels"]))
            self.resampler = Resampler(int(info["defaultSampleRate"]), RATE, 1)
            for name, device in (("monitor", monitor), ("virtual", virtual)):
                if device:
                    self._open_output(name, device)
            self.running = True
            self.streams.append(open_stream(self.audio, info, self._on_mic, output=False))
        except Exception:
            self.stop()
            raise

    def _open_output(self, name, device):
        info = find_output(self.audio, device["system_name"])
        fifo = self.fifos[name] = Fifo(int(info["defaultSampleRate"]), 1)
        self.streams.append(open_stream(
            self.audio, info,
            lambda _, n, __, ___: (np.repeat(fifo.pull(n), 2, 1).tobytes(), pa.paContinue)))

    def _on_mic(self, data, *_):
        x = np.frombuffer(data, "f4").reshape(-1, self.channels).mean(axis=1, keepdims=True)
        x = self.resampler.convert(x)
        if len(x):
            self.raw_scope.push(x[:, 0])
            y = self.proc.process(x)
            for fifo in self.fifos.values():
                fifo.push(y)
            if self.recording:
                self.takes["raw"].append(x[:, 0].copy())
                self.takes["clean"].append(y[:, 0].copy())
                if self.seconds() >= MAX_SECONDS:
                    self.recording = False
        return None, pa.paContinue if self.running else pa.paComplete

    def seconds(self):
        return sum(map(len, self.takes["raw"])) / RATE

    def record(self):
        self.stop_playing()
        self.takes = {"raw": [], "clean": []}
        self.recording = True

    def play(self, which, device):
        """Toca a gravação original ou a tratada na saída escolhida."""
        self.stop_playing()
        blocks = list(self.takes[which])
        if not blocks:
            return
        sound, audio = np.concatenate(blocks)[:, None], pa.PyAudio()
        try:
            info = find_output(audio, device["system_name"])
            resampler = Resampler(RATE, int(info["defaultSampleRate"]), 1)
            ready = resampler.convert(np.concatenate([sound, np.zeros((RATE // 5, 1), "f4")]))
            data = np.repeat(ready, 2, 1)
            at = [0]

            def callback(_, n, __, ___):
                part = data[at[0]:at[0] + n]
                at[0] += n
                if len(part) < n:
                    part = np.concatenate([part, np.zeros((n - len(part), 2), "f4")])
                return part.tobytes(), pa.paContinue if at[0] < len(data) else pa.paComplete

            stream = open_stream(audio, info, callback)
        except Exception:
            audio.terminate()
            raise
        self.playing, self.player = which, (audio, stream)
        threading.Thread(target=self._watch, args=(audio, stream), daemon=True).start()

    def _watch(self, audio, stream):
        while self.player and self.player[1] is stream and stream.is_active():
            time.sleep(0.1)
        stream.close()
        audio.terminate()
        if self.player and self.player[1] is stream:
            self.player = self.playing = None

    def stop_playing(self):
        self.player = self.playing = None

    def save(self, which="clean"):
        FOLDER.mkdir(parents=True, exist_ok=True)
        path = FOLDER / time.strftime("voz-%Y-%m-%d-%Hh%Mm%S.wav")
        sound = np.clip(np.concatenate(self.takes[which]), -1, 1)
        with wave.open(str(path), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(RATE)
            w.writeframes((sound * 32767).astype("<i2").tobytes())
        return path

    def stop(self):
        self.running = self.recording = False
        for stream in self.streams:
            try:
                stream.close()
            except Exception:
                pass
        if self.audio:
            self.audio.terminate()
        self.streams, self.fifos, self.audio = [], {}, None
