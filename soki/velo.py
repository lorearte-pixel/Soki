"""Il velo su cui si trascina il rettangolo. È un processo a parte: scrive "x y larghezza altezza", o niente se si annulla."""
import tkinter as tk

from .windows import coordinate_vere, schermo_intero


def rettangolo(a, b):
    """x, y, larghezza, altezza da due angoli in qualsiasi ordine."""
    return min(a[0], b[0]), min(a[1], b[1]), abs(a[0] - b[0]), abs(a[1] - b[1])


def scegli(avvia=lambda v, tela: v.mainloop()):
    coordinate_vere()
    x, y, largo, alto = schermo_intero()
    v = tk.Tk()
    v.overrideredirect(True)
    v.geometry(f"{largo}x{alto}+{x}+{y}")
    v.attributes("-alpha", 0.3, "-topmost", True)
    tela = tk.Canvas(v, bg="black", cursor="crosshair", highlightthickness=0)
    tela.pack(fill="both", expand=True)
    inizio, scelto = [], []

    def muovi(e):
        if inizio:
            rx, ry, rl, ra = rettangolo(inizio[0], (e.x_root, e.y_root))
            tela.delete("r")
            tela.create_rectangle(rx - x, ry - y, rx - x + rl, ry - y + ra, outline="#ffcc00", width=3, fill="white", tags="r")

    def lascia(e):
        if inizio:
            scelto.append(rettangolo(inizio[0], (e.x_root, e.y_root)))
            v.destroy()
    tela.bind("<ButtonPress-1>", lambda e: inizio.append((e.x_root, e.y_root)))
    tela.bind("<B1-Motion>", muovi)
    tela.bind("<ButtonRelease-1>", lascia)
    v.bind("<Escape>", lambda e: v.destroy())
    v.bind("<ButtonPress-3>", lambda e: v.destroy())
    v.focus_force()
    avvia(v, tela)
    return scelto[0] if scelto else None


if __name__ == "__main__":
    zona = scegli()
    if zona:
        print(*zona, flush=True)
