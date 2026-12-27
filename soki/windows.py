"""Le parti di Windows: cattura dello schermo, tasto rapido, chiusura sicura dei processi figli. Solo ctypes."""
import ctypes
import struct
import threading
import time
import zlib
from ctypes import wintypes as w

user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
P = ctypes.c_void_p
TROVA = ctypes.WINFUNCTYPE(w.BOOL, P, w.LPARAM)
for funzione, risultato, argomenti in (
        (user32.GetDC, P, [P]), (user32.ReleaseDC, ctypes.c_int, [P, P]), (gdi32.CreateCompatibleDC, P, [P]),
        (gdi32.CreateCompatibleBitmap, P, [P, ctypes.c_int, ctypes.c_int]), (gdi32.SelectObject, P, [P, P]),
        (gdi32.BitBlt, w.BOOL, [P, *[ctypes.c_int] * 4, P, ctypes.c_int, ctypes.c_int, w.DWORD]),
        (gdi32.GetDIBits, ctypes.c_int, [P, P, w.UINT, w.UINT, P, P, w.UINT]), (gdi32.DeleteObject, w.BOOL, [P]),
        (gdi32.DeleteDC, w.BOOL, [P]), (kernel32.CreateJobObjectW, P, [P, w.LPCWSTR]),
        (kernel32.SetInformationJobObject, w.BOOL, [P, ctypes.c_int, P, w.DWORD]),
        (kernel32.AssignProcessToJobObject, w.BOOL, [P, P]), (user32.GetForegroundWindow, P, []),
        (user32.GetWindowRect, w.BOOL, [P, P]), (user32.GetWindowTextW, ctypes.c_int, [P, w.LPWSTR, ctypes.c_int]),
        (user32.GetClassNameW, ctypes.c_int, [P, w.LPWSTR, ctypes.c_int]), (user32.GetWindowThreadProcessId, w.DWORD, [P, P]),
        (user32.IsWindowVisible, w.BOOL, [P]), (user32.IsIconic, w.BOOL, [P]), (user32.IsWindow, w.BOOL, [P]),
        (user32.GetWindowLongW, ctypes.c_long, [P, ctypes.c_int]), (user32.EnumWindows, w.BOOL, [TROVA, w.LPARAM]),
        (user32.EnumChildWindows, w.BOOL, [P, TROVA, w.LPARAM]), (user32.IsZoomed, w.BOOL, [P]),
        (user32.PrintWindow, w.BOOL, [P, P, w.UINT]), (user32.MonitorFromWindow, P, [P, w.DWORD]),
        (user32.GetMonitorInfoW, w.BOOL, [P, P]), (user32.SendMessageW, P, [P, w.UINT, w.WPARAM, P]),
        (user32.LoadImageW, P, [P, w.LPCWSTR, w.UINT, ctypes.c_int, ctypes.c_int, w.UINT]), (user32.SetWindowPos, w.BOOL, [P, P, *[ctypes.c_int] * 4, w.UINT]),
        (user32.ShowWindow, w.BOOL, [P, ctypes.c_int]), (user32.SetForegroundWindow, w.BOOL, [P]),
        (user32.OpenClipboard, w.BOOL, [P]), (user32.SetClipboardData, P, [w.UINT, P]),
        (kernel32.GlobalAlloc, P, [w.UINT, ctypes.c_size_t]), (kernel32.GlobalLock, P, [P]), (kernel32.GlobalUnlock, w.BOOL, [P])):
    funzione.restype, funzione.argtypes = risultato, argomenti


def coordinate_vere():
    """Pixel reali anche con lo zoom di Windows: senza, su due monitor diversi il ritaglio sarebbe spostato."""
    ctypes.windll.shcore.SetProcessDpiAwareness(2)


def schermo_intero():
    """x, y, larghezza, altezza di tutti i monitor insieme."""
    return tuple(user32.GetSystemMetrics(i) for i in (76, 77, 78, 79))


def png(largo, alto, bgra):
    """PNG da pixel BGRA, righe dall'alto in basso."""
    rgb = bytearray(largo * alto * 3)
    rgb[0::3], rgb[1::3], rgb[2::3] = bgra[2::4], bgra[1::4], bgra[0::4]
    passo = largo * 3
    righe = b"".join(b"\0" + rgb[i:i + passo] for i in range(0, len(rgb), passo))
    blocco = lambda nome, dati: struct.pack(">I", len(dati)) + nome + dati + struct.pack(">I", zlib.crc32(nome + dati))
    return (b"\x89PNG\r\n\x1a\n" + blocco(b"IHDR", struct.pack(">IIBBBBB", largo, alto, 8, 2, 0, 0, 0))
            + blocco(b"IDAT", zlib.compress(righe, 1)) + blocco(b"IEND", b""))


def _pixel(largo, alto, disegna):
    """Pixel BGRA di ciò che `disegna(memoria, schermo)` copia in memoria. Non passa mai dal disco."""
    schermo = user32.GetDC(None)
    memoria = gdi32.CreateCompatibleDC(schermo)
    mappa = gdi32.CreateCompatibleBitmap(schermo, largo, alto)
    precedente = gdi32.SelectObject(memoria, mappa)
    try:
        riuscito = disegna(memoria, schermo)
        gdi32.SelectObject(memoria, precedente)
        intestazione = struct.pack("<IiiHHIIiiII", 40, largo, -alto, 1, 32, 0, 0, 0, 0, 0, 0)
        pixel = ctypes.create_string_buffer(largo * alto * 4)
        if not riuscito or gdi32.GetDIBits(memoria, mappa, 0, alto, pixel, ctypes.create_string_buffer(intestazione, 44), 0) != alto:
            raise OSError("Windows non ha permesso la cattura")
        return pixel.raw
    finally:
        gdi32.DeleteObject(mappa)
        gdi32.DeleteDC(memoria)
        user32.ReleaseDC(None, schermo)


def cattura(x, y, largo, alto):
    """PNG di una zona dello schermo."""
    return png(largo, alto, _pixel(largo, alto, lambda m, s: gdi32.BitBlt(m, 0, 0, largo, alto, s, x, y, 0x00CC0020)))


# --- finestre degli altri programmi ---

def _rettangolo(finestra):
    r = w.RECT()
    if not user32.GetWindowRect(finestra, ctypes.byref(r)):
        raise OSError("La finestra delle slide è stata chiusa")
    return r.left, r.top, r.right - r.left, r.bottom - r.top


def titolo(finestra):
    testo = ctypes.create_unicode_buffer(300)
    user32.GetWindowTextW(finestra, testo, 300)
    return testo.value


def _adatta(finestra):
    """Finestra vera di un altro programma: visibile, con titolo, non ridotta a icona e non sempre in primo piano."""
    processo = w.DWORD()
    user32.GetWindowThreadProcessId(finestra, ctypes.byref(processo))
    if processo.value == kernel32.GetCurrentProcessId() or not user32.IsWindowVisible(finestra) or user32.IsIconic(finestra):
        return False
    nascosta = w.DWORD()  # app di Windows sospese: risultano visibili ma non si vedono
    ctypes.windll.dwmapi.DwmGetWindowAttribute(P(finestra), 14, ctypes.byref(nascosta), 4)
    stile = user32.GetWindowLongW(finestra, -20)
    classe = ctypes.create_unicode_buffer(100)
    user32.GetClassNameW(finestra, classe, 100)
    if nascosta.value or stile & (0x80 | 0x8) or classe.value in ("Progman", "WorkerW", "Shell_TrayWnd") or not titolo(finestra):
        return False
    _, _, largo, alto = _rettangolo(finestra)
    return largo >= 300 and alto >= 200


def finestra_attiva():
    """La finestra in uso, oppure l'ultima usata se davanti c'è questo programma. None se non ce n'è."""
    davanti = user32.GetForegroundWindow()
    if davanti and _adatta(davanti):
        return davanti
    trovate = []

    def guarda(finestra, _):
        if _adatta(finestra):
            trovate.append(finestra)
            return False
        return True
    user32.EnumWindows(TROVA(guarda), 0)  # dalla più vicina alla più lontana
    return trovate[0] if trovate else None


def cattura_finestra(finestra):
    """(larghezza, altezza, pixel BGRA) della finestra, anche se è in parte coperta."""
    if not user32.IsWindow(finestra):
        raise OSError("La finestra delle slide è stata chiusa")
    if user32.IsIconic(finestra):
        raise OSError("La finestra delle slide è ridotta a icona")
    x, y, largo, alto = _rettangolo(finestra)
    pixel = _pixel(largo, alto, lambda m, s: user32.PrintWindow(finestra, m, 2))
    if len(set(campione(pixel))) < 3:  # alcuni programmi non si lasciano disegnare: si copia dallo schermo
        pixel = _pixel(largo, alto, lambda m, s: gdi32.BitBlt(m, 0, 0, largo, alto, s, x, y, 0x00CC0020))
    return largo, alto, pixel


def campione(pixel):
    """Un pixel ogni 13, solo il verde: basta per accorgersi di una slide diversa."""
    return pixel[1::52]


def area_di_lavoro(finestra):
    """x, y, larghezza, altezza utili del monitor su cui sta la finestra."""
    dati = ctypes.create_string_buffer(40)
    struct.pack_into("<I", dati, 0, 40)
    user32.GetMonitorInfoW(user32.MonitorFromWindow(finestra, 2), dati)
    a, b, c, d = struct.unpack_from("<4i", dati, 20)
    return a, b, c - a, d - b


def scala(finestra):
    """Lo zoom di Windows sul monitor della finestra: 1 è il 100%."""
    x, y = w.UINT(96), w.UINT(96)
    ctypes.windll.shcore.GetDpiForMonitor(P(user32.MonitorFromWindow(finestra, 2)), 0, ctypes.byref(x), ctypes.byref(y))
    return y.value / 96


def _classe(finestra):
    nome = ctypes.create_unicode_buffer(100)
    user32.GetClassNameW(finestra, nome, 100)
    return nome.value


def inizio_pagina(area, zoom=1):
    """Pixel occupati in alto da schede, indirizzo e preferiti in un browser a tutto schermo su quel monitor.
    Si misurano da Chrome o Edge, se aperti; altrimenti valgono quelli soliti di Chrome."""
    trovati = []

    def pagina(figlia, _):
        if user32.IsWindowVisible(figlia) and _classe(figlia) == "Chrome_RenderWidgetHostHWND":
            alto = _rettangolo(figlia)[1] - area[1]
            if 60 * zoom <= alto <= 220 * zoom:  # fuori da qui è un video a schermo intero o un altro programma fatto con Chrome
                trovati.append(alto)
        return not trovati

    def guarda(finestra, _):
        if (user32.IsWindowVisible(finestra) and user32.IsZoomed(finestra) and _classe(finestra).startswith("Chrome_WidgetWin")
                and area_di_lavoro(finestra) == area):
            user32.EnumChildWindows(finestra, TROVA(pagina), 0)
        return not trovati
    user32.EnumWindows(TROVA(guarda), 0)
    return trovati[0] if trovati else round(121 * zoom)


def accanto(area, cima, largo, spazio=0):
    """Posizione sul lato destro del monitor, da `cima` pixel sotto il bordo fino alla barra delle app. A destra resta `spazio`."""
    x, y, larga, alta = area
    largo = min(largo, larga - spazio)
    return x + larga - spazio - largo, y + cima, largo, alta - cima


def sistema_finestra(finestra, icona, posizione=None):
    """Barra del titolo scura, icona e, se indicata, posizione (x, y, larghezza, altezza) in pixel veri, bordo visibile compreso."""
    for grande, lato in ((0, 16), (1, 32)):
        user32.SendMessageW(finestra, 0x80, grande, user32.LoadImageW(None, icona, 1, lato, lato, 0x10))
    acceso = ctypes.c_int(1)
    ctypes.windll.dwmapi.DwmSetWindowAttribute(P(finestra), 20, ctypes.byref(acceso), 4)
    if posizione:
        user32.SetWindowPos(finestra, None, *posizione, 0x0004)
        # Windows aggiunge intorno un margine invisibile: si allarga la finestra di quel tanto, così il bordo che si vede è a filo.
        x, y, largo, alto = _rettangolo(finestra)
        vista = w.RECT()
        if ctypes.windll.dwmapi.DwmGetWindowAttribute(P(finestra), 9, ctypes.byref(vista), 16) == 0:
            sinistra, sopra = vista.left - x, vista.top - y
            destra, sotto = x + largo - vista.right, y + alto - vista.bottom
            user32.SetWindowPos(finestra, None, posizione[0] - sinistra, posizione[1] - sopra,
                                posizione[2] + sinistra + destra, posizione[3] + sopra + sotto, 0x0004)


def in_primo_piano(finestra):
    if user32.IsIconic(finestra):
        user32.ShowWindow(finestra, 9)
    user32.SetForegroundWindow(finestra)


def negli_appunti(testo):
    dati = testo.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-16-le") + b"\0\0"
    for _ in range(20):  # un altro programma può tenere occupati gli appunti per un attimo
        if user32.OpenClipboard(None):
            break
        time.sleep(0.05)
    else:
        raise OSError("Gli appunti sono occupati da un altro programma")
    try:
        user32.EmptyClipboard()
        memoria = kernel32.GlobalAlloc(0x0002, len(dati))
        ctypes.memmove(kernel32.GlobalLock(memoria), dati, len(dati))
        kernel32.GlobalUnlock(memoria)
        user32.SetClipboardData(13, memoria)
    finally:
        user32.CloseClipboard()


class TastiRapidi:
    """Ctrl+Alt+lettera da qualsiasi programma. `attivi` contiene solo le lettere che nessun altro sta già usando."""

    def __init__(self, azioni):
        self.azioni, self.attivi, self.pronto = azioni, set(), threading.Event()
        threading.Thread(target=self._ascolta, daemon=True).start()
        self.pronto.wait(5)

    def _ascolta(self):
        self.attivi = {l for l in self.azioni if user32.RegisterHotKey(None, ord(l), 0x4000 | 0x0002 | 0x0001, ord(l))}
        self.pronto.set()
        messaggio = w.MSG()
        while self.attivi and user32.GetMessageW(ctypes.byref(messaggio), None, 0, 0) > 0:
            if messaggio.message == 0x0312:
                self.azioni[chr(messaggio.wParam)]()


_gruppi = []


def chiudi_con_me(processo):
    """Se questo programma viene chiuso di forza, Windows chiude anche il processo: niente 18 GB rimasti occupati."""
    gruppo = kernel32.CreateJobObjectW(None, None)
    limiti = ctypes.create_string_buffer(144)  # JOBOBJECT_EXTENDED_LIMIT_INFORMATION a 64 bit
    struct.pack_into("<I", limiti, 16, 0x2000)  # KILL_ON_JOB_CLOSE
    riuscito = (kernel32.SetInformationJobObject(gruppo, 9, limiti, 144)
                and kernel32.AssignProcessToJobObject(gruppo, int(processo._handle)))
    _gruppi.append(gruppo)
    return bool(riuscito)
