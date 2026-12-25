"""Monta o FoneBoost.msi com o WiX 3: por usuário, sem senha de administrador."""
import shutil
import subprocess
import uuid
from pathlib import Path
from xml.sax.saxutils import quoteattr as q

SPACE = uuid.UUID("5b0d6f5e-3f0a-4a52-9a53-6d3a6f0f1b57")
UPGRADE = "8C2D9E0B-52B6-4F0B-8E0F-6E0C8B7D4A11"  # nunca muda: é o que liga uma versão à outra
INNO = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\{7B0E6F0C-6B0B-4C55-9D1C-2F4B6B0E5A71}_is1"


def pictures(root, work):
    """Fundo e faixa das telas do instalador, na identidade do app."""
    from PIL import Image, ImageDraw
    icon = Image.open(root / "assets/icone.png").convert("RGBA")
    big = Image.new("RGB", (493, 312), "white")
    side = Image.new("RGB", (164, 312))
    for y in range(312):
        p = y / 311
        ImageDraw.Draw(side).line([(0, y), (164, y)], tuple(round(a + (b - a) * p) for a, b in zip((36, 16, 74), (255, 106, 43))))
    logo = icon.resize((92, 92), Image.LANCZOS)
    side.paste(logo, (36, 64), logo)
    big.paste(side, (0, 0))
    big.save(work / "fundo.bmp")
    strip = Image.new("RGB", (493, 58), "white")
    logo = icon.resize((40, 40), Image.LANCZOS)
    strip.paste(logo, (442, 9), logo)
    strip.save(work / "faixa.bmp")


def license_rtf(root, work):
    text = (root / "LICENSE").read_text(encoding="utf-8")
    body = "".join(c if ord(c) < 128 else f"\\u{ord(c)}?" for c in text.replace("\\", "\\\\")).replace("\n\n", "\\par\\par ").replace("\n", " ")
    (work / "licenca.rtf").write_text("{\\rtf1\\ansi\\deff0{\\fonttbl{\\f0 Segoe UI;}}\\f0\\fs18 " + body + "}", encoding="ascii")


def tree(folder, app, ids, level=4):
    """Uma pasta do app, com um componente para os arquivos dela."""
    pad, rel = "  " * level, folder.relative_to(app).as_posix()
    name = uuid.uuid5(SPACE, rel)
    out, files = [], sorted(f for f in folder.iterdir() if f.is_file())
    where = "INSTALLFOLDER" if folder == app else f"d{name.hex}"
    ids.append(f"c{name.hex}")
    out.append(f'{pad}<Component Id="c{name.hex}" Guid="{str(name).upper()}" Win64="yes">')
    out.append(f'{pad}  <RegistryValue Root="HKCU" Key="Software\\FoneBoost\\Instalador" Name="{name.hex}" Type="integer" Value="1" KeyPath="yes"/>')
    out.append(f'{pad}  <RemoveFolder Id="r{name.hex}" Directory="{where}" On="uninstall"/>')
    for file in files:
        key = "AppExe" if file == app / "FoneBoost.exe" else f"f{uuid.uuid5(SPACE, file.relative_to(app).as_posix()).hex}"
        out.append(f'{pad}  <File Id="{key}" Name={q(file.name)} Source={q(str(file))}/>')
    out.append(f"{pad}</Component>")
    for sub in sorted(d for d in folder.iterdir() if d.is_dir()):
        sub_id = uuid.uuid5(SPACE, sub.relative_to(app).as_posix()).hex
        out.append(f'{pad}<Directory Id="d{sub_id}" Name={q(sub.name)}>')
        out += tree(sub, app, ids, level + 1)
        out.append(f"{pad}</Directory>")
    return out


def build_msi(app, root, work, wix, version):
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    pictures(root, work)
    license_rtf(root, work)
    ids = []
    files = "\n".join(tree(Path(app), Path(app), ids))
    refs = "\n".join(f'      <ComponentRef Id="{i}"/>' for i in ids)
    source = (root / "instalador/FoneBoost.wxs").read_text(encoding="utf-8")
    for key, value in {"@VERSAO@": version, "@UPGRADE@": UPGRADE, "@INNO@": INNO, "@RAIZ@": str(root),
                       "@TRABALHO@": str(work), "@ARQUIVOS@": files, "@REFERENCIAS@": refs}.items():
        source = source.replace(key, value)
    (work / "FoneBoost.wxs").write_text(source, encoding="utf-8")
    extensions = ["-ext", "WixUIExtension", "-ext", "WixUtilExtension"]
    subprocess.run([str(wix / "candle.exe"), "-nologo", "-arch", "x64", *extensions, "-out", str(work / "FoneBoost.wixobj"),
                    str(work / "FoneBoost.wxs")], check=True, cwd=wix)
    # ICE61: reinstalar a mesma versão é de propósito. ICE91: o app é sempre instalado por usuário.
    subprocess.run([str(wix / "light.exe"), "-nologo", *extensions, "-cultures:pt-BR", "-sice:ICE61", "-sice:ICE91", "-spdb",
                    "-out", str(root / "instalador/FoneBoost.msi"), str(work / "FoneBoost.wixobj")], check=True, cwd=wix)
