"""Domande e risposte su un'immagine, senza finestre: la parte in comune tra cattura e compagno di studio."""
import base64
import struct
import threading
import time

from .motore import Occupato

COPIA = "Copia il testo"  # questa risposta finisce anche negli appunti

LIMITE = {"low": 28000, "high": 17000}  # caratteri di conversazione, per restare con la risposta nei 16384 token di Qwen4


def peso(contenuto):
    """Caratteri di un messaggio; un'immagine conta in base alla sua grandezza (circa un token ogni 28x28 pixel)."""
    if isinstance(contenuto, str):
        return len(contenuto)
    totale = 0
    for c in contenuto:
        if c["type"] == "text":
            totale += len(c["text"])
        else:
            largo, alto = struct.unpack(">II", base64.b64decode(c["image_url"]["url"].split(",", 1)[1][:32])[16:24])
            totale += largo * alto * 3 // 784
    return totale


def accorcia(messaggi, limite):
    """Se la conversazione è troppo lunga toglie gli scambi più vecchi, mai il primo (ha la pagina) né l'ultima domanda."""
    messaggi = list(messaggi)
    while len(messaggi) > 3 and sum(peso(m["content"]) for m in messaggi) > limite:
        del messaggi[2:4]
    return messaggi


def immagine_url(png):
    return "data:image/png;base64," + base64.b64encode(png).decode()


def contenuto(testo, *immagini):
    """Il messaggio per Qwen4: prima le immagini, poi il testo."""
    immagini = [i for i in immagini if i]
    return [*({"type": "image_url", "image_url": {"url": i}} for i in immagini), {"type": "text", "text": testo}] if immagini else testo


class Dialogo:
    """`invia(nome, dato)` manda gli eventi alla pagina. `prepara(domanda)` precede ogni domanda: restituisce il materiale
    da aggiungere, anche vuoto, oppure None se non c'è niente da guardare. Per i pulsanti la domanda è vuota.
    `concluso(voce, voci)` riceve ogni domanda con la sua risposta: serve a chi le vuole conservare."""

    def __init__(self, motore, invia, sistema, pronte, prepara, copia, concluso=lambda voce, voci: None):
        self.motore, self.invia, self.sistema, self.pronte = motore, invia, sistema, dict(pronte)
        self.prepara, self.copia, self.concluso, self.voci = prepara, copia, concluso, []
        self.messaggi, self.immagine, self.occupata, self.ferma = [], None, False, threading.Event()
        self.blocco = threading.Lock()

    def nuova_immagine(self, png, nota=None, voci=()):
        """Si riparte da un'immagine nuova, o da nessuna. Con una nota il testo di prima resta leggibile, senza viene tolto.
        `voci` sono le domande già fatte su questa immagine, da cui la conversazione riprende."""
        self.messaggi, self.immagine, self.voci = [], immagine_url(png) if png else None, list(voci)
        for v in self.voci:
            self.messaggi += [{"role": "user", "content": contenuto(self.pronte.get(v["domanda"], v["domanda"]),
                                                                    None if self.messaggi else self.immagine, v.get("ritaglio"))},
                              {"role": "assistant", "content": v["risposta"]}]
        self.invia("pulisci" if nota is None else "nota", nota)

    def chiedi(self, domanda, pulsante=False, meglio=False, ritaglio=None):
        """True se la domanda è partita. Con `pulsante` la domanda è il nome di una di quelle pronte."""
        with self.blocco:
            domanda = domanda.strip()
            if self.occupata or not domanda:
                return False
            materiale = self.prepara("" if pulsante else domanda)
            if materiale is None:
                return False
            testo = (materiale + "\n\nDOMANDA\n" if materiale else "") + (self.pronte[domanda] if pulsante else domanda)
            nuovo = contenuto(testo, None if self.messaggi else self.immagine, ritaglio)
            self.occupata, self.ferma = True, threading.Event()
        self.invia("occupata", True)
        self.invia("domanda", {"testo": domanda, "ritaglio": ritaglio})
        threading.Thread(target=self._rispondi, daemon=True, args=(
            [*self.messaggi, {"role": "user", "content": nuovo}], "high" if meglio else "low", self.ferma,
            pulsante and domanda == COPIA, {"id": f"{time.time_ns():x}", "domanda": domanda, "ritaglio": ritaglio})).start()
        return True

    def _rispondi(self, messaggi, ragionamento, ferma, da_copiare, voce):
        testo, motivo, errore = "", None, None
        try:
            for tipo, pezzo in self.motore.chiedi(accorcia(messaggi, LIMITE[ragionamento]), ragionamento, ferma, self.sistema):
                if tipo == "testo":
                    testo += pezzo
                    self.invia("pezzo", pezzo)
                elif tipo == "fine":
                    motivo = pezzo
            if da_copiare and testo and motivo == "stop":
                self.copia(testo)
        except Occupato as e:
            errore = str(e)
        except Exception as e:  # la finestra deve restare usabile
            errore = f"Errore imprevisto: {e!r}"
        if testo:  # senza risposta la domanda non resta nella conversazione, così si può rifare
            self.messaggi = [*messaggi, {"role": "assistant", "content": testo}]
            voce["risposta"] = testo
            self.voci.append(voce)
            try:
                self.concluso(voce, self.voci)
            except OSError as e:
                errore = f"Risposta non salvata: {e}"
            self.invia("voce", voce["id"])
        self.invia("stato", errore or ("Fermato." if ferma.is_set() else "Risposta tagliata: era troppo lunga." if motivo == "length"
                                       else "Testo copiato negli appunti: incollalo con Ctrl+V." if da_copiare
                                       else "Puoi continuare a chiedere."))
        self.occupata = False
        self.invia("occupata", False)
