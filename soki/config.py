"""Le impostazioni di questo PC, in config.json. Modello da copiare: config.example.json."""
import json
from pathlib import Path

RADICE = Path(__file__).resolve().parent.parent
FILE = RADICE / "config.json"
PREDEFINITE = {"porta": 8092, "contesto": 16384, "argomenti": [], "minuti_fermo": 10, "pause": []}


class ConfigErrata(Exception):
    """Motivo, in parole semplici, per cui le impostazioni non vanno."""


def leggi(file=FILE):
    try:
        dati = {**PREDEFINITE, **json.loads(Path(file).read_text(encoding="utf-8-sig"))}
    except FileNotFoundError:
        raise ConfigErrata("Manca config.json: copia config.example.json e scrivi dove si trovano llama.cpp e il modello.") from None
    except ValueError as e:
        raise ConfigErrata(f"config.json è scritto male: {e}") from None
    for nome in ("server", "modello", "occhi"):
        if not dati.get(nome):
            raise ConfigErrata(f"In config.json manca “{nome}”.")
        dati[nome] = RADICE / dati[nome]  # un percorso completo resta com'è
        if not dati[nome].is_file():
            raise ConfigErrata(f"Non trovo “{nome}”: {dati[nome]}. Correggi config.json.")
    return dati


def minuti(ora):
    ore, m = ora.split(":")
    return int(ore) * 60 + int(m)


def pausa(pause, ore, m):
    """La pausa in corso a quest'ora, o None. Serve a lasciare libera la scheda video per altri programmi."""
    return next((p for p in pause if minuti(p["da"]) <= ore * 60 + m <= minuti(p["a"])), None)
