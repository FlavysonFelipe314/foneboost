"""Tela de abertura: aparece em instantes e mostra o que está carregando."""
import ctypes
import gc
import math
import threading
import time
import tkinter as tk

from ..caminhos import ASSETS

WIDTH, HEIGHT = 640, 380
BARS, LEFT, BASE = 34, 40, 296


class Splash:
    """Roda em uma linha de execução só dela, para se mover enquanto o app carrega."""

    def __init__(self):
        self.goal, self.label, self.done = 0.12, "Preparando", False
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def step(self, goal, label):
        self.goal, self.label = goal, label

    def close(self):
        self.goal, self.done = 1.0, True
        self.thread.join(1.5)

    def _run(self):
        self._show()
        gc.collect()  # o Tk exige ser desmontado na mesma linha de execução

    def _show(self):
        from PIL import Image, ImageTk
        root = tk.Tk()
        root.withdraw()
        root.overrideredirect(True)
        root.title("FoneBoost")
        scale = max(1.0, root.winfo_fpixels("1i") / 96)
        w, h = round(WIDTH * scale), round(HEIGHT * scale)
        root.geometry(f"{w}x{h}+{(root.winfo_screenwidth() - w) // 2}+{(root.winfo_screenheight() - h) // 2}")
        with Image.open(ASSETS / "abertura.png") as image:
            photo = ImageTk.PhotoImage(image.resize((w, h), Image.LANCZOS), master=root)
        canvas = tk.Canvas(root, width=w, height=h, highlightthickness=0, bg="#0c0d11")
        canvas.pack()
        canvas.create_image(0, 0, image=photo, anchor="nw")

        def at(*points):
            return [p * scale for p in points]
        bars = [canvas.create_line(*at(LEFT + i * 6.6, BASE, LEFT + i * 6.6, BASE), width=3 * scale, capstyle="round")
                for i in range(BARS)]
        canvas.create_line(*at(LEFT, 340, LEFT + 218, 340), width=4 * scale, fill="#2B2422", capstyle="round")
        track = canvas.create_line(*at(LEFT, 340, LEFT, 340), width=4 * scale, fill="#FF7A45", capstyle="round")
        words = canvas.create_text(*at(LEFT + 236, 340), anchor="w", fill="#C9C4C6", font=("Segoe UI", 10))
        root.update_idletasks()
        try:  # cantos arredondados no Windows 11
            corner = ctypes.c_int(2)
            window = ctypes.windll.user32.GetParent(root.winfo_id()) or root.winfo_id()
            ctypes.windll.dwmapi.DwmSetWindowAttribute(ctypes.c_void_p(window), 33, ctypes.byref(corner), 4)
        except OSError:
            pass
        root.deiconify()
        root.lift()
        began, now = time.perf_counter(), [0.0]

        def frame():
            t = time.perf_counter() - began
            now[0] += (self.goal - now[0]) * (0.35 if self.done else 0.07)
            for i, bar in enumerate(bars):
                near = i / BARS <= now[0]
                wave = abs(math.sin(t * 3.1 + i * 0.42)) * abs(math.sin(t * 1.3 + i * 0.17))
                size = (3 + 23 * wave) if near else 1.5
                x = LEFT + i * 6.6
                canvas.coords(bar, *at(x, BASE - size, x, BASE + size))
                canvas.itemconfigure(bar, fill="#FF7A45" if near else "#4A2A1D")
            canvas.coords(track, *at(LEFT, 340, LEFT + 218 * min(1.0, now[0]), 340))
            canvas.itemconfigure(words, text=self.label)
            if self.done and now[0] > 0.97:
                root.destroy()
            else:
                root.after(33, frame)
        frame()
        root.mainloop()
