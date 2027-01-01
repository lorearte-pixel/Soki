"""Ciò che Soki manda al pannello: numeri giusti, niente testo dello studente, nessun effetto sulle risposte."""
import json
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch

from soki import config, misure
from soki.dialogo import Dialogo
from soki.lavoro import Lavoro
from soki.motore import Motore, Occupato
from soki.riassunto import Riassunti
from soki.spiego import Spiego
from soki.traccia import Traccia

SEGRETO = "autovalori"  # sta nella domanda, nel ragionamento e nella risposta


def tempi(letti, scritti, memoria=3243, **altro):
    return {"cache_n": memoria, "prompt_n": letti, "prompt_ms": letti * 2.0, "prompt_per_second": 500.0 if letti else 0.0,
            "predicted_n": scritti, "predicted_ms": scritti * 10.0, "predicted_per_second": 104.04 if scritti > 1 else 0.0, **altro}


def pezzo(delta=None, fine=None, **altro):
    return {"choices": [{"index": 0, "finish_reason": fine, "delta": delta or {"role": "assistant", "content": None}}], **altro}


def lettura(letti):  # come nella b13718: "total" e "processed" comprendono ciò che era in memoria
    return pezzo(timings=tempi(letti, 0), prompt_progress={"total": 3663, "cache": 3243, "processed": 3243 + letti, "time_ms": letti * 2})


BOZZE = {"draft_n": 100, "draft_n_accepted": 71}
RISPOSTA = [lettura(0), lettura(420), pezzo(timings=tempi(420, 1)), pezzo({"reasoning_content": f"penso agli {SEGRETO}"}, timings=tempi(420, 30)),
            pezzo({"content": f"Gli {SEGRETO}"}, timings=tempi(420, 60)), pezzo({"content": " contano."}, timings=tempi(420, 640, **BOZZE)),
            pezzo({}, "stop", timings=tempi(420, 640, **BOZZE))]


class Misurate(unittest.TestCase):
    def accendi(self, gestore):
        class Gestore(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                corpo = json.dumps({"data": [{"id": "gemma"}]}).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(corpo)))
                self.end_headers()
                self.wfile.write(corpo)

            def do_POST(self):
                try:
                    gestore(self, json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
                except OSError:  # chi chiedeva se n'è andato
                    pass
        finto = ThreadingHTTPServer(("127.0.0.1", 0), Gestore)
        finto.daemon_threads = True
        threading.Thread(target=finto.serve_forever, args=(0.02,), daemon=True).start()
        self.addCleanup(finto.server_close)
        self.addCleanup(finto.shutdown)
        return f"http://127.0.0.1:{finto.server_port}"

    def setUp(self):
        self.arrivati, self.chieste, self.flusso, self.ritardo = [], [], RISPOSTA, 0

        def pannello(r, dati):
            self.assertLess(int(r.headers["Content-Length"]), 16384)
            self.arrivati.append((r.path, r.headers["Content-Type"], dati))
            r.send_response(204)
            r.end_headers()

        def modello(r, dati):
            self.chieste.append(dati)
            r.send_response(200)
            r.end_headers()
            for p in self.flusso:
                if isinstance(p, threading.Event):
                    p.wait(5)
                    continue
                r.wfile.write(b"data: " + json.dumps(p).encode() + b"\n\n")
                r.wfile.flush()
                time.sleep(self.ritardo)
            r.wfile.write(b"data: [DONE]\n\n")
        self.pannello, self.modello = self.accendi(pannello) + "/api/push/modello", self.accendi(modello)

    def motore(self, pannello=True, nostro=True, **altro):
        motore = Motore()
        self.addCleanup(motore.chiudi)
        self.impostazioni = {**config.PREDEFINITE, "nome": "Qwen4", "contesto": 32768, "ragionamento": config.RAGIONAMENTO,
                             **({"pannello": self.pannello if pannello is True else pannello} if pannello else {}), **altro}
        if not nostro:
            self.impostazioni.update(indirizzo=self.modello + "/v1", modello="gemma")
        prova = self

        class Server:
            nostro, modello, indirizzo, chiave, vivo = True, None, self.modello + "/v1", "chiave-del-server", False

            def __init__(self):
                self.config = prova.impostazioni

            def avvia(self):
                self.vivo = True
                return self

            def acceso(self):
                return self.vivo

            def chiudi(self):
                self.vivo = False
        finti = [patch("soki.config.leggi", lambda: self.impostazioni), patch.object(motore, "_controlla_scheda", lambda: None)]
        if nostro:
            finti.append(patch("soki.motore.scegli", lambda *a: Server()))
        for f in finti:
            f.start()
            self.addCleanup(f.stop)
        return motore

    def chiedi(self, motore, ferma=None, **altro):
        return list(motore.chiedi([{"role": "user", "content": f"Che cosa sono gli {SEGRETO}? [Automatica/a.pdf]"}], "veloce", ferma or threading.Event(), **altro))

    def aspetta(self, vero, che="il pannello non ha ricevuto ciò che doveva"):
        fine = time.monotonic() + 5
        while time.monotonic() < fine:
            trovato = next((d for _, _, d in list(self.arrivati) if vero(d)), None)
            if trovato:
                return trovato
            time.sleep(0.01)
        self.fail(f"{che}: {[(d['stato'], d['richiesta'], d['ultima']) for _, _, d in self.arrivati]}")

    def finita(self, n=1):
        return self.aspetta(lambda d: d["ultima"] and d["ultima"]["id"] == n)

    def test_numeri_di_una_domanda(self):
        self.ritardo = 0.02
        prima = time.time()
        self.assertEqual([t for t, _ in self.chiedi(self.motore())], ["pensiero", "testo", "testo", "fine"])
        dati = self.finita()
        u = dati["ultima"]
        self.assertEqual((dati["v"], dati["modello"], dati["stato"], dati["contesto_max"], dati["richiesta"]), (1, "Qwen4", "pronto", 32768, None))
        self.assertEqual({k: u[k] for k in ("id", "lavoro", "fondo", "esito", "token_letti", "token_in_memoria", "token_scritti",
                                            "lettura_token_s", "scrittura_token_s", "bozze_accettate")},
                         {"id": 1, "lavoro": "domanda", "fondo": False, "esito": "ok", "token_letti": 420, "token_in_memoria": 3243, "token_scritti": 640,
                          "lettura_token_s": 500.0, "scrittura_token_s": 104.0, "bozze_accettate": 0.71})
        self.assertTrue(prima <= u["finita"] <= time.time())
        self.assertTrue(all(u[k] > 0 for k in ("lettura_s", "pensiero_s", "scrittura_s")), u)
        self.assertAlmostEqual(u["prima_parola_s"], u["coda_s"] + u["lettura_s"] + u["pensiero_s"], delta=0.005)
        time.sleep(0.1)
        self.assertEqual(sum(d["ultima"] is not None for _, _, d in self.arrivati), 1)  # la fine non si ripete
        self.assertEqual({p[:2] for p in self.arrivati}, {("/api/push/modello", "application/json")})
        self.assertTrue(self.chieste[0]["timings_per_token"] and self.chieste[0]["return_progress"])

    def test_richiesta_in_corso_e_cambi_di_stato_subito(self):
        letto, pensato, scritto = (threading.Event() for _ in range(3))
        self.flusso = [*RISPOSTA[:1], letto, *RISPOSTA[1:4], pensato, RISPOSTA[4], scritto, *RISPOSTA[5:]]
        motore, da = self.motore(), time.monotonic() - 3
        with patch.object(misure, "VIVO", 0.05):
            lavoro = threading.Thread(target=self.chiedi, args=(motore,), kwargs={"da": da}, daemon=True)
            lavoro.start()
            r = self.aspetta(lambda d: d["stato"] == "lettura" and d["richiesta"]["token_da_leggere"])["richiesta"]
            self.assertEqual((r["token_da_leggere"], r["token_letti"], r["token_in_memoria"], r["token_scritti"], r["token_s"]), (420, 0, 3243, 0, None))
            self.assertAlmostEqual(r["iniziata"], time.time() - 3, delta=1)  # da quando l'ha chiesto, non dall'invio
            letto.set()
            r = self.aspetta(lambda d: d["stato"] == "pensiero")["richiesta"]
            self.assertEqual((r["token_letti"], r["token_scritti"], r["token_s"]), (420, 30, 104.0))
            pensato.set()
            self.aspetta(lambda d: d["stato"] == "scrittura" and d["richiesta"]["token_scritti"] == 60)
            scritto.set()
            lavoro.join(5)
            u = self.finita()["ultima"]
        self.assertGreaterEqual(u["coda_s"], 3)
        self.assertGreaterEqual(u["prima_parola_s"], 3)
        self.assertEqual(list(dict.fromkeys(d["stato"] for _, _, d in self.arrivati))[-3:], ["pensiero", "scrittura", "pronto"])

    def test_cio_che_non_si_sa_e_null(self):
        self.flusso = [pezzo({"content": "ok"}), pezzo({}, "stop")]  # un llama.cpp che non dà i tempi
        self.chiedi(self.motore())
        u = self.finita()["ultima"]
        self.assertEqual({u[k] for k in ("token_letti", "token_in_memoria", "token_scritti", "lettura_token_s", "scrittura_token_s", "bozze_accettate")}, {None})
        self.assertEqual(u["pensiero_s"], 0.0)  # non ha ragionato: questo si sa

    def test_nessun_testo_dello_studente(self):
        motore = self.motore()
        self.chiedi(motore)
        self.finita()
        self.flusso = [{"error": {"message": f"non capisco {SEGRETO}"}}]
        with self.assertRaises(Occupato):
            self.chiedi(motore)
        self.assertEqual(self.finita(2)["ultima"]["esito"], "errore")
        tutto = json.dumps([d for _, _, d in self.arrivati])
        for vietato in (SEGRETO, ".pdf", "chiave-del-server", "127.0.0.1"):
            self.assertNotIn(vietato, tutto)

    def test_richiesta_interrotta(self):
        ferma = threading.Event()
        motore = self.motore()
        for tipo, _ in motore.chiedi([{"role": "user", "content": "ciao"}], "veloce", ferma):
            if tipo == "testo":
                ferma.set()
        u = self.finita()["ultima"]
        self.assertEqual((u["esito"], u["token_letti"]), ("interrotta", 420))
        self.assertGreater(u["token_scritti"], 0)
        flusso = motore.chiedi([{"role": "user", "content": "ciao"}], "veloce", threading.Event())
        next(flusso)
        flusso.close()  # chi chiedeva ha smesso di ascoltare
        self.assertEqual(self.finita(2)["ultima"]["esito"], "interrotta")
        self.assertEqual(motore.misure.attive, [])

    def test_pannello_spento_o_lento_non_cambia_niente(self):
        attesa = threading.Event()
        self.addCleanup(attesa.set)
        lento = self.accendi(lambda r, dati: attesa.wait(10))
        for dove in ("http://127.0.0.1:1/api/push/modello", lento, "non è un indirizzo", 8765):
            with self.subTest(pannello=dove):
                motore = self.motore(dove)
                inizio = time.monotonic()
                for _ in range(5):
                    self.assertEqual("".join(p for t, p in self.chiedi(motore) if t == "testo"), f"Gli {SEGRETO} contano.")
                self.assertLess(time.monotonic() - inizio, 1)  # con il pannello ad aspettare sarebbero almeno 5 x 0,3 s

    def test_fine_richiesta_mai_persa(self):
        """Il pannello è più lento delle richieste: gli stati intermedi si saltano, le richieste finite arrivano tutte e in ordine."""
        ricevute = []

        def pigro(r, dati):
            time.sleep(0.1)
            if dati["ultima"]:
                ricevute.append(dati["ultima"]["id"])
            r.send_response(204)
            r.end_headers()
        motore = self.motore(self.accendi(pigro))
        for _ in range(12):
            self.chiedi(motore)
        fine = time.monotonic() + 8
        while 12 not in ricevute and time.monotonic() < fine:
            time.sleep(0.02)
        self.assertEqual(list(dict.fromkeys(ricevute)), list(range(1, 13)))

    def test_una_volta_al_secondo_e_segno_di_vita_da_fermo(self):
        self.ritardo, self.flusso = 0.01, [*RISPOSTA[:5], *[RISPOSTA[5]] * 60, RISPOSTA[6]]
        motore = self.motore()
        with patch.object(misure, "VIVO", 0.2), patch.object(misure, "FERMO", 0.3):
            self.chiedi(motore)
            self.finita()
            durante = sum(d["stato"] == "scrittura" for _, _, d in self.arrivati)
            self.assertTrue(2 <= durante <= 6, durante)  # non uno per pezzo: il primo è il cambio di stato
            prima = len(self.arrivati)
            time.sleep(1)
            self.assertTrue(2 <= len(self.arrivati) - prima <= 4, len(self.arrivati) - prima)
        self.assertEqual((misure.VIVO, misure.FERMO), (1, 10))

    def test_senza_pannello_niente_cambia(self):
        motore = self.motore(pannello=None)
        self.chiedi(motore)
        self.assertNotIn("timings_per_token", self.chieste[0])
        self.assertNotIn("return_progress", self.chieste[0])
        self.assertIsNone(motore.misure.filo)

    def test_programma_esterno_solo_i_tempi(self):
        self.ritardo = 0.02
        self.flusso = [pezzo({"content": p}, timings=tempi(9, 9)) for p in ("<think>", "mm", "</think>", "ok")] + [pezzo({}, "stop")]
        self.chiedi(self.motore(nostro=False))
        u = self.finita()["ultima"]
        self.assertEqual({u[k] for k in u if "token" in k or k == "bozze_accettate"}, {None})
        self.assertTrue(u["lettura_s"] > 0 and u["pensiero_s"] > 0.03 and u["prima_parola_s"] > 0.03, u)
        self.assertNotIn("timings_per_token", self.chieste[0])
        self.assertNotIn("return_progress", self.chieste[0])
        self.assertNotIn("accensione", [d["stato"] for _, _, d in self.arrivati])  # non lo accende Soki

    def test_stati_del_modello(self):
        motore = self.motore(pause=[{"da": "00:00", "a": "23:59", "motivo": "Guardiano"}])
        self.flusso = [*RISPOSTA[:3], pezzo({}, "length", timings=tempi(420, 1))]
        motore.prepara()
        self.assertIsNone(self.aspetta(lambda d: d["stato"] == "pausa")["ultima"])
        self.impostazioni["pause"] = []
        accendi = threading.Event()
        with patch.object(motore, "_controlla_scheda", lambda: accendi.wait(5)):
            filo = threading.Thread(target=motore._controlla, daemon=True)
            filo.start()
            self.aspetta(lambda d: d["stato"] == "accensione")
            accendi.set()
            filo.join(5)
        u = self.finita()["ultima"]
        self.assertEqual((u["lavoro"], u["fondo"], u["esito"], u["token_scritti"], u["prima_parola_s"], u["scrittura_s"]), ("anticipo", True, "ok", 1, None, None))
        self.assertGreater(u["lettura_s"], 0)
        motore.spegni()
        self.aspetta(lambda d: d["stato"] == "spento" and d["ultima"])
        with patch.object(motore, "_controlla_scheda", side_effect=Occupato("C'è già un altro llama-server")), self.assertRaises(Occupato):
            self.chiedi(motore)
        d = self.finita(2)
        self.assertEqual((d["stato"], d["ultima"]["esito"], d["ultima"]["lettura_s"], d["ultima"]["token_letti"]), ("errore", "errore", None, None))
        self.chiedi(motore)
        self.assertEqual(self.finita(3)["stato"], "pronto")
        self.arrivati.clear()
        motore.server.vivo = False  # llama.cpp è caduto da solo
        motore._controlla()
        self.aspetta(lambda d: d["stato"] == "errore")

    def test_domanda_in_coda_mentre_legge_altro(self):
        letto = threading.Event()
        self.flusso = [RISPOSTA[0], letto, *RISPOSTA[1:]]
        motore = self.motore()
        motore._accendi()
        prima = threading.Thread(target=motore.anticipa, args=([{"role": "user", "content": "slide"}], "s"), daemon=True)
        prima.start()
        self.aspetta(lambda d: d["stato"] == "lettura" and d["richiesta"]["lavoro"] == "anticipo")
        dopo = threading.Thread(target=self.chiedi, args=(motore,), daemon=True)
        dopo.start()
        r = self.aspetta(lambda d: d["stato"] == "coda")["richiesta"]  # conta chi aspetta, non ciò che lo fa aspettare
        self.assertEqual((r["lavoro"], r["token_letti"], r["token_scritti"]), ("domanda", None, None))
        time.sleep(0.1)
        letto.set()
        dopo.join(5)
        self.assertGreaterEqual(self.finita(2)["ultima"]["coda_s"], 0.1)

    def test_richieste_mai_partite_non_contano(self):
        motore, ferma = self.motore(), threading.Event()
        ferma.set()
        self.assertEqual(motore.verifica([], ferma, "s"), [])
        self.assertEqual(motore.decidi("x", ferma, "s", fondo=True), "")
        self.assertEqual((motore.misure.attive, motore.misure.ultima), ([], None))

    def test_ogni_lavoro_ha_il_suo_nome(self):
        motore = self.motore()
        self.assertEqual((Riassunti.TIPO, Traccia.TIPO, Spiego.TIPO, Lavoro.TIPO), ("riassunto", "mappa", "spiego", "altro"))
        lavoro = Riassunti(motore, None, lambda d: None)
        motore._accendi()
        lavoro._chiedi("x", "s")
        u = self.finita()["ultima"]
        self.assertEqual((u["lavoro"], u["fondo"]), ("riassunto", True))
        motore.decidi("x", threading.Event(), "s")
        self.assertEqual(self.finita(2)["ultima"]["lavoro"], "altro")
        motore.verifica([{"role": "user", "content": "x"}], threading.Event(), "s")
        self.assertEqual(self.finita(3)["ultima"]["lavoro"], "conti")

    def test_il_tempo_parte_da_quando_si_preme_invio(self):
        visti, finito = [], threading.Event()

        class Finto:
            def chiedi(self, *a, da=None):
                visti.append(time.monotonic() - da)
                finito.set()
                yield "fine", "stop"

        def cerca(domanda, ferma):  # la ricerca nelle slide viene prima della richiesta
            time.sleep(0.2)
            return ""
        Dialogo(Finto(), lambda *a: None, "s", {}, lambda d: "", None, cerca=cerca).chiedi("perché?")
        self.assertTrue(finito.wait(5))
        self.assertGreaterEqual(visti[0], 0.2)


if __name__ == "__main__":
    unittest.main()
