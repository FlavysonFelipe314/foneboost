"""Roda o motor de som em um processo só dele, para a interface nunca causar cortes."""
import ctypes as C
import gc
import multiprocessing as mp
import os
import sys
import threading
import time
from types import SimpleNamespace

import numpy as np

SCOPE = 4096
HEARD = 96000  # 2 s de som original, para o modo Automático
FIELDS = ("reduction", "running", "volume", "muted", "underruns", "skips", "latency", "beat", "position", "side", "watched")


def boost_process():
    """Pede ao Windows para não economizar energia à custa do som."""
    kernel = C.WinDLL("kernel32")
    kernel.GetCurrentProcess.restype = C.c_void_p
    kernel.SetPriorityClass.argtypes = [C.c_void_p, C.c_ulong]
    kernel.SetProcessInformation.argtypes = [C.c_void_p, C.c_int, C.c_void_p, C.c_ulong]
    me = kernel.GetCurrentProcess()
    kernel.SetPriorityClass(me, 0x80)                    # prioridade alta
    state = (C.c_ulong * 3)(1, 0x1 | 0x4, 0)             # sem economia nem relógio impreciso
    kernel.SetProcessInformation(me, 4, state, C.sizeof(state))
    C.WinDLL("winmm").timeBeginPeriod(1)


def serve(pipe, wave, numbers, ring, owner):
    """Corpo do processo de som."""
    sys.coinit_flags = 0  # COM livre entre threads; precisa vir antes do comtypes
    from .motor import Engine
    from .efeitos import RATE
    boost_process()
    gc.collect()
    gc.freeze()
    engine, view = Engine(owner), np.frombuffer(wave, "f4")
    num = dict(zip(FIELDS, range(len(FIELDS))))

    heard = np.frombuffer(ring, "f4")

    def tap(x):
        """Anel com o som original; custa só uma cópia."""
        mono, at = x.mean(axis=1), int(numbers[num["position"]])
        # Diferença entre os lados, em relação ao meio: 0 em gravação mono.
        both, apart = float(np.mean(mono * mono)), float(np.mean((x[:, 0] - x[:, 1]) ** 2)) / 4
        if both > 1e-9:
            numbers[num["side"]] += ((apart / both) ** 0.5 - numbers[num["side"]]) * 0.02
        heard[(at + np.arange(len(mono))) % HEARD] = mono
        numbers[num["position"]] = at + len(mono)
    engine.tap = tap

    def publish():
        numbers[num["running"]] = engine.running
        if engine.running:
            numbers[num["reduction"]] = engine.proc.reduction
            numbers[num["underruns"]], numbers[num["skips"]] = engine.fifo.underruns, engine.fifo.skips
            numbers[num["latency"]] = engine.fifo.target / RATE * 1000
            numbers[num["volume"]], numbers[num["muted"]] = engine.volume, engine.muted
            if numbers[num["watched"]]:
                view[:] = engine.proc.scope.data
        numbers[num["beat"]] = time.time()

    try:
        while True:
            if pipe.poll(0.03 if numbers[num["watched"]] else 0.1):
                name, args, reply = pipe.recv()
                try:
                    if name == "quit":
                        break
                    result = getattr(engine, name)(*args)
                    answer = (True, result)
                except Exception as error:
                    answer = (False, str(error))
                publish()
                if reply:
                    pipe.send(answer)
            publish()
    except (EOFError, OSError):
        pass  # a interface caiu
    finally:
        engine.stop()


class RemoteEngine:
    """Mesma forma do motor local, mas cada pedido vai para o outro processo."""

    def __init__(self):
        self.process = self.pipe = None
        self.send_lock, self.ask_lock = threading.Lock(), threading.Lock()
        self.wave, self.numbers = mp.RawArray("f", SCOPE), mp.RawArray("d", len(FIELDS))
        self.ring, self.last_position = mp.RawArray("f", HEARD), 0
        self.scope = np.frombuffer(self.wave, "f4")
        self.target, self.wanted = None, False
        self.proc = SimpleNamespace(reduction=0.0, scope=SimpleNamespace(data=self.scope))

    def _number(self, name):
        return self.numbers[FIELDS.index(name)]

    @property
    def alive(self):
        return bool(self.process and self.process.is_alive())

    @property
    def running(self):
        self.proc.reduction = self._number("reduction")
        return self.wanted and self.alive

    def watch(self, on):
        """A onda só é copiada enquanto há janela para desenhá-la."""
        self.numbers[FIELDS.index("watched")] = on

    volume = property(lambda self: self._number("volume"))
    muted = property(lambda self: bool(self._number("muted")))
    underruns = property(lambda self: int(self._number("underruns")))
    skips = property(lambda self: int(self._number("skips")))
    latency = property(lambda self: self._number("latency"))

    def _ensure(self):
        if self.alive:
            return
        ctx = mp.get_context("spawn")
        self.pipe, other = ctx.Pipe()
        self.process = ctx.Process(target=serve, args=(other, self.wave, self.numbers, self.ring, os.getpid()), daemon=True)
        self.process.start()
        other.close()

    def _ask(self, name, *args, timeout=15):
        with self.ask_lock:
            try:
                with self.send_lock:
                    self.pipe.send((name, args, True))
                if not self.pipe.poll(timeout):
                    self.process.kill()  # o vigia devolve o som; o próximo pedido abre outro
                    raise TimeoutError
                good, result = self.pipe.recv()
            except (EOFError, OSError):
                raise OSError("o motor de som parou de responder") from None
        if not good:
            raise OSError(result)
        return result

    def _tell(self, name, *args):
        if self.running:
            try:
                with self.send_lock:
                    self.pipe.send((name, args, False))
            except OSError:
                pass  # a próxima verificação avisa que o motor caiu

    def warm(self):
        """Deixa o processo pronto, para o efeito ligar mais rápido."""
        self._ensure()

    def start(self, target, silent, settings):
        self._ensure()
        self._ask("start", target, silent, settings)
        self.target, self.wanted = target["guid"], True

    def stop(self):
        self.wanted = False
        if self.alive:
            self._ask("stop")

    def problem(self):
        if self.wanted and not self.alive:
            return "o motor de som parou"
        return self._ask("problem") if self.running else None

    def configure(self, settings):
        self._tell("configure", settings)

    def set_volume(self, value):
        self._tell("set_volume", value)

    def set_mute(self, value):
        self._tell("set_mute", value)

    def listen(self):
        """Último segundo de som original em 48 kHz, ou None se nada novo tocou."""
        at = int(self._number("position"))
        if at < HEARD or at == self.last_position:
            return None
        self.last_position = at
        return np.roll(np.frombuffer(self.ring, "f4"), -(at % HEARD))[-48000:]

    side = property(lambda self: self._number("side"))

    def quit(self):
        self.wanted = False
        if self.alive:
            with self.send_lock:
                self.pipe.send(("quit", (), False))
            self.process.join(5)
