"""Deixa o cliente do Flet só com o que o FoneBoost usa.

O flet.exe carrega todos os plugins ao abrir, inclusive o reprodutor de vídeo (28 MB).
Aqui os que não usamos viram DLLs de poucos KB, com as mesmas funções de registro, vazias.
Precisa do gcc; sem ele, o cliente fica como veio.
"""
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

UNUSED = ("audioplayers_windows", "battery_plus", "connectivity_plus", "geolocator_windows", "local_auth_windows",
          "media_kit_libs_windows_video", "media_kit_video", "pasteboard", "permission_handler_windows",
          "record_windows", "rive_native", "share_plus", "flutter_timezone", "flutter_secure_storage_windows")
LEFTOVERS = ("rive_native.dll", "vk_swiftshader.dll", "vulkan-1.dll", "dartjni.dll", "zlib.dll",
             "flutter_local_notifications_windows.dll")


def exports(gcc, dll):
    text = subprocess.run([str(Path(gcc).with_name("objdump.exe")), "-p", str(dll)],
                          capture_output=True, text=True, check=True).stdout
    table = text.split("[Ordinal/Name Pointer] Table", 1)[1].split("\n\n", 1)[0]
    return [line.split()[-1] for line in table.splitlines()[1:] if "[" in line]


def slim(folder):
    gcc = shutil.which("gcc")
    if not gcc:
        print("gcc não encontrado: o cliente do Flet fica completo")
        return
    before = sum(f.stat().st_size for f in folder.rglob("*") if f.is_file())
    with tempfile.TemporaryDirectory() as temp:
        for name in UNUSED:
            dll, code = folder / f"{name}_plugin.dll", Path(temp) / f"{name}.c"
            names = [n for n in exports(gcc, dll) if n.endswith("RegisterWithRegistrar")]
            code.write_text("".join(f"__declspec(dllexport) void {n}(void *r) {{ (void)r; }}\n" for n in names))
            subprocess.run([gcc, "-shared", "-s", "-Os", "-nostdlib", "-Wl,-e,0", "-o", str(dll), str(code)], check=True)
        # O cliente só confere se o reprodutor existe; sem vídeo, nunca chama nada dele.
        code = Path(temp) / "mpv.c"
        code.write_text("__declspec(dllexport) int mpv_vazio(void) { return 0; }\n")
        subprocess.run([gcc, "-shared", "-s", "-Os", "-nostdlib", "-Wl,-e,0", "-o", str(folder / "libmpv-2.dll"), str(code)],
                       check=True)
    for name in LEFTOVERS:
        (folder / name).unlink(missing_ok=True)
    after = sum(f.stat().st_size for f in folder.rglob("*") if f.is_file())
    print(f"cliente do Flet: {before >> 20} -> {after >> 20} MB")


if __name__ == "__main__":
    import sys
    slim(Path(os.path.abspath(sys.argv[1])))
