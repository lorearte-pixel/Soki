"""Ciò che resta: le conversazioni di ogni PDF (in `memoria/`) e gli appunti scelti dall'utente (un file per corso)."""
import base64
import hashlib
import json
import os
import re
import threading
import time
from pathlib import Path

from .config import RADICE

MEMORIA = RADICE / "memoria"
APPUNTI = Path.home() / "Soki"  # non in Documenti: spesso è dentro OneDrive, e qui resta tutto sul PC
WEB = Path(__file__).parent / "web"
_scrive = threading.Lock()  # i conti si salvano mentre può arrivare un'altra risposta
RIMANDO = re.compile(r"\[(?:[A-Z] )?pp?\. ?\d[^\[\]\n]{0,60}\]")


def chiave(nome, testi):
    """Riconosce un PDF dal nome e dalla prima pagina con del testo: anche se cambia cartella o si allunga, senza confondere due
    "lezione1.pdf" di corsi diversi."""
    primo = next((t for t in testi if t), "")
    return "pdf-" + hashlib.sha256(f"{nome.lower()}|{primo}".encode()).hexdigest()[:24]


def impronta(nome, numero, testo):
    """Il nome delle conversazioni di prima, che erano una per pagina."""
    return hashlib.sha256(f"{nome.lower()}|{numero}|{testo}".encode()).hexdigest()[:24]


def leggi_dati(dove, vuoto):
    """Il contenuto di un file JSON, o `vuoto` se manca o è rovinato."""
    try:
        return json.loads(dove.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return vuoto


def salva_dati(dove, dati):
    MEMORIA.mkdir(exist_ok=True)
    nuovo = dove.with_suffix(".tmp")  # prima si scrive a parte: un'interruzione non rovina ciò che c'era
    nuovo.write_text(json.dumps(dati, ensure_ascii=False), encoding="utf-8")
    os.replace(nuovo, dove)


def leggi(chiave):
    return leggi_dati(MEMORIA / f"{chiave}.json", {}).get("voci", [])


def scrivi(chiave, nome, voci):
    with _scrive:
        salva_dati(MEMORIA / f"{chiave}.json", {"file": nome, "voci": voci})


def unisci(chiave, nome, testi):
    """Le conversazioni di prima, una per pagina, entrano in quella del PDF in ordine di tempo. Gli originali vanno in `per-pagina/`."""
    with _scrive:
        vecchie = [(n, f) for n, t in enumerate(testi, 1) if (f := MEMORIA / f"{impronta(nome, n, t)}.json").exists()]
        if not vecchie:
            return
        voci = {v["id"]: v for v in leggi(chiave)}
        for n, f in vecchie:
            for v in leggi_dati(f, {}).get("voci", []):
                voci.setdefault(v["id"], {**v, "pagina": n})
        # l'id è l'ora della domanda, in esadecimale
        salva_dati(MEMORIA / f"{chiave}.json", {"file": nome, "voci": sorted(voci.values(), key=lambda v: int(v["id"], 16))})
        (MEMORIA / "per-pagina").mkdir(exist_ok=True)
        for _, f in vecchie:
            os.replace(f, MEMORIA / "per-pagina" / f.name)


def dimentica(chiave):
    (MEMORIA / f"{chiave}.json").unlink(missing_ok=True)


def lette(impronta):
    """Le pagine di un PDF trascritte dal modello: {"12": testo}. L'impronta è del file, così un PDF cambiato si rilegge."""
    return leggi_dati(MEMORIA / f"lette-{impronta}.json", {}).get("pagine", {})


def aggiungi_letta(impronta, nome, numero, testo):
    with _scrive:
        pagine = {**lette(impronta), str(numero): testo}
        salva_dati(MEMORIA / f"lette-{impronta}.json", {"file": nome, "pagine": pagine})
    return pagine


def impostazioni(**nuove):
    """Legge le impostazioni; con argomenti, le cambia."""
    dove = MEMORIA / "impostazioni.json"
    dati = leggi_dati(dove, {})
    if nuove:
        dati.update(nuove)
        salva_dati(dove, dati)
    return dati


# --- appunti ---

def indirizzo(file, numero):
    return f"{Path(file).as_uri()}#page={numero}"


def collega(testo, fonti, file):
    """I rimandi [p. 12] e [B p. 3] diventano collegamenti alla pagina del PDF. Quelli inventati restano con un "?"."""
    def cambia(trovato):
        lettera, fatti = "", []
        for doc, p, numero in re.findall(r"([A-Z] )?(pp?\. ?)?(\d+)", trovato[0]):
            lettera = doc or ("" if p else lettera)
            sigla = f"{lettera}p. {numero}"
            nome = fonti["documenti"][ord(lettera[0]) - 65 if lettera else 0] if sigla in fonti["sigle"] else None
            if nome not in file:
                fatti.append(f"[{sigla}?]")
            else:
                fatti.append(f"[{Path(nome).stem + ', ' if lettera else ''}p. {numero}]({indirizzo(file[nome], numero)})")
        return ", ".join(fatti)
    return RIMANDO.sub(cambia, testo)


def salva_appunto(corso, voce, titolo, origine=None, file=None):
    """Aggiunge una domanda e la sua risposta in fondo al file del corso. `origine` è (file PDF, pagina)."""
    APPUNTI.mkdir(exist_ok=True)
    righe = [f"## {titolo}", ""]
    data = time.strftime("%d/%m/%Y")
    righe += [f"[{origine[0].name}, p. {origine[1]}]({indirizzo(*origine)}) · {data}" if origine else data, "", f"**{voce['domanda']}**", ""]
    if voce.get("citazione"):
        righe += ["Sul pezzo: " + collega(" ".join(voce["citazione"].split()), voce["fonti"], file or {}), ""]
    if voce.get("ritaglio"):
        immagini = APPUNTI / "immagini"
        immagini.mkdir(exist_ok=True)
        (immagini / f"{voce['id']}.png").write_bytes(base64.b64decode(voce["ritaglio"].split(",", 1)[1]))
        righe += [f"![Ritaglio](immagini/{voce['id']}.png)", ""]
    righe += [collega(voce["risposta"].strip(), voce["fonti"], file or {}), ""]
    for c in voce.get("conti", []):
        if not c["torna"]:
            righe += [f"**Attenzione, un conto non torna.** {c['cosa']}: sopra c'è ${c['scritto']}$, rifacendolo viene ${c['giusto']}$.", ""]
    righe += ["---", ""]
    dove = APPUNTI / f"{corso}.md"
    nuovo = not dove.exists()
    with dove.open("a", encoding="utf-8", newline="\n") as f:
        f.write((f"# {corso}\n\n" if nuovo else "") + "\n".join(righe) + "\n")
    return dove


def pagina_appunti(corso):
    """Gli appunti del corso come pagina da aprire nel browser. None se non ce ne sono."""
    fonte = APPUNTI / f"{corso}.md"
    return pagina_web("Appunti", corso, fonte.read_text(encoding="utf-8-sig")) if fonte.exists() else None


def pagina_web(cosa, titolo, testo):
    """Un testo come pagina da aprire nel browser, con le formule. I collegamenti li deve avere già messi il programma."""
    dati = json.dumps({"titolo": f"{cosa}: {titolo}", "testo": testo}).replace("<", "\\u003c")
    pagina = (WEB / "appunti.html").read_text(encoding="utf-8")
    for segno, valore in (("@WEB@", WEB.as_uri()), ("@BASE@", APPUNTI.as_uri() + "/"), ("@DATI@", dati)):
        pagina = pagina.replace(segno, valore)
    MEMORIA.mkdir(exist_ok=True)
    esce = MEMORIA / f"{cosa.lower()}-{titolo}.html"
    esce.write_text(pagina, encoding="utf-8")
    return esce
