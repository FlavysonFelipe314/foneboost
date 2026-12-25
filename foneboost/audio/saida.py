"""Saídas do Windows: volume, saída padrão e a rede de segurança que desfaz tudo."""
import ctypes
import json
import os
from pathlib import Path

from ..caminhos import DATA

import comtypes
from pycaw.constants import ERole
from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume

RESTORE = Path(os.environ.get("FONEBOOST_RESTORE") or DATA / "restaurar.json")
PREFIX = "{0.0.0.00000000}."


def endpoint(guid):
    dev = AudioUtilities.GetDeviceEnumerator().GetDevice(PREFIX + guid)
    raw = dev.Activate(IAudioEndpointVolume._iid_, comtypes.CLSCTX_ALL, None)
    return raw.QueryInterface(IAudioEndpointVolume)


def default_guid():
    dev = AudioUtilities.GetDeviceEnumerator().GetDefaultAudioEndpoint(0, 1)
    return dev.GetId()[len(PREFIX):].lower()


def set_default(guid):
    AudioUtilities.SetDefaultDevice(PREFIX + guid, [ERole.eConsole, ERole.eMultimedia])


def restore():
    """Devolve a saída padrão e o volume do notebook. Pode ser chamada de novo sem risco."""
    if not RESTORE.exists():
        return
    try:
        old = json.loads(RESTORE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    failed = False
    for action in (lambda: set_default(old["default"]),
                   lambda: endpoint(old["silent"]).SetMasterVolumeLevelScalar(old["volume"], None),
                   lambda: endpoint(old["silent"]).SetMute(old["mute"], None)):
        try:
            action()
        except Exception:  # um fone desconectado não impede o resto
            failed = True
    if not failed or default_guid() != old["silent"].lower():
        RESTORE.unlink(missing_ok=True)


def open_stream(audio, info, callback, output=True):
    """Abre na taxa e nos canais do próprio aparelho."""
    import pyaudiowpatch as pa
    side, rate = "output" if output else "input", int(info["defaultSampleRate"])
    return audio.open(format=pa.paFloat32, rate=rate, frames_per_buffer=rate // 100,
                      channels=min(2, int(info[f"max{side.title()}Channels"])),
                      stream_callback=callback,
                      **{side: True, f"{side}_device_index": info["index"]})


def find_output(audio, system_name):
    import pyaudiowpatch as pa
    api = audio.get_host_api_info_by_type(pa.paWASAPI)["index"]
    info = next((d for d in audio.get_device_info_generator()
                 if d["hostApi"] == api and d["maxOutputChannels"] >= 2
                 and d["name"] == system_name), None)
    if not info:
        raise OSError("esta saída de som não está disponível")
    return info


def guard(pid):
    """Espera o app terminar e desfaz as mudanças no Windows, se ele não tiver desfeito."""
    kernel = ctypes.WinDLL("kernel32")
    kernel.OpenProcess.restype = ctypes.c_void_p
    kernel.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
    process = kernel.OpenProcess(0x00100000, False, pid)
    while process and RESTORE.exists():
        if kernel.WaitForSingleObject(process, 1000) == 0:
            break
    restore()
