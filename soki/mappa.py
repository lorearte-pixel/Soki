"""La mappa di un corso: argomenti, le loro parti e le slide di ognuna. Ogni slide sta in una parte sola.

Le correzioni dello studente non si perdono: se un PDF cambia nome o acquista slide, le parti lo seguono."""
import hashlib
import re
import threading
from collections import Counter
from difflib import SequenceMatcher
from pathlib import PurePosixPath

from . import memoria
from .orale import e_raccolta

NOME = 80  # caratteri
VUOTA = hashlib.sha256(b"").hexdigest()[:8]
_blocco = threading.Lock()


def _dove(corso):
    return memoria.MEMORIA / f"mappa-{hashlib.sha256(corso.encode()).hexdigest()[:12]}.json"


def pronta(corso):
    return _dove(corso).exists()


def impronte(documento):
    """Una per slide, senza i numeri: aggiungendo una slide cambiano tutti quelli stampati in fondo alle successive."""
    return [hashlib.sha256(re.sub(r"\d+", "", p.testo).encode()).hexdigest()[:8] for p in documento.pagine]


def sigle(nomi):
    """Come chiamare in breve ogni PDF: "6 - OSI.pdf" è "6", "CAT_parte2a_stato.pdf" è "2a". Senza un numero suo, il nome."""
    fatte = {}
    for n in nomi:
        titolo = PurePosixPath(n).name[:-4]
        trovato = re.search(r"(?<!\d)(\d{1,2}[a-z]?)(?![a-z\d])( (?:bis|ter)\b)?", titolo, re.I)
        fatte[n] = trovato[0] if trovato else ""
    quante = Counter(fatte.values())
    return {n: s if s and quante[s] == 1 else PurePosixPath(n).name[:-4][:24] for n, s in fatte.items()}


# --- slide e parti ---

def intervalli(pagine):
    """[(nome, pagina), ...] in ordine diventa [[nome, prima, ultima], ...]."""
    fatti = []
    for nome, p in pagine:
        if fatti and fatti[-1][0] == nome and fatti[-1][2] == p - 1:
            fatti[-1][2] = p
        else:
            fatti.append([nome, p, p])
    return fatti


def _voce(v):
    return {"nome": " ".join(str(v["nome"]).split())[:NOME] or "Senza nome", **({"mio": True} if v.get("mio") else {})}


def ripulita(dati, pagine):
    """Tiene solo slide che esistono, ognuna nella prima parte che la nomina. Una parte senza slide si toglie."""
    prese = set()

    def parti(elenco):
        tenute = []
        for p in elenco:
            sue = []
            for nome, a, b in p["slide"]:
                for n in range(max(1, int(a)), min(int(b), pagine.get(nome, 0)) + 1):
                    if (nome, n) not in prese:
                        prese.add((nome, n))
                        sue.append((nome, n))
            if sue:
                tenute.append({**_voce(p), "slide": intervalli(sue)})
        return tenute
    return {"argomenti": [{**_voce(a), "parti": parti(a["parti"])} for a in dati["argomenti"]], "fuori": parti(dati["fuori"])}


def _tutte(dati):
    return [p for a in dati["argomenti"] for p in a["parti"]] + dati["fuori"]


def _sposta(dati, nome, nuovo, vecchie, nuove):
    """Il PDF `nome` ora si chiama `nuovo` e ha le slide `nuove`: ogni parte tiene le sue, dovunque siano finite."""
    da = {}
    for op, a, b, c, d in SequenceMatcher(None, vecchie, nuove, autojunk=False).get_opcodes():
        if op in ("equal", "replace"):
            da.update({c + i + 1: a + i + 1 for i in range(min(b - a, d - c))})
    parti = _tutte(dati)
    prima = {p: i for i, parte in enumerate(parti) for n, a, b in parte["slide"] if n == nome for p in range(a, b + 1)}
    ora = {p: prima.get(da[p]) for p in da}
    for p in range(1, len(nuove) + 1):  # una slide nuova in mezzo a una parte è di quella parte; altrimenti decide lo studente
        if p not in ora:
            seguente = next((ora[q] for q in range(p + 1, len(nuove) + 1) if q in ora), None)
            ora[p] = ora.get(p - 1) if ora.get(p - 1) == seguente else None
    for i, parte in enumerate(parti):
        sue = intervalli([(nuovo, p) for p in sorted(ora) if ora[p] == i])
        posto = next((k for k, s in enumerate(parte["slide"]) if s[0] == nome), len(parte["slide"]))
        resto = [s for s in parte["slide"] if s[0] != nome]
        parte["slide"] = resto[:posto] + sue + resto[posto:]


# --- file ---

def _simile(a, b):
    """Da 0 a 1. Le slide senza testo sono tutte uguali tra loro: non contano."""
    a, b = ([s for s in x if s != VUOTA] for x in (a, b))
    return SequenceMatcher(None, a, b, autojunk=False).ratio() if a and b else 0


def apri(corso, documenti):
    """La mappa messa d'accordo con i PDF che ci sono adesso. None se il corso non ne ha una."""
    with _blocco:
        dati = memoria.leggi_dati(_dove(corso), None)
        if not dati:
            return None
        prima = repr(dati)
        ci_sono = {d.nome: d for d in documenti if d.materia == corso}
        adesso = {n: impronte(d) for n, d in ci_sono.items()}
        slide, esclusi = dati["slide"], dati["esclusi"]
        for n in [n for n in adesso if n not in slide and n not in esclusi]:
            persi = [v for v in slide if v not in adesso]
            vecchio = max(persi, key=lambda v: _simile(slide[v], adesso[n]), default=None)
            if vecchio and _simile(slide[vecchio], adesso[n]) >= 0.6:
                _sposta(dati, vecchio, n, slide.pop(vecchio), adesso[n])
                slide[n] = adesso[n]
            elif e_raccolta(ci_sono[n]):
                esclusi.append(n)
            else:
                slide[n] = adesso[n]
        for n in slide:
            if n in adesso and slide[n] != adesso[n]:
                _sposta(dati, n, n, slide[n], adesso[n])
                slide[n] = adesso[n]
        dati.update(ripulita(dati, {n: len(v) for n, v in slide.items()}))
        if repr(dati) != prima:
            memoria.salva_dati(_dove(corso), dati)
        brevi = sigle(slide)
        return {"corso": corso, "argomenti": dati["argomenti"], "fuori": dati["fuori"], "esclusi": [n for n in esclusi if n in ci_sono],
                "file": [{"nome": n, "sigla": brevi[n], "quante": len(v), "manca": n not in ci_sono} for n, v in slide.items()]}


def salva(corso, argomenti, fuori):
    """Le correzioni fatte nella pagina. I PDF restano quelli già noti. False se il corso non ha una mappa."""
    with _blocco:
        dati = memoria.leggi_dati(_dove(corso), None)
        if not dati:
            return False
        dati.update(ripulita({"argomenti": argomenti, "fuori": fuori}, {n: len(v) for n, v in dati["slide"].items()}))
        memoria.salva_dati(_dove(corso), dati)
        return True


def crea(corso, documenti, argomenti, fuori, esclusi=()):
    """Una mappa nuova. `documenti` sono quelli del corso."""
    slide = {d.nome: impronte(d) for d in documenti if d.nome not in esclusi}
    with _blocco:
        memoria.salva_dati(_dove(corso), {**ripulita({"argomenti": argomenti, "fuori": fuori}, {n: len(v) for n, v in slide.items()}),
                                          "slide": slide, "esclusi": list(esclusi)})


def includi(corso, nome):
    """Un PDF lasciato fuori entra nella mappa: le sue slide saranno da assegnare."""
    with _blocco:
        dati = memoria.leggi_dati(_dove(corso), None)
        if dati and nome in dati["esclusi"]:
            dati["esclusi"].remove(nome)
            dati["slide"][nome] = []  # le slide le conta `apri`
            memoria.salva_dati(_dove(corso), dati)


def dimentica(corso, nome):
    """Un PDF che non c'è più esce dalla mappa, con le sue parti."""
    with _blocco:
        dati = memoria.leggi_dati(_dove(corso), None)
        if dati and dati["slide"].pop(nome, None) is not None:
            dati.update(ripulita(dati, {n: len(v) for n, v in dati["slide"].items()}))
            memoria.salva_dati(_dove(corso), dati)
