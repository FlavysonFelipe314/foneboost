"""Cores, fontes e medidas usadas em todas as telas."""
import flet as ft
import numpy as np

THEMES = {
    "light": dict(bg="#F3F4F7", surface="#FFFFFF", ink="#12141A", muted="#667080", line="#E3E6EC",
                  soft="#EEF0F4", accent="#E04410", tint="#FFEDE6", good="#0E8A5F", hero="#15171D",
                  hero2="#262229", on="#FFFFFF"),
    "dark": dict(bg="#0D0F13", surface="#16191F", ink="#F1F3F7", muted="#98A1B0", line="#262A33",
                 soft="#20242C", accent="#FF7A45", tint="#38231B", good="#4FCB98", hero="#171A20",
                 hero2="#2C2422", on="#1B0D06"),
}
FONT, DISPLAY = "Segoe UI Variable Text", "Segoe UI Variable Display"
FMIN, FMAX, GRAPH_DB = 22.1, 22627.0, 14.0  # deixa cada faixa no centro da sua coluna
PAGES = [("inicio", "Início", ft.Icons.GRAPHIC_EQ_ROUNDED), ("eq", "Equalizador", ft.Icons.TUNE_ROUNDED),
         ("voz", "Voz", ft.Icons.MIC_NONE_ROUNDED), ("fone", "Meu fone", ft.Icons.HEADPHONES_ROUNDED),
         ("ajustes", "Ajustes", ft.Icons.SETTINGS_OUTLINED)]
FULL, QUICK = (1180, 760), (372, 506)
WINDOW = np.hanning(2048).astype("f4")


def signed(value, digits=1):
    text = f"{value:+.{digits}f}".replace(".", ",")
    return "0" if float(value) == 0 else text.removesuffix(",0")


def title_of(device):
    return device["kind_label"] if device["kind"] == "laptop" else device["name"]
