"""La forma delle risposte in JSON che si chiedono al modello."""
import re

TESTO, VERO = {"type": "string"}, {"type": "boolean"}
BREVE = {"type": "string", "maxLength": 160}  # senza un limite il modello a volte non smette più


def schema(**campi):
    return {"type": "json_schema", "json_schema": {"name": "risposta", "strict": True, "schema": oggetto(**campi)}}


def oggetto(**campi):
    return {"type": "object", "properties": campi, "required": list(campi), "additionalProperties": False}


def lista(cosa, massimo=None, minimo=0):
    return {"type": "array", "items": cosa, **({"maxItems": massimo} if massimo else {}), **({"minItems": minimo} if minimo else {})}


BARRE = r"Scrivi in JSON. Lì dentro ogni barra rovesciata del LaTeX va scritta doppia: \\int, \\sigma, \\frac."


def barre_rotte(testo):
    """Vero se nel JSON il LaTeX ha una barra sola: "\\frac" diventerebbe un segno invisibile seguito da "rac"."""
    return bool(re.search(r"(?<!\\)(?:\\\\)*\\(?:[bfrt]|u(?![0-9a-fA-F]{4}))", testo))
