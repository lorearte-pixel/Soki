"""Le domande di "Interrogami" da rivedere, riproposte a distanza di giorni. Decide lo studente se le sapeva, non il modello."""
import json
import os
import threading
from datetime import date, timedelta

from . import memoria

GIORNI = (1, 3, 7, 14, 30)  # ogni volta che la si sa si aspetta di più; dopo l'ultima è imparata
_blocco = threading.Lock()


def _file():
    return memoria.MEMORIA / "ripasso.json"


def leggi():
    try:
        return json.loads(_file().read_text(encoding="utf-8"))
    except FileNotFoundError:
        return []
    except ValueError:  # rovinato: si mette da parte invece di scriverci sopra
        os.replace(_file(), _file().with_suffix(".rovinato"))
        return []


def _scrivi(schede):
    memoria.MEMORIA.mkdir(exist_ok=True)
    nuovo = _file().with_suffix(".tmp")
    nuovo.write_text(json.dumps(schede, ensure_ascii=False), encoding="utf-8")
    os.replace(nuovo, _file())


def _fra(giorni, oggi):
    return ((oggi or date.today()) + timedelta(days=giorni)).isoformat()


def aggiungi(scheda, oggi=None):
    """`scheda` ha almeno un "id". Se c'era già, si riparte da capo."""
    with _blocco:
        _scrivi([s for s in leggi() if s["id"] != scheda["id"]] + [{**scheda, "passo": 0, "quando": _fra(GIORNI[0], oggi)}])


def togli(codice):
    with _blocco:
        _scrivi([s for s in leggi() if s["id"] != codice])


def da_fare(oggi=None):
    """Quelle di oggi e quelle rimaste indietro, dalla più vecchia."""
    return sorted((s for s in leggi() if s["quando"] <= _fra(0, oggi)), key=lambda s: s["quando"])


def esito(codice, sapevo, oggi=None):
    """Sposta avanti la scheda, oppure la fa ripartire da domani. Restituisce tra quanti giorni torna, None se è imparata."""
    with _blocco:
        schede = leggi()
        scheda = next((s for s in schede if s["id"] == codice), None)
        if not scheda:
            return None
        scheda["passo"] = scheda["passo"] + 1 if sapevo else 0
        if scheda["passo"] >= len(GIORNI):
            schede.remove(scheda)
        else:
            scheda["quando"] = _fra(GIORNI[scheda["passo"]], oggi)
        _scrivi(schede)
        return GIORNI[scheda["passo"]] if scheda in schede else None
