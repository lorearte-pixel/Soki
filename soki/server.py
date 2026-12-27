"""Dove risponde il modello: `Server` accende llama.cpp, `Esterno` si collega a un programma già acceso (Ollama, LM Studio).

Il motore usa solo ciò che hanno in comune: `avvia`, `acceso`, `chiudi`, `config`, `indirizzo`, `chiave`, `modello`, `nostro`.
Per un altro modo di far girare il modello basta una classe con questi nomi, da scegliere in `scegli`."""
import http.client
import json
import os
import secrets
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

from .windows import chiudi_con_me

TENTATIVI, SECONDI_AVVIO = 3, 240


class NonParte(Exception):
    pass


def scegli(config, cartella):
    return Esterno(config) if config.get("indirizzo") else Server(config, cartella)


class Esterno:
    """Un programma compatibile con le API di OpenAI. Lo accende e lo spegne l'utente."""
    nostro = False

    def __init__(self, config):
        self.config, self.indirizzo, self.chiave, self.modello = config, config["indirizzo"], config["chiave"], config.get("modello")

    def avvia(self):
        """Controlla che il programma risponda e che abbia il modello, per dare un errore comprensibile."""
        richiesta = urllib.request.Request(self.indirizzo + "/models", headers={"Authorization": f"Bearer {self.chiave}"} if self.chiave else {})
        try:
            with urllib.request.urlopen(richiesta, timeout=10) as r:
                nomi = [m["id"] for m in json.load(r).get("data") or []]
        except urllib.error.HTTPError as e:
            raise NonParte("La “chiave” in config.json non è accettata." if e.code in (401, 403)
                           else f"{self.indirizzo} ha risposto con l'errore {e.code}: controlla “indirizzo” in config.json.") from e
        except (OSError, http.client.HTTPException) as e:
            raise NonParte(f"Nessuno risponde a {self.indirizzo}: accendi il programma con il modello (Ollama, LM Studio…) e riprova.") from e
        except (ValueError, KeyError, TypeError, AttributeError) as e:
            raise NonParte(f"Non capisco la risposta di {self.indirizzo}: controlla “indirizzo” in config.json.") from e
        if not nomi:
            raise NonParte(f"Il programma a {self.indirizzo} non ha nessun modello: scaricane uno che legga le immagini.")
        if not self.modello and len(nomi) == 1:
            self.modello = nomi[0]
        if self.modello not in nomi and f"{self.modello}:latest" not in nomi:  # Ollama aggiunge ":latest"
            raise NonParte((f"Non c'è il modello “{self.modello}”." if self.modello else "Scegli il modello.")
                           + " Scrivi in “modello” di config.json uno di questi: " + ", ".join(nomi)[:300])
        return self

    def acceso(self):
        return False  # si ricontrolla a ogni domanda: può essere stato chiuso, o config.json cambiato

    def chiudi(self):
        pass


class Server:
    """llama.cpp, acceso e spento da Soki. Ascolta solo su questo PC."""
    nostro, modello = True, None

    def __init__(self, config, cartella):
        """`cartella` riceve un file di log per ogni avvio."""
        self.config, self.cartella = config, Path(cartella)
        self.chiave, self.processo, self.log = secrets.token_hex(16), None, None
        self.indirizzo = f"http://127.0.0.1:{config['porta']}/v1"

    def comando(self):
        c = self.config
        return [str(c["server"]), "-m", str(c["modello"]), "--mmproj", str(c["occhi"]), "-np", "1", "-c", str(c["contesto"]),
                *c["argomenti"], "--host", "127.0.0.1", "--port", str(c["porta"]), "--api-key", self.chiave]

    def avvia(self):
        """Più tentativi: ogni tanto llama.cpp cade all'avvio con un errore CUDA."""
        try:
            for n in range(TENTATIVI):
                self.chiudi()
                percorso = self.cartella / f"avvio-{time.time_ns()}.log"
                self.log = percorso.open("wb")
                # EAGER carica subito tutti i kernel CUDA: il guasto avviene quando se ne carica uno al primo uso.
                self.processo = subprocess.Popen(self.comando(), stdout=self.log, stderr=self.log, creationflags=subprocess.CREATE_NO_WINDOW,
                                                 env={**os.environ, "CUDA_MODULE_LOADING": "EAGER"})
                chiudi_con_me(self.processo)
                scadenza = time.monotonic() + SECONDI_AVVIO
                while self.processo.poll() is None and time.monotonic() < scadenza:
                    if self._pronto():
                        return self
                    time.sleep(1)
            self.chiudi()
            righe = percorso.read_text(encoding="utf-8", errors="replace").strip().splitlines()
            raise NonParte(f"Il modello non è partito dopo {TENTATIVI} tentativi. " + (righe[-1][:200] if righe else ""))
        except BaseException:
            self.chiudi()
            raise

    def acceso(self):
        return self.processo is not None and self.processo.poll() is None

    def chiudi(self):
        if self.acceso():
            self.processo.kill()
            self.processo.wait()
        if self.log:
            self.log.close()

    def _pronto(self):
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{self.config['porta']}/health", timeout=3) as r:
                return json.load(r).get("status") == "ok"
        except (OSError, ValueError):
            return False
