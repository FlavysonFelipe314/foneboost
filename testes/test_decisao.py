"""Regras do modo Automático, com leituras simuladas da rede neural."""
import unittest

from foneboost.ia.decisao import Judge, hint
from foneboost.ia.origem import Source, classify

MUSICA = {"fala": 0.0, "musica": 0.9, "plateia": 0.0}
FALA = {"fala": 0.95, "musica": 0.0, "plateia": 0.0}
MISTURA = {"fala": 0.7, "musica": 0.4, "plateia": 0.0}


def media(title, minutes, playing=True):
    return {"app": "Brave", "title": title, "artist": "", "playing": playing, "minutes": minutes}


def hear(judge, groups, seconds, source, side=0.2):
    scene = None
    for _ in range(int(seconds * 2)):
        scene = judge.update(groups, side, source)
    return scene


class Decisao(unittest.TestCase):
    def test_musica_e_reconhecida_em_menos_de_dois_segundos(self):
        self.assertEqual(hear(Judge(), MUSICA, 2, Source("player", 4, ("a", "Tempo Perdido", ""))), "musica")

    def test_serie_nunca_liga_a_limpeza_de_voz(self):
        source, judge = Source("player", 48, ("a", "Assistir agora", "")), Judge()
        for groups, seconds in ((FALA, 90), (MISTURA, 20), (FALA, 90)):
            self.assertNotEqual(hear(judge, groups, seconds, source, side=0.0), "fala")

    def test_titulo_de_episodio_usa_o_perfil_de_filmes(self):
        self.assertEqual(hear(Judge(), FALA, 1, Source("player", 48, ("a", "Série S01E02", ""))), "video")

    def test_jogo_no_navegador_com_video_pausado(self):
        source = classify(("brave", "", 1), media("Outro vídeo", 9, playing=False), 0)
        self.assertEqual(hear(Judge(), MUSICA, 4, source), "jogo")

    def test_palestra_liga_a_limpeza_e_musica_tira_na_hora(self):
        source, judge = Source("player", 50, ("a", "Aula 3 de cálculo", "")), Judge()
        self.assertEqual(hear(judge, FALA, 8, source, side=0.0), "fala")
        self.assertIsNone(judge.glance(MUSICA))

    def test_trocar_de_faixa_volta_ao_neutro(self):
        judge = Judge()
        hear(judge, FALA, 8, Source("player", 50, ("a", "Aula 3", "")), side=0.0)
        self.assertTrue(judge.changed(Source("player", 4, ("a", "Uma música", ""))))
        self.assertIsNone(judge.scene)

    def test_silencio_volta_ao_neutro(self):
        judge = Judge()
        hear(judge, MUSICA, 3, Source("player", 4, ("a", "x", "")))
        self.assertIsNone(judge.silence())

    def test_pistas_do_titulo(self):
        for title, scene in (("Yellow (Ao Vivo)", "aovivo"), ("MTV Unplugged", "aovivo"), ("Live Forever", None),
                             ("Aula 3", "fala"), ("Mr. Robot T1:E2", "video"), ("Queda Livre", None)):
            self.assertEqual(hint(("a", title, "")), scene, title)


if __name__ == "__main__":
    unittest.main()
