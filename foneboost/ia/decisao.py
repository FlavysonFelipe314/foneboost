"""Escolhe a cena juntando o que se ouve com a origem do som."""
import re
from collections import deque

import numpy as np

from .escuta import STEP

# Cena: nome na tela, perfil do equalizador e força do Limpar vozes.
SCENES = {
    "musica": ("música", "Música", 0.0),
    "aovivo": ("música ao vivo", "Mais presença", 0.0),
    "fala": ("palestra ou conversa", "Voz", 0.6),
    "dialogo": ("fala, sem limpar por garantia", "Mais presença", 0.0),
    "video": ("filme, série ou vídeo", "Filmes", 0.0),
    "jogo": ("jogo", "Jogos", 0.0),
}
TITLES = {
    "aovivo": r"\bao vivo\b|\blive (at|in|from|session|on)\b|[(\[-] ?live\b|\bac[uú]stico\b|\bunplugged\b|\bem concerto\b"
              r"|\blive performance\b|\bem show\b",
    "fala": r"\bpalestra\b|\baula\b|\bpodcast\b|\blecture\b|\bentrevista\b|\bcurso\b|\btutorial\b|\baudiobook\b"
            r"|\baudiolivro\b|\btedx?\b|\bwebinar\b|\bkeynote\b|\bconfer[eê]ncia\b|\bsemin[aá]rio\b|\bprega[cç][aã]o\b"
            r"|\bdiscurso\b|\bdebate\b|\baulas\b|\bpalestras\b|\bvideoaula\b",
    "video": r"\bs\d{1,2} ?[:.]? ?e\d{1,3}\b|\bt\d{1,2} ?[:.]? ?e\d{1,3}\b|\bepis[oó]dio\b|\bepisode\b|\btemporada\b|\bseason\b"
             r"|\btrailer\b|\bfilme\b|\bmovie\b|\bdublado\b|\blegendado\b|\bs[eé]rie\b|\bnetflix\b|\bprime video\b",
}
TITLES = {scene: re.compile(pattern, re.I) for scene, pattern in TITLES.items()}
LONG = 12  # minutos: acima disso, raramente é uma música só


def hint(key):
    """Pista do título, lida só aqui no PC."""
    title = key[1] if isinstance(key, tuple) else ""
    return next((scene for scene, pattern in TITLES.items() if pattern.search(title or "")), None)


class Judge:
    """Decide a cena com o que ouve e com a origem do som.

    Errar com o Limpar vozes ligado estraga filme e música; deixar de ligar quase não se nota.
    Por isso "fala" exige muita certeza para entrar e um único sinal de música para sair.
    """

    def __init__(self):
        self.key = None
        self.reset()

    def reset(self):
        self.scene, self.past = None, deque(maxlen=int(120 / STEP))
        return None

    def silence(self):
        """Nada tocando: volta ao som neutro na hora."""
        return self.reset()

    def changed(self, source):
        """Outra faixa, vídeo ou programa: nada do que se sabia vale mais."""
        if source.key == self.key:
            return False
        self.key = source.key
        self.reset()
        return True

    def glance(self, groups):
        """Olhada extra entre leituras: com a voz limpa, qualquer música tira na hora."""
        if self.scene == "fala" and groups["musica"] >= 0.15:
            self.reset()
        return self.scene

    def update(self, groups, side, source):
        """`side`: quanto o som muda de um lado para o outro (0 em gravação mono)."""
        self.changed(source)
        self.past.append((groups["fala"], groups["musica"], groups["plateia"], side))
        found = getattr(self, "_" + source.kind)(source)
        self.scene = found
        return found

    def _last(self, seconds):
        """Últimas leituras, ou None se ainda não há tantas."""
        n = round(seconds / STEP)
        return np.array(self.past)[-n:].T if len(self.past) >= n else None

    def _only_speech(self, seconds):
        view = self._last(seconds)
        if view is None:
            return False
        speech, music, _, side = view
        return np.mean(speech > 0.5) >= 0.65 and np.mean(music > 0.1) <= 0.02 and np.median(side) < 0.02

    def _music(self, seconds):
        view = self._last(seconds)
        return view is not None and np.mean(view[1]) >= 0.5 and np.mean(view[0] > 0.4) <= 0.1

    def _outro(self, _):
        return None  # sem saber a origem, melhor não mexer

    def _jogo(self, _):
        return "jogo"

    def _web(self, _):
        """Navegador com som sem mídia anunciada: jogo, a menos que seja só conversa."""
        view = self._last(3)
        if self.scene == "jogo" or view is None:
            return self.scene
        return None if np.mean(view[0] > 0.5) > 0.5 else "jogo"

    def _chamada(self, _):
        if self.past[-1][1] >= 0.15:
            return None
        return "fala" if self.scene == "fala" or self._only_speech(3) else None

    def _player(self, source):
        title, long = hint(source.key), bool(source.minutes and source.minutes >= LONG)
        now_music = self.past[-1][1]
        if title == "video":
            return "video"
        if self.scene == "fala":
            view = self._last(10)
            stay = now_music < 0.15 and (view is None or np.mean(view[0] > 0.4) >= 0.4)
            return "fala" if stay else None
        if self.scene in ("musica", "aovivo"):
            view = self._last(8)
            left = view is not None and np.mean(view[1]) < 0.15 and np.mean(view[0] > 0.5) > 0.6
            return None if left else self.scene
        # Diálogo de filme antigo soa igual a palestra: só o título autoriza limpar a voz.
        if title == "fala" and self._only_speech(5):
            return "fala"
        # Um filme tem trechos só de trilha: vídeo longo precisa de bem mais certeza.
        if self._music((60 if self.scene == "video" else 25) if long and title != "aovivo" else 1.5):
            crowd = max(p[2] for p in self.past)
            return "aovivo" if title == "aovivo" or crowd >= 0.15 else "musica"
        if self.scene == "video":
            return "video"
        if self._only_speech(12):
            return "dialogo"
        view = self._last(4)
        if view is not None and title != "fala":
            speech, music, _, side = view
            talks = np.mean(speech > 0.5) >= 0.4
            if talks and (np.mean(music > 0.1) >= 0.25 or np.median(side) > 0.05):
                return "video"
        return self.scene
