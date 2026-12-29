"""Domande e risposte su un'immagine, senza finestre: la parte in comune tra cattura e compagno di studio."""
import base64
import threading
import time

from . import apri, conti
from .motore import Occupato

COPIA = "Copia il testo"  # questa risposta finisce anche negli appunti


def immagine_url(png):
    return "data:image/png;base64," + base64.b64encode(png).decode()


def contenuto(testo, *immagini):
    """Il messaggio per il modello: prima le immagini, poi il testo."""
    immagini = [i for i in immagini if i]
    return [*({"type": "image_url", "image_url": {"url": i}} for i in immagini), {"type": "text", "text": testo}] if immagini else testo


RISPIEGA = "Rispiegami questo pezzo"


def citando(domanda, citazione):
    """La domanda per il modello quando lo studente ha evidenziato un pezzo di una risposta."""
    if not citazione:
        return domanda
    if domanda == RISPIEGA:
        domanda = "Rispiegamelo in un altro modo, con parole più semplici, come a chi lo vede per la prima volta."
    return (f"Ho evidenziato questo pezzo di una tua risposta:\n<pezzo>\n{citazione}\n</pezzo>\n\n{domanda}\n\n"
            "Rispondi solo su quel pezzo, in poche righe e senza i titoli delle parti. Non ripetere il resto della risposta. Se quel pezzo era sbagliato, dillo.")


class Dialogo:
    """`invia(nome, dato)` manda gli eventi alla pagina. `prepara(domanda)` precede ogni domanda: restituisce il materiale
    da aggiungere, anche vuoto, oppure None se non c'è niente da guardare. Per i pulsanti la domanda è vuota.
    `concluso(voce, voci)` riceve ogni domanda con la sua risposta: serve a chi le vuole conservare.
    `contati(id, conti)`, se c'è, riceve i conti rifatti di una risposta: si rifanno dopo, senza far aspettare.
    `riprende(domanda, codice)`, se c'è, prende il posto di `prepara` quando si cita una risposta, quella con quel codice.
    `apre(domanda, ferma)`, se c'è, riceve le richieste di aprire un PDF. Restituisce False se era invece una domanda qualsiasi."""

    def __init__(self, motore, invia, sistema, pronte, prepara, copia, concluso=lambda voce, voci: None, contati=None, apre=None, riprende=None):
        self.contati, self.apre, self.riprende, self.verifica = contati, apre, riprende or (lambda domanda, codice: prepara(domanda)), threading.Event()
        self.motore, self.invia, self.sistema, self.pronte = motore, invia, sistema, dict(pronte)
        self.prepara, self.copia, self.concluso, self.voci = prepara, copia, concluso, []
        self.messaggi, self.immagine, self.pagina, self.occupata, self.ferma = [], None, None, False, threading.Event()
        self.blocco = threading.Lock()

    def conversazione(self, immagine, testo, voci=(), pagina=None):
        """I messaggi prima della prossima domanda. L'immagine sta in un messaggio suo, con ciò che la accompagna: così il modello
        può leggerlo in anticipo, e quando arriva la domanda resta da leggere solo quella. Le domande su una pagina diversa da `pagina` lo dicono."""
        messaggi = [{"role": "user", "content": contenuto(testo, immagine)}, {"role": "assistant", "content": "La vedo."}] if immagine else []
        for v in voci:
            altra = f"(Domanda di prima, su p. {v['pagina']})\n" if v.get("pagina") not in (None, pagina) else ""
            messaggi += [{"role": "user", "content": contenuto(altra + citando(self.pronte.get(v["domanda"], v["domanda"]), v.get("citazione")), v.get("ritaglio"))},
                         {"role": "assistant", "content": v["risposta"]}]
        return messaggi

    def nuova_immagine(self, png, nota=None, voci=(), testo="Ecco l'immagine.", recenti=None, pagina=None):
        """Si riparte da un'immagine nuova, o da nessuna. Con una nota il testo di prima resta leggibile, senza viene tolto.
        `voci` sono le domande già fatte, da cui la conversazione riprende; `recenti` quelle che il modello rilegge, se non sono tutte.
        `pagina` è il numero della pagina nell'immagine, se si conosce. Ripassando le voci di adesso si cambia solo pagina: la chat resta com'è."""
        stessa = voci is self.voci
        self.immagine, self.pagina = immagine_url(png) if png else None, pagina
        self.voci = voci if stessa else list(voci)
        self.messaggi = self.conversazione(self.immagine, testo, self.voci if recenti is None else recenti, pagina)
        if not stessa:
            self.invia("pulisci" if nota is None else "nota", nota)

    def chiedi(self, domanda, pulsante=False, meglio=False, ritaglio=None, citazione="", apribile=True, citata=""):
        """True se la domanda è partita. Con `pulsante` la domanda è il nome di una di quelle pronte.
        `citazione` è il pezzo di una risposta a cui si riferisce, `citata` il codice di quella risposta. Senza `apribile` si risponde anche se sembra una richiesta di aprire un PDF."""
        with self.blocco:
            domanda = domanda.strip()
            if self.occupata or not domanda:
                return False
            if self.apre and apribile and not pulsante and not ritaglio and not citazione and apri.possibile(domanda):
                self.occupata, self.ferma = True, threading.Event()
                self.verifica.set()
                threading.Thread(target=self._apri, args=(domanda, meglio, self.ferma), daemon=True).start()
                return True
            scritta = "" if pulsante else domanda
            materiale = self.riprende(scritta, citata) if citazione else self.prepara(scritta)
            if materiale is None:
                return False
            testo = (materiale + "\n\nDOMANDA\n" if materiale else "") + citando(self.pronte[domanda] if pulsante else domanda, citazione)
            nuovo = contenuto(testo, ritaglio)
            voce = {"id": f"{time.time_ns():x}", "domanda": domanda, "ritaglio": ritaglio, **({"citazione": citazione} if citazione else {}),
                    **({"pagina": self.pagina} if self.pagina else {})}
            self.occupata, self.ferma = True, threading.Event()
            self.verifica.set()  # una domanda nuova ha la precedenza sul controllo dei conti di prima
            self.verifica = threading.Event()
        self.invia("occupata", True)
        self.invia("domanda", {"testo": domanda, "ritaglio": ritaglio, "citazione": citazione, "pagina": self.pagina})
        threading.Thread(target=self._rispondi, daemon=True, args=(
            [*self.messaggi, {"role": "user", "content": nuovo}], "a_fondo" if meglio else "veloce", self.ferma,
            pulsante and domanda == COPIA, voce, self.verifica)).start()
        return True

    def _apri(self, domanda, meglio, ferma):
        self.invia("occupata", True)
        self.invia("stato", "Cerco il PDF…")
        fatto = True
        try:
            fatto = self.apre(domanda, ferma)
        except Occupato as e:
            self.invia("stato", str(e))
        except Exception as e:  # la finestra deve restare usabile
            self.invia("stato", f"Errore imprevisto: {e!r}")
        self.occupata = False
        self.invia("occupata", False)
        if not fatto:
            self.chiedi(domanda, meglio=meglio, apribile=False)

    def _rispondi(self, messaggi, ragionamento, ferma, da_copiare, voce, verifica):
        testo, motivo, errore = "", None, None
        try:
            for tipo, pezzo in self.motore.chiedi(messaggi, ragionamento, ferma, self.sistema):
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
            self.invia("voce", {"id": voce["id"], "ripasso": voce.get("ripasso", False)})
        self.invia("stato", errore or ("Fermato." if ferma.is_set() else "Ha ragionato troppo a lungo senza arrivare alla risposta: riprova." if motivo == "length" and not testo
                                       else "Risposta tagliata: era troppo lunga." if motivo == "length"
                                       else "Testo copiato negli appunti: incollalo con Ctrl+V." if da_copiare
                                       else "Puoi continuare a chiedere."))
        self.occupata = False
        self.invia("occupata", False)
        if self.contati and motivo == "stop" and conti.possibili(testo):
            self._ricontrolla([*messaggi, {"role": "assistant", "content": testo}], voce["id"], verifica)

    def _ricontrolla(self, messaggi, codice, verifica):
        self.invia("conti", {"id": codice, "conti": None})
        fatti = []
        try:
            fatti = conti.rifai(self.motore.verifica(messaggi, verifica, self.sistema))
            if fatti and not verifica.is_set():
                self.contati(codice, fatti)
        except Exception:  # è un di più: se non riesce, la risposta resta com'era
            pass
        self.invia("conti", {"id": codice, "conti": fatti})
