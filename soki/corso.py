"""Il PDF aperto nel browser: quale file, a che pagina, e quali altre pagine del corso c'entrano. Tutto in locale."""
import ctypes
import hashlib
import math
import re
import threading
import time
import unicodedata
from collections import Counter
from itertools import zip_longest
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import url2pathname

import pypdfium2
import pypdfium2.raw as pdfium

from . import memoria
from .windows import png

LIBRERIE = "C:/Windows/Microsoft.NET/Framework64/v4.0.30319/WPF"
LATO = 1500  # pixel del lato lungo quando una pagina diventa immagine
VICINI = 30  # oltre questo numero di PDF la cartella di quello aperto non è quella di un corso
MASSIMO = 500  # PDF della cartella scelta
POCO = 60  # caratteri: una pagina con meno testo è una scansione, una figura o un titolo
GENERICHE = {"downloads", "download", "desktop", "documents", "documenti", "onedrive", "temp", "tmp"}
COMUNI = set("""alla alle allo anche come con cosa cui dal dalla dalle dei del della delle dello dove due era essere fare gli hanno
nel nella nelle non ogni per perche piu puo quale quali quando quella quello questa questo qui sia sono sua sul sulla suo tra
una uno viene dice dire dove parla parlato significa spiega spiegami spiegato trova trovo vuol the and for with that this from are
al co da de di ed es ha ho il io la le lo ma mi ne od ok re se si su ti tu un vi as at be by do he if in is it me my no of on or so to us we ad an ci
che chi slide pagina idea concetto principale quell dell nell all sull dall quand quando quanto quanti quanta quindi allora invece ancora sempre solo proprio insieme rispetto dopo prima molto
tanto tanti troppo meno essere stato stata sono volta volte esempio differenza formula formule pezzo mio mia miei tuo tua scelgo scegliere serve servono
usa usano usare usato succede fanno fatto faccio puoi puo potrei posso devo deve dovrei dammi ricordo capito capisco arriva significano vuole vogliono
what how why when where which who does did can could should would will explain tell show about between difference example using use used into than then
there their they you your have has not but was were been its these those give mean means work works question answer page""".split())
LIBRO = 300  # pagine: un PDF più lungo è un libro, e non deve prendere il posto delle slide
PROVE = re.compile(r"domand|(?<![a-z])oral[ei](?![a-z])|esami|appell")  # raccolte di domande ed esami: hanno le parole giuste ma non le spiegazioni
CHIEDE_PROVE = re.compile(r"esam|eserciz|domand|appell|orale|compit|prova", re.I)
GRECO = dict(zip("αβγδεζηθικλμνξοπρστυφχψω", "alfa beta gamma delta epsilon zeta eta theta iota kappa lambda mu nu xi omicron pi rho sigma tau upsilon phi chi psi omega".split()))
GRECO |= {"\u00b5": "mu", "ς": "sigma", "ϕ": "phi", "ϵ": "epsilon", "ϑ": "theta", "⋆": "star", "∞": "infinito"}
GRAFIE = {"alpha": "alfa", "fi": "phi", "teta": "theta"}
_pdfium = threading.Lock()  # pdfium non si può usare da due thread insieme


# --- browser ---

def percorso(indirizzo):
    """Il file PDF di un indirizzo file:///, oppure None (pagine web, PDF in rete, altri file)."""
    parti = urlsplit(indirizzo)
    if parti.scheme != "file" or not parti.path.lower().endswith(".pdf"):
        return None
    return Path(url2pathname(("//" + parti.netloc if parti.netloc else "") + parti.path))


def posizione(accanto):
    """Se un PDF ha una numerazione sua, Firefox nel campo della pagina mette quella e accanto la posizione: "(20 di 42)" è "20"."""
    numeri = re.findall(r"\d+", accanto) if accanto.startswith("(") else []
    return min(numeri, key=int) if len(numeri) == 2 else None


def pdf_aperto(finestra, attesa=2.0):
    """(file, pagina) del PDF nella scheda in vista, letti dalla finestra del browser. None se non è un PDF del computer.
    Funziona con Firefox e con i browser della famiglia di Chrome: Edge e, non provati, Brave, Opera, Vivaldi."""
    import sys

    import clr
    if LIBRERIE not in sys.path:
        sys.path.append(LIBRERIE)
    clr.AddReference("UIAutomationClient")
    clr.AddReference("UIAutomationTypes")
    from System import IntPtr
    from System.Windows.Automation import AutomationElement as E, ControlType, PropertyCondition, PropertyConditionFlags, TreeScope, TreeWalker, ValuePattern

    def cerca(condizione):
        return radice.FindAll(TreeScope.Descendants, condizione)

    def chiamati(nome):
        return cerca(PropertyCondition(E.AutomationIdProperty, nome, PropertyConditionFlags.IgnoreCase))  # Edge scrive "pageselector"

    def valori(elementi):
        return [t.GetCurrentPattern(ValuePattern.Pattern).Current.Value for t in elementi]
    fine = time.time() + attesa
    while True:  # la prima volta il browser impiega un attimo a descrivere la pagina
        try:
            radice = E.FromHandle(IntPtr(finestra))
            classe = radice.Current.ClassName
            if classe.startswith("Chrome_WidgetWin"):
                indirizzi, numeri = valori(chiamati("RootWebArea")), valori(chiamati("pageSelector"))
            elif classe == "MozillaWindowClass":
                # Firefox descrive anche le schede dietro: contano solo gli elementi in vista
                documenti, campi = ([e for e in trovati if not e.Current.IsOffscreen] for trovati in (
                    cerca(PropertyCondition(E.ControlTypeProperty, ControlType.Document)), chiamati("pageNumber")))
                indirizzi = valori(documenti)
                numeri = [posizione(vicino.Current.Name) for vicino in map(TreeWalker.ControlViewWalker.GetNextSibling, campi) if vicino]
                numeri = [n for n in numeri if n] or valori(campi)
            else:
                return None
            indirizzi = [v for v in indirizzi if v]
            file = next(filter(None, map(percorso, indirizzi)), None)
            pagina = next((int(v) for v in numeri if v.strip().isdigit()), None)
            if file and pagina and file.is_file():
                return file, pagina
            if indirizzi and not file:
                return None
        except Exception:  # la finestra cambia mentre la si legge: si riprova
            pass
        if time.time() > fine:
            return None
        time.sleep(0.15)


# --- testo e ricerca ---

def pulisci(testo):
    """Il testo dei PDF fatti con LaTeX ha gli accenti staccati: "propriet`a" diventa "proprietà"."""
    segni = {"`": "\u0300", "´": "\u0301"}
    testo = re.sub(r"([`´]) ?([aeiouAEIOU])", lambda m: unicodedata.normalize("NFC", m[2] + segni[m[1]]), testo)
    return re.sub(r"\s*\n\s*", "\n", testo.replace("\ufffe", "")).strip()


def parole(testo):
    """Le parole che contano per cercare. "τ" e "tau" sono la stessa, come "ωc" e "wc": sulla tastiera le lettere greche non ci sono."""
    testo = re.sub(r"\bcos['’]", " ", testo.lower())  # "cos'è" non è un coseno
    testo = "".join(f" {GRECO[c]} " if c in GRECO else c for c in testo)
    piano = "".join(c for c in unicodedata.normalize("NFD", testo) if not unicodedata.combining(c))
    piano = re.sub(r"\bj?w(c|n|pi)?\b", lambda m: f" omega {m[1] or ''}", piano)
    piano = re.sub(r"\b(mu|tau|omega|alfa|phi|xi)([a-z]|star)\b", r" \1 ", piano)  # "mud" è μ con un pedice
    trovate = [GRAFIE.get(p, p) for p in re.findall(r"[a-z]{2,}", piano) if p not in COMUNI]
    # autovalore e autovalori sono la stessa parola, come procedure e procedures
    return [re.sub(r"(?<=[^s])s$", "", p).rstrip("aeiou") if len(p) > 4 else p for p in trovate]


class Pagina:
    def __init__(self, documento, numero, testo):
        self.documento, self.numero, self.testo = documento, numero, pulisci(testo)
        self.superata = False  # le slide che si compongono a passi: conta solo l'ultima
        self.leggila(None)

    def leggila(self, letto):
        """`letto` è ciò che il modello ha trascritto dall'immagine ("" se la pagina è bianca), None se non l'ha ancora guardata.
        `testo` resta quello del PDF: è da lì che si riconosce la pagina."""
        self.letto, self.contenuto = letto, letto or self.testo
        self.conta = Counter(parole(self.contenuto))
        self.lunga = sum(self.conta.values())

    @property
    def muta(self):
        """Vero se il testo del PDF non basta e il modello non l'ha ancora trascritta."""
        return self.letto is None and len(self.testo) < POCO


class Documento:
    """Un PDF letto. `nome` lo distingue da quelli degli altri corsi, `materia` è il corso a cui appartiene."""

    def __init__(self, file, nome, materia):
        self.file, self.nome, self.materia = file, nome, materia
        self.pagine = [Pagina(self, i, t) for i, t in enumerate(leggi(file), 1)]
        self.impronta = None  # serve solo se ci sono pagine da trascrivere
        mute = [p for p in self.pagine if p.muta]
        if mute:
            self.impronta = hashlib.sha256(file.read_bytes()).hexdigest()[:24]
            lette = memoria.lette(self.impronta)
            for p in mute:
                p.leggila(lette.get(str(p.numero)))
        self.confronta()

    def confronta(self):
        for a, b in zip(self.pagine, self.pagine[1:]):
            a.superata = contenuta(a, b)


def contenuta(prima, dopo):
    """Vero se `dopo` ripete quasi tutto `prima`: è la stessa slide con qualcosa in più."""
    return prima.lunga > 0 and sum((prima.conta & dopo.conta).values()) >= 0.9 * prima.lunga


def senza_piede(documento):
    """Il testo delle pagine senza la riga ripetuta in fondo: il suo numero non è quello del PDF e il modello lo citerebbe."""
    def ultima(p):
        return re.sub(r"\d+", "#", p.contenuto.rsplit("\n", 1)[-1])
    pagine = [p for p in documento.pagine if p.contenuto]
    ripetute = {r for r, n in Counter(map(ultima, pagine)).items() if n >= max(3, len(pagine) / 2)}
    return {p.numero: p.contenuto.rpartition("\n")[0] if ultima(p) in ripetute else p.contenuto for p in pagine}


def dedicata(file):
    """Vero se la cartella del PDF sembra quella di un corso, e non Download, Desktop o simili."""
    return file.parent.name.lower() not in GENERICHE and file.parent != Path.home() and file.parent.parent != file.parent


def _data(file):
    s = file.stat()
    return s.st_mtime, s.st_size


class Archivio:
    """Tutti i PDF in cui cercare: la cartella scelta, con una sottocartella per corso, e il PDF aperto con i suoi vicini."""

    def __init__(self, cartella=None):
        self.cartella = cartella
        self.letti, self.illeggibili, self.tagliata = {}, [], False
        self.documenti, self.peso, self.media = [], {}, 1
        self.blocco = threading.Lock()

    def elenco(self):
        """(file, nome, materia) dei PDF della cartella. La materia è la prima sottocartella."""
        if not self.cartella or not self.cartella.is_dir():
            return []
        trovati = []
        for dove, cartelle, nomi in self.cartella.walk():
            cartelle.sort()
            for n in sorted(nomi):
                if n.lower().endswith(".pdf"):
                    relativo = (dove / n).relative_to(self.cartella)
                    trovati.append((dove / n, relativo.as_posix(), relativo.parts[0] if len(relativo.parts) > 1 else self.cartella.name))
            if len(trovati) > MASSIMO:
                break
        self.tagliata = len(trovati) > MASSIMO
        return trovati[:MASSIMO]

    def aggiorna(self, aperto=None, avvisa=lambda testo: None):
        """Rilegge solo ciò che è cambiato. Restituisce il documento aperto, o None se non ce n'è uno."""
        with self.blocco:
            elenco = self.elenco()
            if aperto and aperto not in [f for f, _, _ in elenco]:
                fuori = f"fuori:{aperto.parent}"
                elenco.append((aperto, aperto.name, fuori))
                if dedicata(aperto):
                    vicini = [f for f in sorted(aperto.parent.glob("*.pdf")) if f != aperto]
                    noti = {f for f, _, _ in elenco}
                    elenco += [(f, f.name, fuori) for f in vicini if f not in noti] if len(vicini) < VICINI else []
            nuovi, illeggibili, da_leggere = {}, [], 0
            for file, nome, materia in elenco:
                try:
                    data = _data(file)
                    vecchio = self.letti.get(file)
                    if vecchio and vecchio[0] == data and (vecchio[1].nome, vecchio[1].materia) == (nome, materia):
                        nuovi[file] = vecchio
                        continue
                    da_leggere += 1
                    if da_leggere % 10 == 1:
                        avvisa("Leggo i PDF…")
                    nuovi[file] = data, Documento(file, nome, materia)
                except Exception:  # protetto, rovinato o ancora in copia: si riprova la volta dopo
                    if file == aperto:
                        raise
                    illeggibili.append(nome)
            self.illeggibili = illeggibili
            if da_leggere or nuovi.keys() != self.letti.keys():
                self.letti = nuovi
                self.documenti = [d for _, d in nuovi.values()]
                self._pesa()
            if not aperto:
                return None
            qui = nuovi[aperto][1]
            if qui.materia.startswith("fuori:"):  # una copia, per esempio in Download, di un PDF della cartella: vale quella
                qui = next((d for d in self.documenti if d is not qui and d.file.name == aperto.name
                            and [p.testo for p in d.pagine] == [p.testo for p in qui.pagine]), qui)
            return qui

    def _pesa(self):
        """Quanto è rara ogni parola: una rara dice di più."""
        pagine = [p for d in self.documenti for p in d.pagine]
        presenze = Counter(p for pagina in pagine for p in pagina.conta)
        self.peso = {p: math.log(1 + (len(pagine) - n + 0.5) / (n + 0.5)) for p, n in presenze.items()}
        self.media = max(1, sum(p.lunga for p in pagine) / max(1, len(pagine)))

    def registra(self, pagina, letto):
        """Una pagina senza testo è stata trascritta: da adesso si trova."""
        with self.blocco:
            pagina.leggila(letto)
            pagina.documento.confronta()
            self._pesa()

    def riassunto(self):
        """Che cosa c'è nella cartella, in una frase."""
        conta = Counter(d.materia for d in self.documenti if not d.materia.startswith("fuori:"))
        frase = ", ".join(f"{m}: {n} PDF" for m, n in conta.items()) or "nessun PDF: aggiungine quando vuoi"
        mute = sum(p.muta for d in self.documenti for p in d.pagine)
        if self.tagliata:
            frase += f". Uso solo i primi {MASSIMO}"
        if mute:
            frase += f". {mute} pagine senza testo: le leggo quando non mi chiedi niente" if mute > 1 else ". Una pagina senza testo: la leggo quando non mi chiedi niente"
        if self.illeggibili:
            frase += f". Non leggibili: {', '.join(self.illeggibili[:3])}" + (" e altri" if len(self.illeggibili) > 3 else "")
        return frase + "."

    def _punti(self, pagina, cercate):
        return sum(forza * self.peso.get(p, 0) * n * 2.2 / (n + 1.2 * (0.25 + 0.75 * pagina.lunga / self.media))
                   for p, forza in cercate.items() if (n := pagina.conta.get(p)))

    def _copre(self, pagina, chieste):
        """Quanta parte della domanda si ritrova nella pagina, da 0 a 1. Le parole mai viste contano la metà delle più rare."""
        ignota = max(self.peso.values(), default=1) / 2
        totale = sum(self.peso.get(p, ignota) for p in chieste)
        return sum(self.peso.get(p, 0) for p in chieste if p in pagina.conta) / totale if totale else 0

    def collegate(self, qui=None, domanda="", quante=5, termini=()):
        """Le pagine utili a una domanda. Con una pagina aperta: quelle intorno, le più vicine del corso (due posti sono per i libri) e,
        solo se rispondono meglio, quelle di altri corsi. Senza, le migliori di tutto l'archivio.
        `termini` sono i nomi tecnici di ciò che si chiede: le pagine che trovano si alternano a quelle della domanda."""
        if termini:
            trovate = self.collegate(qui, " ".join([domanda, *termini] if qui else termini), quante), self.collegate(qui, domanda, quante)
            return list(dict.fromkeys(p for coppia in zip_longest(*trovate) for p in coppia if p))
        chieste = Counter(set(parole(domanda)))
        visti, utili = {qui.contenuto} if qui else set(), []
        for p in (p for d in self.documenti for p in d.pagine):
            if p.superata or not p.lunga or p is qui or p.contenuto in visti:
                continue  # lo stesso PDF in due cartelle non deve occupare due posti
            if qui and p.documento is qui.documento and (contenuta(p, qui) or contenuta(qui, p)):
                continue
            if qui and p.documento is not qui.documento and PROVE.search(p.documento.nome.lower()) and not CHIEDE_PROVE.search(domanda):
                continue
            visti.add(p.contenuto)
            utili.append(p)

        def migliori(pagine, cercate, quante):
            return [p for p in sorted(pagine, key=lambda p: self._punti(p, cercate), reverse=True)[:quante] if self._punti(p, cercate) > 0]
        if not qui:
            return migliori([p for p in utili if self._copre(p, chieste) >= 0.5], chieste, quante)
        stesso = [p for p in utili if p.documento is qui.documento]
        intorno = [p for p in stesso if p.numero < qui.numero][-2:] + [p for p in stesso if p.numero > qui.numero][:1]
        del_corso = [p for p in utili if p.documento.materia == qui.documento.materia]
        cercate = chieste or Counter(set(qui.conta))
        libero = [p for p in del_corso if p not in intorno]
        scelte = migliori([p for p in libero if len(p.documento.pagine) <= LIBRO], cercate, quante)
        libri = migliori([p for p in libero if len(p.documento.pagine) > LIBRO], cercate, 2)
        if not chieste:
            return intorno + scelte + libri
        soglia = max((self._punti(p, chieste) for p in [qui, *del_corso]), default=0)
        altrove = [p for p in utili if p.documento.materia != qui.documento.materia
                   and self._punti(p, chieste) > soglia and self._copre(p, chieste) >= 0.6]
        fuori = qui.documento.materia.startswith("fuori:")
        return scelte[:3] + migliori(altrove, chieste, 5 if fuori else 2) + scelte[3:] + libri + intorno


def segno(codice):
    """Il carattere che sta al posto `codice` nell'ordine in cui i font di Windows tengono i loro disegni."""
    return chr(codice + 29) if codice < 98 else bytes([codice + 30]).decode("mac_roman").replace("‘", "’") if codice < 226 else ""


def cifrato(testo):
    """Vero se il testo di un font è fatto di posizioni invece che di lettere: ")RQGDPHQWL" sta per "Fondamenti"."""
    codici = [ord(c) for c in testo if ord(c) < 256]
    lettere = [c.lower() for c in map(segno, codici) if c.isalpha()]
    return (sum(c.islower() for c in testo) <= 0.3 * len(testo) and len(set(lettere)) > 2  # i simboli grandi, come le sommatorie, sono pochi e uguali
            and len(lettere) >= 0.6 * sum(c > 3 for c in codici) and sum(c in "aeiouàèéìòù" for c in lettere) >= 0.25 * len(lettere))


def testi(pagine):
    """Il testo di alcune pagine. Certi PDF non dicono a che lettera corrisponde ogni segno di un font: a schermo si vedono bene, ma il
    testo esce spostato, con i caratteri di controllo al posto degli spazi. Qui torna leggibile."""
    pagine = [p.get_textpage() for p in pagine]
    grezzi = [p.get_text_range() for p in pagine]
    if not any(re.search(r"[\x03-\x08\x0b\x0c\x0e-\x1f]", t) for t in grezzi):
        return grezzi
    segnati, font, nome = [], {}, ctypes.create_string_buffer(200)
    for p in pagine:
        segni = []
        for i in range(p.count_chars()):
            c, suo = chr(pdfium.FPDFText_GetUnicode(p.raw, i)), None
            if pdfium.FPDFText_HasUnicodeMapError(p.raw, i) == 1:
                pdfium.FPDFText_GetFontInfo(p.raw, i, nome, 200, ctypes.c_int())
                suo = nome.value
                font[suo] = font.get(suo, "") + c
            segni.append((c, suo))
        segnati.append(segni)
    da_spostare = {n for n, t in font.items() if cifrato(t) and not re.search(rb"EX\d|MSAM|MSBM", n)}  # quelli sono i simboli grandi di LaTeX
    return ["".join(segno(ord(c)) if suo in da_spostare else c for c, suo in segni) for segni in segnati] if da_spostare else grezzi


def leggi(file):
    with _pdfium:
        documento = pypdfium2.PdfDocument(file)
        try:
            return testi(documento)
        finally:
            documento.close()


def testo_pagina(file, numero):
    with _pdfium:
        documento = pypdfium2.PdfDocument(file)
        try:
            return pulisci(testi([documento[numero - 1]])[0])
        finally:
            documento.close()


def immagine(file, numero, lato=LATO):
    """PNG nitido di una pagina."""
    with _pdfium:
        documento = pypdfium2.PdfDocument(file)
        try:
            pagina = documento[numero - 1]
            b = pagina.render(scale=lato / max(pagina.get_size()), prefer_bgrx=True)
            return png(b.width, b.height, bytes(b.buffer))
        finally:
            documento.close()


def materiale(pagine, documenti, massimo):
    """Il testo da dare al modello, entro `massimo` caratteri, e le sigle delle pagine che ci sono entrate.

    `documenti` sono i nomi già usati nella conversazione: il primo è quello aperto (anche vuoto) e si cita "p. 12", gli
    altri con una lettera, "B p. 3". Quelli nuovi vengono aggiunti."""
    blocchi, sigle, lungo = [], [], 0
    for p in pagine:
        d = p.documento
        nuovo = d.nome not in documenti
        posto = len(documenti) if nuovo else documenti.index(d.nome)
        if posto > 25:
            continue
        sigla = (f"{chr(65 + posto)} " if posto else "") + f"p. {p.numero}"
        blocco = f"[{sigla}]" + (f" (dal file {d.nome})" if posto else "") + (" (letta da un'immagine: può avere errori)" if p.letto else "") + f"\n{p.contenuto[:1800]}"
        if lungo + len(blocco) > massimo:
            continue
        if nuovo:
            documenti.append(d.nome)
        blocchi.append(blocco)
        sigle.append(sigla)
        lungo += len(blocco)
    return "\n\n".join(blocchi), sigle
