"""Soki, compagno di studio. Il modello si sceglie in config.json.

Ctrl+Alt+S  pannello accanto alle slide
Ctrl+Alt+P  spiegami questo pezzo di slide
Ctrl+Alt+Q  cattura una zona qualsiasi dello schermo, in una finestra a parte
"""
import ctypes
import json
import os
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path

import webview

from . import config, mappa, ripasso
from .config import RADICE
from .dialogo import COPIA, RISPIEGA, TRADUCI, Dialogo, immagine_url
from .motore import SISTEMA, Motore
from .orale import Orale
from .riassunto import Riassunti
from .scansioni import Lettore
from .spiego import Spiego
from .studio import LARGO, SPAZIO, PEZZO, PRONTE as PRONTE_STUDIO, SISTEMA as SISTEMA_STUDIO, Studio
from .traccia import Traccia
from .windows import (TastiRapidi, accanto, area_di_lavoro, cattura, coordinate_vere, finestra_attiva, in_primo_piano, inizio_pagina,
                      negli_appunti, scala, sistema_finestra)

WEB = Path(__file__).parent / "web"
PAGINA, ICONA = str(WEB / "pagina.html"), str(WEB / "icona.ico")
FONDO = "#181818"
PRONTE = (("Spiega", "Spiegami che cosa si vede e che cosa significa."),
          ("Che errore è?", "Che problema o errore si vede? Dimmi la causa più probabile e che cosa fare, passo per passo."),
          (TRADUCI, "Traduci in italiano tutto il testo che si vede."),
          (COPIA, "Trascrivi esattamente tutto il testo che si vede, senza commenti."))
MINIMO = 12  # pixel: sotto è un clic per sbaglio


def unisci(eventi):
    """Accorpa i pezzi di testo consecutivi, così la pagina si ridisegna poche volte."""
    uniti = []
    for nome, dato in eventi:
        if nome == "pezzo" and uniti and uniti[-1][0] == "pezzo":
            uniti[-1][1] += dato
        else:
            uniti.append([nome, dato])
    return uniti


class Ponte:
    """Le sole funzioni che la pagina può chiamare. I nomi con _ non sono visibili alla pagina."""

    def __init__(self, app, finestra):
        self._app, self._finestra = app, finestra

    def configura(self):
        try:
            spegnibile = not config.leggi().get("indirizzo")
        except config.ConfigErrata:  # il motivo si dice alla prima domanda
            spegnibile = True
        return {"tipo": self._finestra.tipo, "pronte": list(self._finestra.dialogo.pronte), "pezzo": PEZZO, "rispiega": RISPIEGA, "spegnibile": spegnibile}

    def pronta(self):
        self._finestra.caricata.set()

    def chiedi(self, testo, pulsante, meglio, pezzo=False, citazione="", citata=""):
        """Con `pezzo` la domanda riguarda l'ultimo pezzo di slide scelto, che la pagina mostra allegato; `citazione` è il pezzo evidenziato della risposta `citata`."""
        return self._finestra.dialogo.chiedi(str(testo), bool(pulsante), bool(meglio), self._app.pezzo if pezzo else None, str(citazione)[:3000], citata=str(citata))

    def ferma(self):
        self._finestra.dialogo.ferma.set()

    def copia(self, testo):
        negli_appunti(str(testo))
        self._finestra.invia("stato", "LaTeX copiato negli appunti.")

    def pagina(self, nome, numero):
        return self._app.studio.pagina(str(nome), int(numero))

    def apri(self, nome, pagina):
        self._app.lavori.put(lambda: self._app.studio.apri_pdf(str(nome), int(pagina) if pagina else None))

    def cattura(self):
        self._app.lavori.put(self._app.scegli)

    def ritaglia(self, testo, meglio):
        self._app.lavori.put(lambda: self._app.ritaglia(str(testo), bool(meglio)))

    def salva(self, codice):
        self._app.lavori.put(lambda: self._app.studio.salva(str(codice)))

    def giudica(self, codice, sapevo):
        self._app.lavori.put(lambda: self._app.studio.giudica(str(codice), bool(sapevo)))

    def ripasso(self):
        """Le schede di oggi. Dal nome del file si toglie il percorso: alla pagina basta quello."""
        return [{**s, "file": Path(s["file"]).stem if s["file"] else None} for s in ripasso.da_fare()]

    def slide_ripasso(self, codice):
        return self._app.studio.slide_ripasso(str(codice))

    def esito_ripasso(self, codice, sapevo):
        """`sapevo` è None per togliere la scheda."""
        giorni = ripasso.togli(str(codice)) if sapevo is None else ripasso.esito(str(codice), bool(sapevo))
        self._app.studio.conta_ripasso()
        return giorni

    def appunti(self):
        self._app.lavori.put(self._app.studio.apri_appunti)

    def mostra(self):
        self._app.lavori.put(lambda: self._app.studio.mostra(self._app.pannello.dialogo))

    def albero(self):
        return self._app.studio.albero()

    def cartella(self):
        self._app.lavori.put(self._app.scegli_cartella)

    def ricomincia(self):
        if self._finestra is self._app.pannello:  # la memoria è delle slide, non delle catture
            self._app.lavori.put(lambda: self._app.studio.ricomincia(self._finestra.dialogo))

    def spegni(self):
        self._app.spegni()

    # --- mappa del corso ---

    def mappa(self, corso=None):
        d = self._app.studio.mappa(str(corso) if corso else None)
        return d and {**d, "creo": self._app.traccia.stato}

    def mappa_crea(self, corso):
        self._app.letta = None  # il modello metterà da parte la slide: va riletta
        return self._app.traccia.comincia(str(corso))

    def mappa_annulla(self):
        self._app.traccia.annulla()

    def mappa_qui(self):
        return self._app.studio.qui()

    def mappa_salva(self, corso, argomenti, fuori):
        return mappa.salva(str(corso), argomenti, fuori)

    def mappa_includi(self, corso, nome):
        mappa.includi(str(corso), str(nome))
        return self.mappa(corso)

    def mappa_dimentica(self, corso, nome):
        mappa.dimentica(str(corso), str(nome))
        return self.mappa(corso)

    # --- riassunti ---

    def riassunti(self, corso=None):
        return self._app.riassunti.elenco(str(corso) if corso else None)

    def riassunto(self, nome):
        return self._app.riassunti.apri(str(nome))

    def riassunto_scrivi(self, nome):
        self._app.letta = None  # il modello metterà da parte la slide: va riletta
        return self._app.riassunti.comincia(str(nome))

    def riassunto_annulla(self):
        self._app.riassunti.annulla()

    def riassunto_browser(self, nome, breve):
        self._app.lavori.put(lambda: self._app.apri_riassunto(str(nome), bool(breve)))

    # --- lo spiego io ---

    def spiego(self, corso=None):
        return self._app.spiego.elenco(str(corso) if corso else None)

    def spiego_apri(self, corso, codice):
        return self._app.spiego.apri(str(corso), str(codice))

    def spiego_confronta(self, corso, codice, testo):
        self._app.letta = None  # il modello metterà da parte la slide: va riletta
        return self._app.spiego.confronta(str(corso), str(codice), str(testo)[:8000])

    def spiego_annulla(self):
        self._app.spiego.annulla()

    def spiego_decide(self, corso, codice, quale, detto):
        return self._app.spiego.decide(str(corso), str(codice), int(quale), bool(detto))

    def spiego_ripassa(self, corso, codice, si):
        return self._app.spiego.ripassa(str(corso), str(codice), bool(si))

    # --- orale ---

    def orale(self, corso=None):
        return self._app.apri_orale(str(corso) if corso else None)

    def orale_leggi(self):
        self._app.orale.leggi()

    def orale_comincia(self, argomento):
        self._app.orale.comincia(str(argomento) if argomento else None)

    def orale_rispondi(self, testo):
        return self._app.orale.rispondi(str(testo)[:6000])

    def orale_non_so(self):
        return self._app.orale.non_so()

    def orale_indizio(self):
        self._app.orale.indizio()

    def orale_riprova(self):
        self._app.orale.riprova()

    def orale_decide(self, codice, bene):
        self._app.orale.decide(str(codice), bool(bene))

    def orale_termina(self):
        self._app.letta = None  # il modello ha messo da parte la slide: va riletta
        self._app.orale.termina()


class Finestra:
    def __init__(self, app, tipo, titolo, **opzioni):
        self.tipo, self.titolo, self.caricata, self.dialogo = tipo, titolo, threading.Event(), None
        self.eventi, self.web = queue.Queue(), webview.create_window(
            titolo, PAGINA, js_api=Ponte(app, self), background_color=FONDO, text_select=True, **opzioni)
        threading.Thread(target=self._consegna, daemon=True).start()

    def invia(self, nome, dato=None):
        self.eventi.put((nome, dato))

    def _consegna(self):
        self.caricata.wait()
        while True:
            pronti = [self.eventi.get()]
            time.sleep(0.05)
            while not self.eventi.empty():
                pronti.append(self.eventi.get())
            try:
                self.web.evaluate_js(f"ricevi({json.dumps(unisci(pronti))})")
            except Exception:  # finestra in chiusura
                return

    @property
    def maniglia(self):
        return self.web.native.Handle.ToInt64()


class App:
    def __init__(self):
        coordinate_vere()
        self.uscendo, self.pezzo, self.letta = False, None, None  # letta: la pagina che il modello ha già in mente
        self.lavori = queue.Queue()  # i tasti rapidi lasciano qui le azioni, eseguite una alla volta
        self.pannello = Finestra(self, "studio", "Soki", width=LARGO, height=900, min_size=(400, 420), on_top=True)
        self.ritaglio = Finestra(self, "cattura", "Soki - Cattura", width=660, height=700, min_size=(480, 440), hidden=True)
        self.motore = Motore(self.avvisa)
        self.fine, self.seguace = threading.Event(), threading.Thread(target=self._segui, daemon=True)
        self.ritaglio.dialogo = Dialogo(self.motore, self.ritaglio.invia, SISTEMA, PRONTE, self._pronta, negli_appunti)
        self.studio = Studio(self.pannello.invia)
        self.pannello.dialogo = Dialogo(self.motore, self.pannello.invia, SISTEMA_STUDIO, PRONTE_STUDIO,
                                        lambda d: self.studio.guarda(self.pannello.dialogo, d), negli_appunti, self.studio.concluso, self.studio.contati, self._apre, self._riprende,
                                        lambda domanda, ferma: self.studio.cerca(self.motore, self.pannello.dialogo, domanda, ferma))
        self.orale = Orale(self.motore, self.studio, lambda dato: self.pannello.invia("orale", dato))
        self.lettore = Lettore(self.motore, self.studio, self._libero, lambda testo: self.pannello.invia("stato", testo), self._scorda)
        self.traccia = Traccia(self.motore, self.studio, lambda dato: self.pannello.invia("mappa", dato), self.lettore)
        self.riassunti = Riassunti(self.motore, self.studio, lambda dato: self.pannello.invia("riassunto", dato), self.lettore)
        self.spiego = Spiego(self.motore, self.studio, lambda dato: self.pannello.invia("spiego", dato))
        self.pannello.web.events.closed += self.esci
        self.ritaglio.web.events.closing += self._nascondi_cattura

    def avvia(self):
        """Chiamata da pywebview quando le finestre esistono."""
        self.pannello.web.events.shown.wait(10)
        sistema_finestra(self.pannello.maniglia, ICONA)
        self.tasti = TastiRapidi({"Q": lambda: self.lavori.put(self.scegli), "S": lambda: self.lavori.put(self.apri_studio),
                                  "P": lambda: self.lavori.put(self.ritaglia)})
        presi = [f"Ctrl+Alt+{t}" for t in "QSP" if t not in self.tasti.attivi]
        self.avvisa("Apri una slide e chiedi. Ctrl+Alt+S: torna qui. Ctrl+Alt+P: pezzo di slide." if not presi
                    else f"{' e '.join(presi)} già in uso (il programma è forse già aperto): usa i pulsanti.")
        self.seguace.start()
        threading.Thread(target=self.lettore.lavora, args=(self.fine,), daemon=True).start()
        self.lavori.put(self._colloca)
        self.lavori.put(self.studio.conta_ripasso)
        self.lavori.put(self.studio.prepara_cartella)
        threading.Thread(target=self.motore.prepara, args=(SISTEMA_STUDIO,), daemon=True).start()
        while not self.uscendo:
            azione = self.lavori.get()
            try:
                azione()
            except Exception as e:  # un'azione fallita non deve spegnere i tasti rapidi
                self.avvisa(f"Errore imprevisto: {e!r}")

    def _segui(self):
        """Controlla a che pagina si è, leggendo il numero dal browser. Se ci si ferma, la fa leggere al modello in anticipo."""
        prima, lettore = None, None
        while not self.fine.wait(1.5):
            if not self.pannello.dialogo.occupata and not self.orale.attivo:
                try:
                    if self.studio.segui():
                        self.lavori.put(lambda: self.studio.mostra(self.pannello.dialogo))
                    ora = (self.motore.server, self.studio.davanti)  # con il modello riacceso si rilegge
                    if all(ora) and ora == prima and ora != self.letta and not (lettore and lettore.is_alive()) and self._niente_di_fondo():
                        lettore = threading.Thread(target=self._anticipa, args=(ora,), daemon=True)
                        lettore.start()
                    prima = ora
                except Exception:  # PDF chiuso o spostato: si riprova al giro dopo
                    pass

    def _niente_di_fondo(self):
        return not (self.orale.impegnato or self.traccia.impegnato or self.riassunti.impegnato or self.spiego.impegnato or self.lettore.impegnato)

    def _libero(self):
        """Vero se si possono leggere le pagine senza testo senza rallentare nessuno."""
        return not (self.orale.impegnato or self.traccia.impegnato or self.riassunti.impegnato or self.spiego.impegnato or self.pannello.dialogo.occupata or self.ritaglio.dialogo.occupata)

    def _scorda(self):
        self.letta = None  # il modello ha messo da parte la slide: va riletta

    def _anticipa(self, ora):
        try:
            messaggi = self.studio.anticipo(self.pannello.dialogo)
            if messaggi and self.motore.anticipa(messaggi, SISTEMA_STUDIO):
                self.letta = ora
        except Exception:  # è solo un anticipo: se il PDF non si legge, lo dirà la domanda
            self.letta = ora

    def _apre(self, domanda, ferma):
        try:
            return self.studio.apre(self.motore, self.pannello.dialogo, domanda, ferma)
        finally:
            self.letta = None  # per scegliere, il modello ha messo da parte la slide: va riletta

    def _riprende(self, domanda, codice):
        self.letta = None  # la slide davanti può essere un'altra: dopo la risposta va riletta
        return self.studio.continua(self.pannello.dialogo, domanda, codice)

    def avvisa(self, testo):
        """Alla finestra che sta aspettando una risposta; a tutte e due se nessuna aspetta."""
        tutte = (self.ritaglio, self.pannello)
        for f in [f for f in tutte if f.dialogo and f.dialogo.occupata] or tutte:
            f.invia("stato", testo)

    def _pronta(self, _domanda):
        if not self.ritaglio.dialogo.immagine:
            self.ritaglio.invia("stato", "Prima cattura una zona dello schermo: Ctrl+Alt+Q.")
            return None
        return ""

    # --- cattura ---

    def scegli(self):
        if self.ritaglio.dialogo.occupata:
            self.avvisa("Sto ancora rispondendo: premi Ferma prima di una nuova cattura.")
            return
        self.ritaglio.web.hide()
        self.usa(self._zona())

    def _zona(self):
        esito = subprocess.run([sys.executable, "-m", "soki.velo"], cwd=RADICE, capture_output=True, text=True,
                               creationflags=subprocess.CREATE_NO_WINDOW)
        time.sleep(0.15)  # il velo deve sparire davvero, altrimenti finirebbe nella cattura
        return [int(n) for n in esito.stdout.split()]

    def usa(self, zona):
        if len(zona) == 4 and min(zona[2:]) >= MINIMO:
            try:
                self.ritaglio.dialogo.nuova_immagine(cattura(*zona))
            except OSError as e:
                self.ritaglio.invia("stato", str(e))
            else:
                self.ritaglio.invia("anteprima", self.ritaglio.dialogo.immagine)
                self.ritaglio.invia("stato", "Scegli un pulsante o scrivi una domanda.")
        elif zona:
            self.ritaglio.invia("stato", "Rettangolo troppo piccolo: trascina tenendo premuto il mouse.")
        self._mostra(self.ritaglio)

    def _mostra(self, finestra):
        finestra.web.show()
        sistema_finestra(finestra.maniglia, ICONA)
        in_primo_piano(finestra.maniglia)
        finestra.invia("fuoco")

    # --- studio ---

    def _colloca(self):
        """Il pannello a destra nel monitor in uso, alto come la pagina del browser: dai preferiti alla barra delle app.
        Resta scoperta la barra di scorrimento.
        Solo all'avvio: poi resta dove lo mette l'utente."""
        vicina = finestra_attiva() or self.pannello.maniglia
        area, zoom = area_di_lavoro(vicina), scala(vicina)
        sistema_finestra(self.pannello.maniglia, ICONA, accanto(area, inizio_pagina(area, zoom), round(LARGO * zoom), round(SPAZIO * zoom)))

    def apri_studio(self):
        self.studio.aggancia(self.pannello.dialogo.occupata)
        self._mostra(self.pannello)
        if not self.orale.attivo:
            self.studio.mostra(self.pannello.dialogo)

    def apri_orale(self, corso=None):
        if self.pannello.dialogo.occupata:
            self.avvisa("Sto ancora rispondendo: premi prima Ferma.")
            return False
        self.pannello.dialogo.verifica.set()
        self.orale.apri(corso)
        return True

    def apri_riassunto(self, nome, breve):
        pagina = self.riassunti.nel_browser(nome, breve)
        if pagina:
            os.startfile(pagina)

    def scegli_cartella(self):
        ora = self.studio.archivio.cartella
        scelta = self.pannello.web.create_file_dialog(webview.FileDialog.FOLDER, directory=str(ora) if ora and ora.is_dir() else "")
        if scelta:
            self.studio.scegli_cartella(scelta[0])

    def ritaglia(self, testo="", meglio=False):
        """Sceglie un pezzo di slide. Se la domanda è già scritta parte subito; altrimenti il pezzo resta allegato e la si scrive."""
        if self.pannello.dialogo.occupata:
            self.avvisa("Sto ancora rispondendo: premi Ferma prima di scegliere un pezzo.")
            return
        if self.orale.attivo:
            self.avvisa("Sei all'orale: premi prima Termina.")
            return
        if not self.studio.finestra:
            self.apri_studio()
        if not self.studio.finestra:
            return
        zona = self._zona()
        in_primo_piano(self.pannello.maniglia)
        if len(zona) == 4 and min(zona[2:]) >= MINIMO:
            self.pezzo = immagine_url(cattura(*zona))
            if testo.strip():
                self.pannello.dialogo.chiedi(testo, False, meglio, self.pezzo)
            else:
                self.pannello.invia("allega", self.pezzo)
                self.pannello.invia("stato", "Scrivi che cosa vuoi sapere, o premi Invio per fartelo spiegare.")
        elif zona:
            self.pannello.invia("stato", "Rettangolo troppo piccolo: trascina tenendo premuto il mouse.")

    def _nascondi_cattura(self):
        if self.uscendo:
            return True
        self.ritaglio.dialogo.ferma.set()
        threading.Thread(target=self.ritaglio.web.hide, daemon=True).start()
        return False

    # --- fine ---

    def spegni(self):
        if self.ritaglio.dialogo.occupata or self.pannello.dialogo.occupata:
            self.avvisa("Sto rispondendo: premi prima Ferma.")
        elif self.orale.attivo:
            self.avvisa("Sei all'orale: premi prima Termina.")
        else:
            self.pannello.dialogo.verifica.set()
            threading.Thread(target=self.motore.spegni, daemon=True).start()

    def esci(self):
        self.uscendo = True
        self.fine.set()
        self.lettore.ferma.set()
        for f in (self.ritaglio, self.pannello):
            f.dialogo.ferma.set()
            f.dialogo.verifica.set()
        self.motore.chiudi()
        self.lavori.put(lambda: None)
        threading.Thread(target=self.ritaglio.web.destroy, daemon=True).start()


def main():
    try:
        app = App()
        webview.start(app.avvia)
        if app.seguace.is_alive():  # uscire mentre legge dal browser farebbe chiudere male il programma
            app.seguace.join(5)
    except Exception as e:
        ctypes.windll.user32.MessageBoxW(None, repr(e), "Soki", 0x10)
        raise


if __name__ == "__main__":
    main()
