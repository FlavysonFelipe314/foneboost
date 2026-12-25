"""Escolha do atalho de teclado."""
import unittest

from foneboost.sistema import atalho


class Atalho(unittest.TestCase):
    def test_monta_a_combinacao(self):
        self.assertEqual(atalho.from_event("b", True, True, False, False), "Ctrl+Alt+B")
        self.assertIsNone(atalho.from_event("Control Left", True, False, False, False))

    def test_recusa_o_que_atrapalha(self):
        for combo in ("A", "Shift+A", "Ctrl+C", "Alt+F4"):
            self.assertIsNotNone(atalho.problem(combo), combo)
        for combo in (atalho.PADRAO, "F9", "Ctrl+Shift+F9"):
            self.assertIsNone(atalho.problem(combo), combo)


if __name__ == "__main__":
    unittest.main()
