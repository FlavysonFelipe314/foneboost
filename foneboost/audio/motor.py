"""Motor de som: captura os programas, trata o áudio e envia ao fone."""
import json
import os
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path

from ..caminhos import FROZEN, HERE

import comtypes
import pyaudiowpatch as pa

from . import captura
from .efeitos import RATE, Processor
from .fila import Fifo
from .saida import RESTORE, default_guid, endpoint, find_output, open_stream, restore, set_default


class Engine:
    def __init__(self, owner=None):
        self.owner = owner  # processo cuja árvore fica fora da captura
        self.running, self.error = False, None
        self.volume, self.muted = 0.0, False
        self.orders = queue.Queue()
        self.pa = self.stream = self.capture = self.proc = self.fifo = None
        self.busy = 0.0
        self.tap = None  # quem quer ouvir o som antes dos efeitos

    def start(self, target, silent, settings):
        self.stop()
        self.error = None
        try:
            self._start(target, silent, settings)
        except Exception:
            self.stop()
            raise

    def _start(self, target, silent, settings):
        self.target, self.silent = target["guid"], silent["guid"]
        self.pa = pa.PyAudio()
        info = find_output(self.pa, target["system_name"])
        self.proc = Processor(settings)
        self.proc.tap = self.tap
        self.fifo = Fifo(int(info["defaultSampleRate"]))
        self.capture = captura.Capture(RATE, self._on_audio, pid=self.owner)
        self.capture.start()
        self.stream = open_stream(self.pa, info, self._on_output)
        self.fifo.reset()  # descarta o que acumulou enquanto o fone abria
        # Só mexe no Windows depois que captura e saída já funcionam.
        speaker, buds = endpoint(self.silent), endpoint(self.target)
        RESTORE.write_text(json.dumps({
            "default": default_guid(), "silent": self.silent, "mute": speaker.GetMute(),
            "volume": speaker.GetMasterVolumeLevelScalar()}), encoding="utf-8")
        self._guard()
        speaker.SetMute(1, None)
        speaker.SetMasterVolumeLevelScalar(buds.GetMasterVolumeLevelScalar(), None)
        set_default(self.silent)
        self.running = True
        threading.Thread(target=self._mirror_volume, daemon=True).start()

    def _guard(self):
        """Processo à parte que desfaz as mudanças se o app fechar de repente."""
        command = [sys.executable] if FROZEN else [
            str(Path(sys.executable).with_name("pythonw.exe")), "-B", str(HERE / "FoneBoost.pyw")]
        subprocess.Popen([*command, "--guarda", str(os.getpid())],
                         creationflags=subprocess.CREATE_NO_WINDOW, cwd=HERE)

    def _on_audio(self, block):
        began = time.perf_counter()
        out = self.proc.process(block)
        if len(out):
            self.fifo.push(out)
        self.busy = max(self.busy, time.perf_counter() - began)

    def _on_output(self, _, n, __, ___):
        return self.fifo.pull(n).tobytes(), pa.paContinue

    def _mirror_volume(self):
        """As teclas de volume mexem no notebook mudo; repassa ao fone."""
        comtypes.CoInitializeEx(0)
        try:
            speaker, buds = endpoint(self.silent), endpoint(self.target)
            level = speaker.GetMasterVolumeLevelScalar()
            self.volume, self.muted = level, bool(buds.GetMute())
            while self.running:
                while not self.orders.empty():
                    kind, value = self.orders.get()
                    if kind == "volume":
                        speaker.SetMasterVolumeLevelScalar(value, None)
                    else:
                        buds.SetMute(value, None)
                now = speaker.GetMasterVolumeLevelScalar()
                if not speaker.GetMute():
                    speaker.SetMute(1, None)
                    if abs(now - level) < 0.001:    # tecla de mudo
                        buds.SetMute(not buds.GetMute(), None)
                if abs(now - level) >= 0.001:
                    level = now
                    buds.SetMasterVolumeLevelScalar(now, None)
                    buds.SetMute(0, None)
                self.volume, self.muted = level, bool(buds.GetMute())
                time.sleep(0.04)
        except Exception as error:
            if self.running:
                self.error = str(error)

    def set_volume(self, value):
        self.orders.put(("volume", value))

    def set_mute(self, value):
        self.orders.put(("mute", value))

    def configure(self, settings):
        if self.running:
            self.proc.configure(settings)

    def problem(self):
        if not self.running:
            return None
        if self.error or self.capture.error or not self.stream.is_active():
            return "o som foi interrompido"
        if default_guid() != self.silent.lower():
            return "a saída de som do Windows foi trocada"
        return None

    def stop(self):
        self.running = False
        time.sleep(0.05)
        restore()
        for close in (lambda: self.capture and self.capture.stop(),
                      lambda: self.stream and self.stream.close(),
                      lambda: self.pa and self.pa.terminate()):
            try:
                close()
            except Exception:
                pass
        self.capture = self.stream = self.pa = None
