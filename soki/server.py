"""Il processo di llama.cpp con Qwen4: avvio, attesa che sia pronto, chiusura. Ascolta solo su questo PC."""
import json
import os
import secrets
import subprocess
import time
import urllib.request
from pathlib import Path

from .windows import chiudi_con_me

TENTATIVI, SECONDI_AVVIO = 3, 240


class NonParte(Exception):
    pass


class Server:
    def __init__(self, config, cartella):
        """`cartella` riceve un file di log per ogni avvio."""
        self.config, self.cartella = config, Path(cartella)
        self.chiave, self.processo, self.log = secrets.token_hex(16), None, None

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
            raise NonParte(f"Qwen4 non è partito dopo {TENTATIVI} tentativi. " + (righe[-1][:200] if righe else ""))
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
