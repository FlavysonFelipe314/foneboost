"""Baixa as bibliotecas para a pasta libs/. Rode uma vez depois de clonar: python preparar.py

Precisa do Python 3.13 comum, de 64 bits, no Windows.
"""
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
LIBS = HERE / "libs"


def pip(*args):
    subprocess.run([sys.executable, "-m", "pip", *map(str, args)], check=True)


def rnnoise():
    """Do pacote pyrnnoise só interessam a DLL e a licença."""
    folder = LIBS / "rnnoise"
    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as temp:
        pip("download", "pyrnnoise==0.4.6", "--no-deps", "--only-binary", ":all:", "--platform", "win_amd64", "-d", temp)
        with zipfile.ZipFile(next(Path(temp).glob("*.whl"))) as wheel:
            names = wheel.namelist()
            (folder / "rnnoise.dll").write_bytes(wheel.read(next(n for n in names if n.endswith("rnnoise.dll"))))
            (folder / "LICENSE").write_bytes(wheel.read(next(n for n in names if n.endswith("LICENSE"))))


if __name__ == "__main__":
    if sys.version_info[:2] != (3, 13):
        sys.exit("Use o Python 3.13 comum, de 64 bits.")
    if "--so-rnnoise" not in sys.argv:
        pip("install", "--target", LIBS, "--upgrade", "-r", HERE / "requirements.txt")
    rnnoise()
    print("Pronto. Abra o FoneBoost.pyw.")
