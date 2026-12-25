"""Onde ficam as peças do app e os ajustes, instalado ou rodando pelo código."""
import os
import sys
from pathlib import Path

FROZEN = bool(getattr(sys, "frozen", False))
HERE = Path(sys._MEIPASS).resolve() if FROZEN else Path(__file__).resolve().parent.parent
ASSETS, LIBS = HERE / "assets", HERE / "libs"
DATA = Path(os.environ["LOCALAPPDATA"]) / "FoneBoost" if FROZEN else HERE
DATA.mkdir(parents=True, exist_ok=True)
if str(LIBS) not in sys.path:
    sys.path.insert(0, str(LIBS))
