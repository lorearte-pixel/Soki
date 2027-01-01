"""Un lavoro lungo del modello che lo studente ha chiesto (la mappa, un riassunto) ma che lascia il posto a ogni sua domanda."""
import json
import threading
import time

from .motore import Occupato
from .schema import barre_rotte


class Annullato(Exception):
    pass


class Lavoro:
    """Uno per volta. `stato` è ciò che la pagina mostra: {**chi, "testo", "fatto"}, oppure {**chi, "errore"}; `chi` dice di che cosa si tratta.
    Chi eredita scrive `_fai` e, in `TIPO`, il nome del lavoro per le misure."""
    TIPO = "altro"

    def __init__(self, motore, studio, invia, lettore=None):
        self.motore, self.studio, self.invia, self.lettore = motore, studio, invia, lettore
        self.chi, self.stato, self.ferma, self.annullata, self.lavoro = {}, None, threading.Event(), False, None

    @property
    def impegnato(self):
        return bool(self.lavoro and self.lavoro.is_alive())

    def _parti(self, **chi):
        self.chi, self.annullata, self.ferma = chi, False, threading.Event()
        self._avanza("Mi preparo…", 0)
        self.lavoro = threading.Thread(target=self._lavora, daemon=True)
        self.lavoro.start()
        return True

    def annulla(self):
        self.annullata = True
        self.ferma.set()

    def _avanza(self, testo, fatto):
        self.stato = {**self.chi, "testo": testo, "fatto": fatto}
        self.invia(self.stato)

    def _lavora(self):
        try:
            self._fai()
            self.stato = None
            self.invia({**self.chi, "pronta": True})
        except Annullato:
            self.stato = None
            self.invia({**self.chi, "annullata": True})
        except Exception as e:  # la finestra deve restare usabile
            self.stato = {**self.chi, "errore": str(e) if isinstance(e, Occupato) else "La risposta del modello non si capisce. Riprova." if isinstance(e, ValueError)
                          else f"Errore imprevisto: {e!r}"}
            self.invia(self.stato)

    def _accendi(self):
        if self.motore.server:
            return
        self._avanza("Aspetto che il modello sia acceso…", 0)
        self.motore.prepara()
        if not self.motore.server and not self.motore.voluto:  # durante una pausa invece si riaccende da solo
            raise Occupato("Il modello non si accende: il motivo è scritto qui sotto.")

    def _aspetta_scansioni(self, documenti):
        """Le pagine senza testo le trascrive il Lettore, che intanto dà la precedenza a questi PDF."""
        if not self.lettore:
            return
        nomi, tutte, prima = {d.nome for d in documenti}, None, None
        self.lettore.attesi |= nomi
        try:
            while mancano := len(self.lettore.mancano(nomi)):
                if self.annullata:
                    raise Annullato
                tutte = tutte or mancano
                if mancano != prima:
                    self._avanza(f"Leggo le pagine senza testo ({tutte - mancano + 1} di {tutte})…", 0)
                    prima = mancano
                time.sleep(0.2)
        finally:
            self.lettore.attesi -= nomi

    def _chiedi(self, domanda, sistema, formato=None, tetto=None, prima=(), ragionamento="veloce", formule=False):
        """Una risposta del modello: ciò che c'è nel JSON se c'è un `formato`, altrimenti il testo. `domanda` è un testo o il contenuto
        di un messaggio con immagini, `prima` i messaggi che la precedono; con `formule` un LaTeX
        illeggibile si fa rifare. Se intanto arriva una domanda dello studente, la richiesta si ferma e poi si rifà."""
        altro = {"ragionamento": ragionamento} if ragionamento != "veloce" else {}
        pezzi = [{"type": "text", "text": domanda}] if isinstance(domanda, str) else domanda
        for sprone in ("", *["\n\nScrivi subito la risposta, completa e senza dilungarti."] * 2):
            messaggio = domanda + sprone if isinstance(domanda, str) else [{"role": "user", "content": [*pezzi, *([{"type": "text", "text": sprone}] if sprone else [])]}]
            if prima:
                messaggio = [*prima, *([{"role": "user", "content": messaggio}] if isinstance(messaggio, str) else messaggio)]
            while True:
                self.ferma = ferma = threading.Event()
                if self.annullata:
                    raise Annullato
                risposta = self.motore.decidi(messaggio, ferma, sistema, formato, fondo=True, tetto=tetto, lavoro=self.TIPO, **altro)
                if self.annullata:
                    raise Annullato
                if not ferma.is_set():
                    break
            try:
                if risposta.strip() and not (formule and barre_rotte(risposta)):
                    return json.loads(risposta) if formato else risposta.strip()
            except ValueError:  # a metà
                pass
        raise ValueError("risposta incompleta")
