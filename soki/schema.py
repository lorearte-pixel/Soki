"""La forma delle risposte in JSON che si chiedono al modello."""

TESTO, VERO = {"type": "string"}, {"type": "boolean"}
BREVE = {"type": "string", "maxLength": 160}  # senza un limite il modello a volte non smette più


def schema(**campi):
    return {"type": "json_schema", "json_schema": {"name": "risposta", "strict": True, "schema": oggetto(**campi)}}


def oggetto(**campi):
    return {"type": "object", "properties": campi, "required": list(campi), "additionalProperties": False}


def lista(cosa, massimo=None, minimo=0):
    return {"type": "array", "items": cosa, **({"maxItems": massimo} if massimo else {}), **({"minItems": minimo} if minimo else {})}
