"""Monta o FoneBoost.msix, o pacote da Microsoft Store, a partir do app já gerado pelo gerar.py.

Uso: python instalador/msix.py <pasta do app> <pasta de trabalho>

A Store assina o pacote. O nome e o publicador abaixo vêm do Partner Center, em Identidade do produto,
depois de reservar o nome do app; sem eles o pacote serve só para testes.
"""
import re
import shutil
import subprocess
import sys
from pathlib import Path
from xml.sax.saxutils import quoteattr as q

from PIL import Image

NAME = "FlavysonFelipe.FoneBoost"
PUBLISHER = "CN=00000000-0000-0000-0000-000000000000"
PUBLISHER_NAME = "Flavyson Felipe"

ROOT = Path(__file__).resolve().parent.parent
VERSION = re.search(r'__version__ = "(.+?)"', (ROOT / "foneboost/__init__.py").read_text(encoding="utf-8"))[1]
ABOUT = "Mais volume, equalizador e som ajustado por IA para qualquer fone."

MANIFEST = f"""<?xml version="1.0" encoding="utf-8"?>
<Package xmlns="http://schemas.microsoft.com/appx/manifest/foundation/windows10"
  xmlns:uap="http://schemas.microsoft.com/appx/manifest/uap/windows10"
  xmlns:uap7="http://schemas.microsoft.com/appx/manifest/uap/windows10/7"
  xmlns:rescap="http://schemas.microsoft.com/appx/manifest/foundation/windows10/restrictedcapabilities"
  IgnorableNamespaces="uap uap7 rescap">
  <Identity Name={q(NAME)} Publisher={q(PUBLISHER)} Version="{VERSION}.0" ProcessorArchitecture="x64"/>
  <Properties>
    <DisplayName>FoneBoost</DisplayName>
    <PublisherDisplayName>{PUBLISHER_NAME}</PublisherDisplayName>
    <Description>{ABOUT}</Description>
    <Logo>Imagens\\Loja.png</Logo>
  </Properties>
  <Dependencies>
    <TargetDeviceFamily Name="Windows.Desktop" MinVersion="10.0.19041.0" MaxVersionTested="10.0.26100.0"/>
  </Dependencies>
  <Resources><Resource Language="pt-BR"/></Resources>
  <Applications>
    <Application Id="FoneBoost" Executable="FoneBoost.exe" EntryPoint="Windows.FullTrustApplication">
      <uap:VisualElements DisplayName="FoneBoost" Description={q(ABOUT)} BackgroundColor="transparent"
        Square150x150Logo="Imagens\\Medio.png" Square44x44Logo="Imagens\\Icone.png">
        <uap:DefaultTile Wide310x150Logo="Imagens\\Largo.png"/>
      </uap:VisualElements>
    </Application>
  </Applications>
  <Capabilities>
    <uap7:Capability Name="globalMediaControl"/>
    <rescap:Capability Name="runFullTrust"/>
    <DeviceCapability Name="microphone"/>
  </Capabilities>
</Package>
"""


def sdk():
    """A pasta mais nova do SDK do Windows que tem as ferramentas de pacote."""
    found = Path(r"C:\Program Files (x86)\Windows Kits\10\bin").glob("10.*/x64/makeappx.exe")
    return max(found, key=lambda p: [int(n) for n in p.parts[-3].split(".")]).parent


def pictures(folder):
    """Ícones do menu Iniciar e da barra de tarefas, nos tamanhos que o Windows escolhe."""
    folder.mkdir()
    big = Image.open(ROOT / "assets/icone.png").convert("RGBA")
    ico = Image.open(ROOT / "assets/icone.ico")

    def icon(size):
        # O .ico tem um desenho próprio para tamanhos pequenos.
        return ico.ico.getimage((size, size)).convert("RGBA") if (size, size) in ico.ico.sizes() \
            else big.resize((size, size), Image.LANCZOS)

    def tile(name, width, height, share):
        for scale in (100, 125, 150, 200, 400):
            w, h = (round(n * scale / 100) for n in (width, height))
            art, picture = icon(round(h * share)), Image.new("RGBA", (w, h))
            picture.paste(art, ((w - art.width) // 2, (h - art.height) // 2), art)
            picture.save(folder / f"{name}.scale-{scale}.png")
    tile("Loja", 50, 50, 1)
    tile("Icone", 44, 44, 1)
    tile("Medio", 150, 150, 0.6)
    tile("Largo", 310, 150, 0.6)
    for size in (16, 20, 24, 30, 32, 36, 40, 48, 60, 64, 72, 80, 96, 256):
        for form in ("", "_altform-unplated", "_altform-lightunplated"):
            icon(size).save(folder / f"Icone.targetsize-{size}{form}.png")


def main():
    app, work, tools = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), sdk()
    package, out = work / "FoneBoost", ROOT / "instalador/FoneBoost.msix"
    shutil.rmtree(package, ignore_errors=True)
    shutil.copytree(app, package)
    pictures(package / "Imagens")
    (package / "AppxManifest.xml").write_text(MANIFEST, encoding="utf-8")

    def run(tool, *args):
        subprocess.run([str(tools / tool), *map(str, args)], check=True, stdout=subprocess.DEVNULL)
    run("makepri.exe", "createconfig", "/cf", work / "recursos.xml", "/dq", "pt-BR", "/o")
    # Um índice só, em vez de um por escala de tela.
    config = work / "recursos.xml"
    config.write_text(re.sub(r"<packaging>.*?</packaging>", "", config.read_text(encoding="utf-8"), flags=re.S), encoding="utf-8")
    # Só as imagens entram no índice; sem isto, ele listaria os mais de mil arquivos do app.
    index = work / "indice"
    shutil.rmtree(index, ignore_errors=True)
    shutil.copytree(package / "Imagens", index / "Imagens")
    run("makepri.exe", "new", "/pr", index, "/cf", config, "/in", NAME,
        "/of", package / "resources.pri", "/o")
    run("makeappx.exe", "pack", "/d", package, "/p", out, "/o")
    print(out, f"{out.stat().st_size / 1e6:.0f} MB")


main()
