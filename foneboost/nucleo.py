"""Liga tudo: aparelhos, perfis por fone, motor de som e voz. Não conhece a interface."""
import json
import os
import queue
import threading
import time
from pathlib import Path

from .caminhos import DATA

import comtypes
import numpy as np

from .audio import efeitos, equalizador, saida
from .audio.processo import RemoteEngine
from .audio.voz import Voice
from .ia import decisao, escuta, origem
from .sistema import atalho, fones
from .sistema.midia import Media

SETTINGS = Path(os.environ.get("FONEBOOST_SETTINGS") or DATA / "ajustes.json")


class Core:
    def __init__(self):
        self.data = {"theme": "light", "device": None, "on": False, "profiles": {},
                     "custom": {}, "art": {}, "voice": {}, "mic": None, "tray_hint": False, "auto": False, "hotkey": atalho.PADRAO,
                     "instant": False}
        self._load()
        self.engine, self.voice = RemoteEngine(), Voice()
        self.volume, self.muted, self.volume_at = 0.0, False, 0.0
        self.voice.settings.update(self.data["voice"])
        self.outputs, self.mics, self.device = [], [], None
        self.message, self.rev, self.bypass = None, 0, False
        self.monitor = False
        self.toasts, self.jobs = queue.Queue(), queue.Queue()
        self.known, self.alive = None, True
        self.dirty = 0.0
        self.scene, self.media = None, Media()
        self.thread = threading.Thread(target=self._work, daemon=True)

    # ---------- ajustes ----------
    def _load(self):
        try:
            old = json.loads(SETTINGS.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        if "gains" in old:  # formato da primeira versão
            name = old.get("device")
            if name:
                self.data["profiles"][name] = {k: old[k] for k in ("gains", "boost", "preset") if k in old}
            self.data.update(device=name, on=bool(old.get("enabled")), custom=old.get("custom", {}))
        else:
            self.data.update({k: old[k] for k in self.data if k in old})

    def save(self):
        self.dirty = 0.0
        self.data["voice"] = dict(self.voice.settings)
        temp = SETTINGS.with_suffix(".tmp")
        temp.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(temp, SETTINGS)

    def touch(self):
        self.dirty = time.monotonic()

    @property
    def profile(self):
        """Ajustes do aparelho atual; cada fone guarda os seus."""
        key = self.device["label"] if self.device else self.data["device"] or "?"
        saved = self.data["profiles"].setdefault(key, {})
        for name, value in {**efeitos.DEFAULTS, "preset": "Neutro"}.items():
            saved.setdefault(name, list(value) if isinstance(value, list) else value)
        return saved

    @property
    def sound(self):
        """O que está valendo agora: o perfil, com a escolha da IA por cima no Automático."""
        if not self.data["auto"]:
            return self.profile
        _, preset, clean = decisao.SCENES[self.scene] if self.scene else (None, "Neutro", 0.0)
        return {**self.profile, "gains": [float(g) for g in equalizador.PRESETS[preset]], "preset": preset, "clean": clean}

    def set(self, **changes):
        # Mexer no perfil à mão desliga o Automático, partindo do som que se ouve.
        if self.data["auto"] and changes.keys() & {"gains", "preset", "clean"}:
            now = self.sound
            self.data["auto"] = False
            self.profile.update({k: now[k] for k in ("gains", "preset", "clean")})
        self.profile.update(changes)
        self.apply()
        self.touch()

    def apply(self):
        self.engine.configure(efeitos.DEFAULTS if self.bypass else self.sound)

    def set_bypass(self, value):
        self.bypass = value
        self.apply()

    def presets(self):
        return {**equalizador.PRESETS, **self.data["custom"]}

    def use_preset(self, name):
        self.set(gains=[float(g) for g in self.presets()[name]], preset=name)

    # ---------- modo Automático ----------
    def set_auto(self, on):
        self.data["auto"], self.scene = on, None
        self.apply()
        self.touch()
        self.rev += 1

    def _listen(self):
        """Ouve e decide, longe do processo que toca o saida."""
        comtypes.CoInitializeEx(0)
        ear = judge = watch = None
        quiet_at, turn = None, 0
        while self.alive:
            time.sleep(0.25)
            if not self.data["auto"]:
                ear = judge = None  # libera a memória do modelo
                time.sleep(0.25)
                continue
            try:
                if not ear:
                    ear, judge = escuta.Ear(), decisao.Judge()
                    watch = origem.Watcher(self.media, lambda: [self.engine.process.pid] if self.engine.process else [])
                x = self.engine.listen() if self.engine.running else None
                now, source = time.monotonic(), watch.read()
                if judge.changed(source):
                    self._set_scene(None)
                if x is None or np.abs(x[-9600:]).max() < 1e-4:  # pausa de verdade, não a de quem fala
                    quiet_at = quiet_at or now
                    if now - quiet_at >= (1.2 if self.scene == "fala" else 0.4) and self.scene:
                        judge.silence()
                        self._set_scene(None)
                    continue
                if quiet_at and now - quiet_at < 0.9:
                    continue  # espera o último segundo ser só do som novo
                quiet_at, turn = None, turn + 1
                if turn % 2 == 0:
                    self._set_scene(judge.update(ear.groups(escuta.to_16k(x)), self.engine.side, source))
                elif self.scene == "fala":
                    self._set_scene(judge.glance(ear.groups(escuta.to_16k(x))))
            except Exception as error:
                self.toasts.put(f"O modo Automático parou: {error}")
                self.set_auto(False)

    def _set_scene(self, scene):
        """Troca o som aos poucos, menos o Limpar vozes, que sai na hora."""
        if scene == self.scene or not self.data["auto"]:
            return
        before = self.sound["gains"]
        self.scene = scene
        self.rev += 1
        for step in range(1, 9):
            goal = self.sound
            if self.bypass or not self.data["auto"]:
                return self.apply()
            part = step / 8
            self.engine.configure({**goal, "gains": [a + (b - a) * part for a, b in zip(before, goal["gains"])]})
            time.sleep(0.05)

    # ---------- trabalho em segundo plano ----------
    def start(self):
        self.thread.start()
        self.media.start()
        threading.Thread(target=self._listen, daemon=True).start()

    def do(self, job, *args):
        self.jobs.put((job, args))

    def _work(self):
        comtypes.CoInitializeEx(0)
        saida.restore()  # desfaz o que uma queda anterior tenha deixado
        self._guarded(self._poll)
        self._guarded(self.engine.warm)
        while self.alive:
            try:
                job, args = self.jobs.get(timeout=1.5)
                self._guarded(job, *args)
            except queue.Empty:
                self._guarded(self._poll)
            if self.dirty and time.monotonic() - self.dirty > 0.8:
                self._guarded(self.save)
        self.voice.stop_playing()
        self.voice.stop()
        self._guarded(self.engine.stop)
        self._guarded(self.engine.quit)
        saida.restore()
        self._guarded(self.save)

    def _guarded(self, job, *args):
        try:
            job(*args)
        except Exception as error:
            self.message = str(error)
            self.toasts.put(f"Algo falhou: {error}")
            self.rev += 1

    def shutdown(self):
        self.alive = False
        self.media.stop()
        self.thread.join(6)

    def _poll(self):
        outputs, mics = fones.outputs(), fones.microphones()
        before = (self.outputs, self.mics, self.device, self.engine.running, self.message)
        labels = {d["label"] for d in outputs}
        new = [] if self.known is None else [
            d for d in outputs if d["label"] not in self.known and d["wearable"]]
        self.known, self.outputs, self.mics = labels, outputs, mics
        wearables = [d for d in outputs if d["wearable"]]
        chosen = next((d for d in outputs if d["label"] == self.data["device"]), None)
        if new:
            chosen = new[0]
            self.toasts.put(f"{chosen['name']} reconhecido")
        elif not chosen and wearables:
            chosen = wearables[0]
        # Sem fone, nada é escolhido sozinho: o reforço nunca passa para as caixas.
        self._use(chosen)
        self._read_volume()
        after = (outputs, mics, self.device, self.engine.running, self.message)
        if before != after:
            self.rev += 1

    def _use(self, device):
        running_on = self.engine.target if self.engine.running else None
        self.device = device
        if device:
            self.data["device"] = device["label"]
        if running_on and (not device or running_on != device["guid"]):
            self.engine.stop()
        elif running_on:
            problem = self.engine.problem()
            if problem:
                self.engine.stop()
                self.data["on"] = False
                self.message = f"Efeito desligado: {problem}."
                self.toasts.put(self.message)
        if self.data["on"] and device and not self.engine.running:
            silent = fones.silent_for(self.outputs, device)
            try:
                if not silent:
                    raise OSError("é preciso outra saída de som, como a do notebook")
                self.engine.start(device, silent, self.sound)
                self.apply()
                self.message = None
            except Exception as error:
                self.data["on"] = False
                self.message = f"Não consegui ligar: {error}"
                self.toasts.put(self.message)

    def _read_volume(self):
        if self.device and not self.engine.running and time.monotonic() - self.volume_at > 1:
            control = saida.endpoint(self.device["guid"])
            self.volume, self.muted = control.GetMasterVolumeLevelScalar(), bool(control.GetMute())

    def sync_volume(self):
        """Acompanha as teclas de volume enquanto o efeito está ligado."""
        if self.engine.running and time.monotonic() - self.volume_at > 0.6:
            self.volume, self.muted = self.engine.volume, self.engine.muted

    def _write_volume(self, value, mute):
        if self.device and not self.engine.running:
            control = saida.endpoint(self.device["guid"])
            if value is not None:
                control.SetMasterVolumeLevelScalar(value, None)
            control.SetMute(mute, None)

    def set_volume(self, value):
        self.volume, self.volume_at, self.muted = value, time.monotonic(), False
        if self.engine.running:
            self.engine.set_volume(value)
            self.engine.set_mute(False)
        else:
            self.do(self._write_volume, value, False)

    def set_mute(self, mute):
        self.muted, self.volume_at = mute, time.monotonic()
        if self.engine.running:
            self.engine.set_mute(mute)
        else:
            self.do(self._write_volume, None, mute)

    def _power(self, on):
        self.data["on"], self.message = on, None
        if not on:
            self.engine.stop()
        self._poll()
        self.touch()
        self.rev += 1

    def _select(self, label):
        self.data["device"], self.message = label, None
        self._poll()
        self.touch()
        self.rev += 1

    def power(self, on):
        self.do(self._power, on)

    def select(self, label):
        self.do(self._select, label)

    # ---------- voz ----------
    @property
    def mic(self):
        return next((m for m in self.mics if m["label"] == self.data["mic"]),
                    self.mics[0] if self.mics else None)

    @property
    def virtual(self):
        return next((d for d in self.outputs if d["kind"] == "virtual"), None)

    def _voice(self, on):
        if on and not self.mic:
            raise OSError("nenhum microfone encontrado")
        if on:
            self.voice.start(self.mic, self.device if self.monitor else None, self.virtual)
        else:
            self.voice.stop()
        self.rev += 1

    def voice_power(self, on):
        self.do(self._voice, on)

    def set_monitor(self, on):
        self.monitor = on
        if self.voice.running:
            self.do(self._voice, True)

    def set_mic(self, label):
        self.data["mic"] = label
        self.touch()
        if self.voice.running:
            self.do(self._voice, True)

    def set_voice(self, **changes):
        self.voice.configure(**changes)
        self.touch()

    def play_take(self, which):
        def job():
            device = self.device or (self.outputs[0] if self.outputs else None)
            if device:
                self.voice.play(which, device)
            self.rev += 1
        self.do(job)
