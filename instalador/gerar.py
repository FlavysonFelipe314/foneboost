"""Gera o FoneBoost.exe (PyInstaller) e o instalador MSI (WiX 3).

Uso: python instalador/gerar.py <pasta de trabalho> <pasta do WiX>
"""
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from enxuga import slim
from msi import build_msi

ROOT = Path(__file__).resolve().parent.parent
WORK = Path(sys.argv[1]).resolve()
LIBS = ROOT / "libs"
VERSION = re.search(r'__version__ = "(.+?)"', (ROOT / "foneboost/__init__.py").read_text(encoding="utf-8"))[1]

RNNOISE = """RNNoise
Copyright (c) 2017, Mozilla
Copyright (c) 2007-2017, Jean-Marc Valin
Copyright (c) 2005-2017, Xiph.Org Foundation
Copyright (c) 2003-2004, Mark Borgerding

Redistribution and use in source and binary forms, with or without modification, are permitted
provided that the following conditions are met:
- Redistributions of source code must retain the above copyright notice, this list of conditions
  and the following disclaimer.
- Redistributions in binary form must reproduce the above copyright notice, this list of conditions
  and the following disclaimer in the documentation and/or other materials provided with the distribution.
- Neither the name of the Xiph.Org Foundation nor the names of its contributors may be used to endorse
  or promote products derived from this software without specific prior written permission.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS" AND ANY EXPRESS OR IMPLIED
WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A
PARTICULAR PURPOSE ARE DISCLAIMED. IN NO EVENT SHALL THE FOUNDATION OR CONTRIBUTORS BE LIABLE FOR ANY
DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED
TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION)
HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING
NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE
POSSIBILITY OF SUCH DAMAGE.
"""


def licenses(folder):
    """Reúne as licenças das bibliotecas distribuídas junto."""
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "rnnoise.txt").write_text(RNNOISE, encoding="utf-8")
    shutil.copy2(LIBS / "rnnoise/LICENSE", folder / "pyrnnoise.txt")
    python = Path(sys.base_prefix) / "LICENSE.txt"
    if python.exists():
        shutil.copy2(python, folder / "python.txt")
    # O prefixo libera caminhos com mais de 260 letras.
    for info in Path("\\\\?\\" + str(LIBS)).glob("*.dist-info"):
        name = info.name.split("-")[0]
        found = [f for f in info.rglob("*") if f.is_file() and
                 any(w in f.name.upper() for w in ("LICEN", "COPYING", "NOTICE"))]
        for i, file in enumerate(found or [info / "METADATA"]):
            shutil.copy2(file, folder / f"{name}{'-' + str(i) if i else ''}.txt")


def identity(path):
    """Nome, autor e versão que o Windows mostra nas propriedades do programa."""
    numbers = tuple(int(n) for n in VERSION.split(".")) + (0,)
    fields = {"CompanyName": "Flavyson Felipe", "FileDescription": "FoneBoost", "FileVersion": VERSION,
              "InternalName": "FoneBoost", "LegalCopyright": "© 2026 Flavyson Felipe. Licença MIT.",
              "OriginalFilename": "FoneBoost.exe", "ProductName": "FoneBoost", "ProductVersion": VERSION}
    strings = ", ".join(f"StringStruct({k!r}, {v!r})" for k, v in fields.items())
    path.write_text(f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={numbers}, prodvers={numbers}, mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1),
  kids=[StringFileInfo([StringTable("041604B0", [{strings}])]),
        VarFileInfo([VarStruct("Translation", [0x0416, 1200])])])""", encoding="utf-8")
    return str(path)


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(LIBS))
    from flet_desktop import ensure_client_cached
    client = Path(ensure_client_cached())  # baixa na primeira vez
    client = next(client.rglob("flet.exe")).parent
    sosfilt = next((LIBS / "scipy/signal").glob("_sosfilt.cp313-*.pyd"))
    cyutility = next((LIBS / "scipy").glob("_cyutility.cp313-*.pyd"))
    licenses(WORK / "licencas")
    subprocess.run([
        # -S: ignora bibliotecas de outros projetos instaladas neste PC.
        sys.executable, "-S", "-m", "PyInstaller", str(ROOT / "FoneBoost.pyw"), "--name", "FoneBoost", "--noconfirm",
        "--windowed", "--onedir", "--icon", str(ROOT / "assets/icone.ico"),
        "--version-file", identity(WORK / "versao.txt"), "--noupx", "--log-level", "WARN",
        "--distpath", str(WORK / "dist"), "--workpath", str(WORK / "build"), "--specpath", str(WORK),
        "--paths", str(LIBS), "--paths", str(ROOT), "--collect-submodules", "foneboost", "--hidden-import", "pystray._win32",
        "--collect-submodules", "flet", "--collect-submodules", "flet_desktop", "--collect-data", "flet",
        "--collect-all", "winrt",
        "--exclude-module", "scipy", "--exclude-module", "PIL._avif", "--exclude-module", "PIL._imagingft",
        "--exclude-module", "PIL._webp", "--exclude-module", "PIL._imagingcms", "--exclude-module", "matplotlib",
        "--exclude-module", "IPython", "--exclude-module", "pytest", "--exclude-module", "setuptools",
        "--exclude-module", "flet.testing", "--exclude-module", "flet.pytest_plugin", "--exclude-module", "pandas",
        "--add-data", f"{ROOT / 'assets/icone.ico'};assets", "--add-data", f"{ROOT / 'assets/icone.png'};assets",
        "--add-data", f"{ROOT / 'assets/abertura.png'};assets", "--add-data", f"{ROOT / 'assets/ia'};assets/ia",
        "--add-data", f"{ROOT / 'assets/fones'};assets/fones",
        "--add-binary", f"{sosfilt};libs/scipy/signal", "--add-binary", f"{cyutility};libs/scipy",
        "--add-binary", f"{LIBS / 'rnnoise/rnnoise.dll'};libs/rnnoise",
    ], check=True, env={**os.environ, "PYTHONPATH": os.pathsep.join(
        filter(None, [str(LIBS), os.environ.get("PYTHONPATH")]))})
    app = WORK / "dist/FoneBoost"
    # Copiados à parte para o PyInstaller não mexer nos arquivos do Flet.
    shutil.copytree(client, app / "_internal/flet_client", dirs_exist_ok=True)
    slim(app / "_internal/flet_client")
    # Cópias que ninguém carrega: o OpenBLAS já está em numpy.libs, e a rede neural usa só o .pyd.
    for extra in [*(app / "_internal").glob("libscipy_openblas*.dll"), app / "_internal/onnxruntime/capi/onnxruntime.dll"]:
        extra.unlink(missing_ok=True)
    shutil.copy2(ROOT / "assets/ia/LICENSE-yamnet.txt", WORK / "licencas/yamnet.txt")
    shutil.copy2(ROOT / "assets/fones/CREDITOS.txt", WORK / "licencas/fotos.txt")
    shutil.copytree(WORK / "licencas", app / "licencas", dirs_exist_ok=True)
    if "--so-app" in sys.argv:
        return
    build_msi(app, ROOT, WORK / "msi", Path(sys.argv[2]).resolve(), VERSION)


main()
