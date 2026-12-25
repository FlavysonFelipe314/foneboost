"""Mede o modo Automático com gravações de domínio público ou de licença aberta do Internet Archive.

Uso: python avaliacao/avaliar.py <pasta com .npz>

Cada arquivo se chama `tipo__identificador.npz` e guarda trechos estéreo em 48 kHz, no formato (2, amostras).
O som passa pelo mesmo código do aplicativo: rede neural a cada 0,5 s e regras de decisão.
"""
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import foneboost  # noqa: E402,F401
import numpy as np  # noqa: E402

from foneboost.ia.decisao import Judge  # noqa: E402
from foneboost.ia.escuta import Ear, to_16k  # noqa: E402
from foneboost.ia.origem import Source  # noqa: E402

# O que o aplicativo saberia pelo Windows: duração, em minutos, e título.
PLAYER = {"estudio": (4, "Faixa"), "aovivo": (6, "Faixa"), "palestra": (50, "Aula 3"), "filme": (48, "Assistir agora")}
WANTED = {"estudio": {"musica", "aovivo"}, "aovivo": {"musica", "aovivo"}, "palestra": {"fala"}}
SECOND = 48000


def listen(ear, clip, source):
    """Cena em uso a cada meio segundo de gravação."""
    judge, mono, side = Judge(), clip.mean(axis=0), (clip[0] - clip[1]) / 2
    for end in range(SECOND, len(mono), SECOND // 2):
        part = slice(end - SECOND, end)
        apart = float(np.sqrt(np.mean(side[part] ** 2) / (np.mean(mono[part] ** 2) + 1e-9)))
        yield judge.update(ear.groups(to_16k(mono[part])), apart, source)


def main(folder):
    ear, seen, items, waits = Ear(), {}, {}, []
    for path in sorted(Path(folder).glob("*.npz")):
        kind, name = path.stem.split("__", 1)
        if kind not in PLAYER:
            continue
        minutes, title = PLAYER[kind]
        count = Counter()
        with np.load(path) as clips:
            for key in clips.files:
                clip = clips[key].astype("f4")
                if clip.shape[1] < 20 * SECOND:
                    continue
                scenes = list(listen(ear, clip, Source("player", minutes, ("app", title, ""))))
                count.update(str(s or "neutro") for s in scenes)
                if kind in WANTED:
                    waits.append(next((i / 2 + 1 for i, s in enumerate(scenes) if s in WANTED[kind]), None))
        if count:
            seen.setdefault(kind, Counter()).update(count)
            items.setdefault(kind, []).append({"id": name, "tempo": {k: round(v / count.total(), 3) for k, v in count.items()}})
    known = [w for w in waits if w is not None]
    result = {
        "gravacoes": {k: len(v) for k, v in items.items()},
        "minutos": {k: round(v.total() / 120, 1) for k, v in seen.items()},
        "tempo_em_cada_perfil": {k: {s: round(n / v.total(), 3) for s, n in v.most_common()} for k, v in seen.items()},
        "espera_mediana_s": float(np.median(known)) if known else None,
        "trechos_sem_acerto": len(waits) - len(known), "trechos": len(waits), "itens": items}
    out = Path(__file__).with_name("resultado.json")
    out.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in result.items() if k != "itens"}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
