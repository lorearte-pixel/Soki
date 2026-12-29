"""La domanda tradotta nei termini delle slide: chi chiede "come fa a sapere la porta" cerca il "port mapper". La scrive il modello."""
import json

from .schema import TESTO, lista, schema

FORMATO = schema(termini=lista(TESTO, 8))
RICHIESTA = """Prima di rispondere cerco nei PDF del corso le pagine che servono a questa domanda:
"{domanda}"

Scrivi in "termini" da 3 a 8 parole o brevi espressioni che probabilmente compaiono nelle slide che rispondono: i nomi tecnici del concetto
sia in italiano sia in inglese, perché le slide possono essere in una lingua diversa dalla domanda, e le sigle. Niente parole generiche. Non rispondere alla domanda."""


def trova(motore, messaggi, domanda, ferma, sistema):
    """La richiesta segue la conversazione: il modello sa di che cosa si parla e non deve rileggere la slide."""
    risposta = motore.decidi([*messaggi, {"role": "user", "content": RICHIESTA.format(domanda=domanda[:1500])}], ferma, sistema, FORMATO)
    try:
        return [t for t in json.loads(risposta)["termini"] if isinstance(t, str)]
    except (ValueError, KeyError, TypeError):  # fermato, o un programma che non rispetta il formato: si cerca con le parole della domanda
        return []
