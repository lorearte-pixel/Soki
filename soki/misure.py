"""Prestazioni del modello per un pannello che le mostra, all'indirizzo “pannello” di config.json; se manca non parte niente.

Si mandano solo numeri e nomi scelti qui: mai il testo di domande e risposte, i nomi dei PDF, i messaggi d'errore o la chiave del server.
A spedire è un filo a parte, che ignora gli errori: chi risponde allo studente non aspetta mai il pannello."""
import http.client
import itertools
import json
import math
import threading
import time
from collections import deque
from urllib.parse import urlsplit

VIVO, FERMO = 1, 10  # ogni quanti secondi si manda qualcosa mentre il modello legge o scrive, e quando non fa niente
TIMEOUT = 0.3
IN_ATTESA = 100  # messaggi di fine richiesta da spedire, al massimo


def manda(indirizzo, dati):
    try:
        dove = urlsplit(indirizzo)
        rete = (http.client.HTTPSConnection if dove.scheme == "https" else http.client.HTTPConnection)(dove.netloc, timeout=TIMEOUT)
        try:
            rete.request("POST", dove.path or "/", json.dumps(dati), {"Content-Type": "application/json"})
            rete.getresponse()
        finally:
            rete.close()
    except Exception:  # pannello spento o indirizzo sbagliato: è un di più
        pass


def _numero(valore, cifre=None):
    """None se il server non l'ha detto."""
    if isinstance(valore, bool) or not isinstance(valore, (int, float)):
        return None
    return valore if cifre is None else round(valore, cifre)


def _durata(da, a):
    return None if da is None or a is None else round(max(a - da, 0), 3)


class Richiesta:
    """Una richiesta, da quando la si fa a quando finisce. La scrive solo il filo che legge la risposta; chi spedisce la guarda e basta."""

    def __init__(self, codice, lavoro, fondo, da, avvisa):
        self.codice, self.lavoro, self.fondo, self.avvisa = codice, lavoro, fondo, avvisa
        self.chiesta = time.monotonic() if da is None else da
        self.iniziata = time.time() - (time.monotonic() - self.chiesta)
        self.inviata = self.primo = self.testo = None  # quando è partita, quando è arrivato il primo token e la prima parola visibile
        self.nostro = self.pensa = self.completa = False
        self.tempi, self.avanzo = {}, {}  # "timings" e "prompt_progress" di llama.cpp, gli ultimi arrivati

    @property
    def fase(self):
        if self.inviata is None:
            return "coda"
        if self.testo is not None:
            return "scrittura"
        # un programma esterno può lasciare il ragionamento nel testo: `separa` lo trattiene, ma intanto è già arrivato qualcosa
        return "pensiero" if self.pensa or (self.primo is not None and not self.nostro) else "lettura"

    def parte(self, nostro):
        self.nostro, self.inviata = nostro, time.monotonic()
        self.avvisa()

    def riga(self, dati):
        """Una riga del flusso com'è arrivata. Con un programma esterno valgono solo i tempi misurati qui."""
        if self.nostro:
            self.tempi, self.avanzo = dati.get("timings") or self.tempi, dati.get("prompt_progress") or self.avanzo
            if self.primo is None and self.tempi.get("predicted_n"):
                self.primo = time.monotonic()

    def arrivati(self, flusso):
        """Lascia passare i pezzi appena letti e segna quando arriva il primo."""
        for tipo, pezzo in flusso:
            if self.primo is None:
                self.primo = time.monotonic()
            if tipo == "fine":
                self.completa = True
            elif tipo == "pensiero":
                self._pensa()
            yield tipo, pezzo

    def mostrati(self, flusso):
        """Lascia passare i pezzi come li riceve lo studente, con il ragionamento già separato."""
        for tipo, pezzo in flusso:
            if tipo == "pensiero":
                self._pensa()
            elif tipo == "testo" and self.testo is None and pezzo.strip():
                self.testo = time.monotonic()
                self.avvisa()
            yield tipo, pezzo

    def _pensa(self):
        if not self.pensa:
            self.pensa = True
            self.avvisa()

    def _token(self):
        """In `prompt_progress` "total" e "processed" comprendono i token già in memoria, qui no; "prompt_n" è già senza."""
        t, memoria, totale = self.tempi, _numero(self.avanzo.get("cache")), _numero(self.avanzo.get("total"))
        return {"token_da_leggere": None if memoria is None or totale is None else totale - memoria,
                "token_letti": _numero(t.get("prompt_n")), "token_in_memoria": _numero(t.get("cache_n")), "token_scritti": _numero(t.get("predicted_n"))}

    def _velocita(self, nome):
        return _numero(self.tempi.get(nome), 1) or None  # 0: il server non l'ha ancora misurata

    def in_corso(self):
        return {"id": self.codice, "lavoro": self.lavoro, "fondo": self.fondo, "iniziata": round(self.iniziata, 3), **self._token(),
                "token_s": self._velocita("predicted_per_second")}

    def conclusa(self, esito):
        fine, t = time.monotonic(), self.tempi
        token = self._token()
        del token["token_da_leggere"]
        bozze, accettate = _numero(t.get("draft_n")), _numero(t.get("draft_n_accepted"))
        senza = self.nostro and self.testo is not None and not self.pensa  # ha risposto senza ragionare: di un programma esterno non si può dire
        return {"id": self.codice, "lavoro": self.lavoro, "fondo": self.fondo, "finita": round(time.time(), 3), "esito": esito,
                "coda_s": _durata(self.chiesta, fine if self.inviata is None else self.inviata),
                "lettura_s": _durata(self.inviata, self.testo if senza else self.primo),
                "pensiero_s": 0.0 if senza else _durata(self.primo, fine if self.testo is None else self.testo) if self.pensa else None,
                "scrittura_s": _durata(self.testo, fine), "prima_parola_s": _durata(self.chiesta, self.testo), **token,
                "lettura_token_s": self._velocita("prompt_per_second"), "scrittura_token_s": self._velocita("predicted_per_second"),
                "bozze_accettate": round(accettate / bozze, 3) if bozze and accettate is not None else None}


class Misure:
    def __init__(self):
        self.indirizzo = self.nome = self.contesto = self.ultima = self.filo = None
        self.stato, self.attive = "spento", []  # lo stato del modello quando non c'è niente in corso; le richieste non ancora finite
        self.finite, self.cambiato, self.chiusa = deque(maxlen=IN_ATTESA), False, False
        self.sveglia, self.conta = threading.Condition(), itertools.count(1)

    def configura(self, impostazioni):
        with self.sveglia:
            self.indirizzo, self.nome, self.contesto = impostazioni.get("pannello"), impostazioni["nome"], impostazioni["contesto"]
            if self.indirizzo and not self.filo and not self.chiusa:
                self.filo = threading.Thread(target=self._spedisci, daemon=True)
                self.filo.start()

    def cambia(self, stato):
        with self.sveglia:
            if stato != self.stato:
                self.stato = stato
                self._avvisa()

    def nuova(self, lavoro, fondo=False, da=None):
        with self.sveglia:
            r = Richiesta(next(self.conta), lavoro, fondo, da, self._avvisa)
            self.attive.append(r)
            self._avvisa()
        return r

    def finita(self, r, esito):
        """Una richiesta mai partita e senza errori, per esempio perché non serviva più, non conta."""
        with self.sveglia:
            self.attive.remove(r)
            if r.inviata is not None or esito == "errore":
                self.ultima = r.conclusa(esito)
                if self.indirizzo:
                    self.finite.append(self._foto())
                    self.cambiato = False  # questo messaggio dice già tutto
                    self.sveglia.notify()
                    return
            self._avvisa()

    def chiudi(self):
        with self.sveglia:
            self.chiusa = True
            self._avvisa()

    def _avvisa(self):
        with self.sveglia:
            self.cambiato = True
            self.sveglia.notify()

    def _davanti(self):
        """La richiesta da mostrare: prima quelle che qualcuno aspetta, anche se ancora in coda, poi il lavoro di fondo già partito."""
        return min((r for r in self.attive if r.inviata is not None or not r.fondo), key=lambda r: (r.fondo, r.inviata is None), default=None)

    def _foto(self):
        r = self._davanti()
        return {"v": 1, "modello": self.nome, "stato": r.fase if r and self.stato != "accensione" else self.stato, "contesto_max": self.contesto,
                "richiesta": r.in_corso() if r else None, "ultima": self.ultima}

    def _spedisci(self):
        prima = -math.inf
        while True:
            with self.sveglia:
                while not (self.finite or self.cambiato or self.chiusa):
                    r = self._davanti()
                    resta = prima + (VIVO if r and r.inviata is not None else FERMO) - time.monotonic()
                    if resta <= 0:
                        break
                    self.sveglia.wait(resta)
                if self.chiusa and not (self.finite or self.cambiato):
                    return
                if self.finite:  # una per una: il pannello deve vederle tutte
                    dati = self.finite.popleft()
                else:
                    self.cambiato, dati = False, self._foto()
                dove = self.indirizzo
            prima = time.monotonic()
            if dove:
                manda(dove, dati)
