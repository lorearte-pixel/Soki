"""Le impostazioni di questo PC, in config.json. Modello da copiare: config.example.json."""
import json
from pathlib import Path
from urllib.parse import urlsplit

RADICE = Path(__file__).resolve().parent.parent
FILE = RADICE / "config.json"
PREDEFINITE = {"nome": "il modello", "porta": 8092, "contesto": 16384, "argomenti": [], "minuti_fermo": 10, "pause": [], "chiave": ""}
# Ciò che si aggiunge alla richiesta per una risposta veloce o ragionata: ogni modello ha il suo modo.
RAGIONAMENTO = {"veloce": {"chat_template_kwargs": {"reasoning_effort": "low"}},
                "a_fondo": {"chat_template_kwargs": {"reasoning_effort": "high"}}}


class ConfigErrata(Exception):
    """Motivo, in parole semplici, per cui le impostazioni non vanno."""


def leggi(file=FILE):
    try:
        dati = {**PREDEFINITE, **json.loads(Path(file).read_text(encoding="utf-8-sig"))}
    except FileNotFoundError:
        raise ConfigErrata("Manca config.json: copia config.example.json e scrivi dove si trovano llama.cpp e il modello.") from None
    except ValueError as e:
        raise ConfigErrata(f"config.json è scritto male: {e}") from None
    if not isinstance(dati.get("ragionamento", {}), dict):
        raise ConfigErrata("In config.json “ragionamento” deve contenere “veloce” e “a_fondo”.")
    dati["ragionamento"] = {**({"veloce": {}, "a_fondo": {}} if dati.get("indirizzo") else RAGIONAMENTO), **dati.get("ragionamento", {})}
    if dati.get("indirizzo"):  # un programma già acceso, come Ollama o LM Studio: Soki si collega e basta
        dati["indirizzo"] = indirizzo(dati["indirizzo"])
        return dati
    for nome in ("server", "modello", "occhi"):
        if not dati.get(nome):
            raise ConfigErrata(f"In config.json manca “{nome}”.")
        dati[nome] = RADICE / dati[nome]  # un percorso completo resta com'è
        if not dati[nome].is_file():
            raise ConfigErrata(f"Non trovo “{nome}”: {dati[nome]}. Correggi config.json.")
    return dati


def indirizzo(testo):
    """L'indirizzo completo del programma che fa girare il modello. Il "/v1" finale si può omettere."""
    try:
        parti = urlsplit(testo)
        giusto = parti.scheme in ("http", "https") and parti.hostname and (parti.port or True)
    except (ValueError, AttributeError, TypeError):
        giusto = False
    if not giusto:
        raise ConfigErrata(f"In config.json “indirizzo” non va bene: {testo}. Esempio: http://127.0.0.1:11434/v1")
    return f"{parti.scheme}://{parti.netloc}{parti.path.rstrip('/') or '/v1'}"


def minuti(ora):
    ore, m = ora.split(":")
    return int(ore) * 60 + int(m)


def pausa(pause, ore, m):
    """La pausa in corso a quest'ora, o None. Serve a lasciare libera la scheda video per altri programmi."""
    return next((p for p in pause if minuti(p["da"]) <= ore * 60 + m <= minuti(p["a"])), None)
