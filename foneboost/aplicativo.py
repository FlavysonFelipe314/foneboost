"""Abre o FoneBoost: uma janela por vez, tela de abertura, núcleo e interface."""
import ctypes
import os
import shutil
import sys
import time
from pathlib import Path
from tkinter import messagebox

from .caminhos import DATA, FROZEN, HERE


def tie_window():
    """Faz o Windows fechar a janela do Flet se este processo cair."""
    import psutil
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateJobObjectW.restype = kernel.OpenProcess.restype = ctypes.c_void_p
    kernel.SetInformationJobObject.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_ulong]
    kernel.AssignProcessToJobObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    kernel.CloseHandle.argtypes = [ctypes.c_void_p]
    job = kernel.CreateJobObjectW(None, None)
    limits = (ctypes.c_ubyte * 144)()             # JOBOBJECT_EXTENDED_LIMIT_INFORMATION
    ctypes.c_ulong.from_buffer(limits, 16).value = 0x2000  # KILL_ON_JOB_CLOSE
    kernel.SetInformationJobObject(job, 9, limits, len(limits))
    for child in psutil.Process().children():
        if child.name().lower() == "flet.exe":
            handle = kernel.OpenProcess(0x0101, False, child.pid)
            if handle:
                kernel.AssignProcessToJobObject(job, handle)
                kernel.CloseHandle(handle)
    if tie_window.last:
        kernel.CloseHandle(tie_window.last)  # da janela anterior, que já fechou
    tie_window.last = job  # fica aberto enquanto a janela viver


tie_window.last = None


def already_open():
    """Se o app já está na barra, traz a janela dele para a frente."""
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateMutexW.restype = kernel.OpenEventW.restype = ctypes.c_void_p
    kernel.SetEvent.argtypes = [ctypes.c_void_p]
    kernel.CreateMutexW(None, False, os.environ.get("FONEBOOST_MUTEX", "FoneBoost-app"))
    if ctypes.get_last_error() != 183:
        return False
    event = kernel.OpenEventW(0x0002, False, "FoneBoost-abrir")
    if event:
        kernel.SetEvent(event)
    else:
        messagebox.showinfo("FoneBoost", "O FoneBoost já está aberto.")
    return True


def close_running(limit=12):
    """Pede ao app aberto que se encerre e espera; o instalador usa antes de trocar os arquivos."""
    import psutil
    kernel = ctypes.WinDLL("kernel32")
    kernel.OpenEventW.restype = ctypes.c_void_p
    kernel.SetEvent.argtypes = [ctypes.c_void_p]
    event = kernel.OpenEventW(0x0002, False, "FoneBoost-fechar")
    if event:
        kernel.SetEvent(event)
    folder, end = str(Path(sys.executable).parent).lower(), time.monotonic() + limit
    while time.monotonic() < end:
        others = [p for p in psutil.process_iter(["exe"]) if p.pid != os.getpid()
                  and (p.info["exe"] or "").lower().startswith(folder)]
        if not others:
            break
        time.sleep(0.2)


def self_test(report):
    """Confere se o pacote está completo, sem abrir janela."""
    import numpy as np
    from .audio import efeitos, processo  # noqa: F401
    from .ia import escuta
    from .interface import abertura, janela, segundo_plano  # noqa: F401
    from .sistema import fones, midia
    from . import nucleo  # noqa: F401
    media = midia.Media()
    media.start()
    heard = escuta.Ear().groups(np.zeros(16000, "f4"))
    efeitos.Processor({"clean": 0.9}).process(np.zeros((960, 2), "f4"))
    time.sleep(3)
    try:
        found = len(fones.outputs())
    except OSError:
        found = "sem áudio"  # servidores de teste não têm placa de som
    Path(report).write_text(
        f"ok aparelhos={found} midia={media.loop is not None} ia={len(heard) == 3} "
        f"abertura={(HERE / 'assets/abertura.png').exists()} flet={(HERE / 'flet_client/flet.exe').exists()}",
        encoding="utf-8")
    os._exit(0)


def main():
    if sys.argv[1:2] == ["--guarda"]:
        from .audio import saida
        return saida.guard(int(sys.argv[2]))
    if FROZEN and sys.argv[1:2] in (["--encerrar"], ["--remover"]):
        close_running()
        if sys.argv[1] == "--remover":
            shutil.rmtree(DATA, ignore_errors=True)
        return
    if sys.argv[1:2] == ["--autoteste"]:
        return self_test(sys.argv[2])
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        pass
    if already_open():
        return
    from .interface.abertura import Splash
    splash = Splash()
    try:
        if FROZEN:
            os.environ["FLET_VIEW_PATH"] = str(HERE / "flet_client")
        splash.step(0.4, "Carregando a interface")
        import flet as ft
        from .interface.janela import Interface
        from .interface.segundo_plano import Background
        splash.step(0.65, "Preparando o som")
        from .nucleo import Core
        core = Core()
        base = Background(core)
    except Exception as error:
        splash.close()
        messagebox.showerror("FoneBoost", f"Não consegui abrir o FoneBoost:\n\n{error}"[:900])
        raise
    sys.setswitchinterval(0.001)
    core.start()
    splash.step(0.9, "Procurando seu fone")

    def show(request):
        async def window(page):
            tie_window()
            base.window = Interface(page, base)
            await base.window.open(request)
            splash.close()
        ft.run(window, view=ft.AppView.FLET_APP_HIDDEN)

    try:
        base.run(show)
    finally:
        core.shutdown()  # também devolve o som do Windows se a janela cair
