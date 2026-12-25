"""FoneBoost: volume, equalizador e voz limpa para qualquer fone. Abra com dois cliques."""
import multiprocessing
import os
import subprocess
import sys
import sysconfig
import winreg
from pathlib import Path


def use_right_python():
    """As bibliotecas em libs são do Python 3.13 comum; o duplo clique pode abrir outro."""
    if getattr(sys, "frozen", False):
        return
    if sys.version_info[:2] == (3, 13) and not sysconfig.get_config_var("Py_GIL_DISABLED"):
        return
    for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            with winreg.OpenKey(root, r"SOFTWARE\Python\PythonCore\3.13\InstallPath") as key:
                exe = Path(winreg.QueryValue(key, None)) / "pythonw.exe"
        except OSError:
            continue
        if exe.exists() and "FONEBOOST_REABERTO" not in os.environ:
            subprocess.Popen([str(exe), str(Path(__file__).resolve()), *sys.argv[1:]],
                             env={**os.environ, "FONEBOOST_REABERTO": "1"})
            sys.exit()
    from tkinter import messagebox
    messagebox.showerror("FoneBoost", "O FoneBoost precisa do Python 3.13 comum (64 bits), "
                                      "que não foi encontrado neste PC.")
    sys.exit(1)


if __name__ == "__main__":
    multiprocessing.freeze_support()
    use_right_python()
    from foneboost.aplicativo import main
    main()
