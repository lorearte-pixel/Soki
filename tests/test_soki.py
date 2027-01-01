import json
import shutil
import struct
import subprocess
import tempfile
import threading
import time
import unittest
import zlib
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from soki import apri, config, conti, lavoro, lingua, mappa, memoria, orale, riassunto, ripasso, scansioni, spiego, termini, traccia
from soki.app import App, Ponte
from soki.corso import Archivio, cifrato, materiale, parole, percorso, posizione, pulisci, segno
from soki.dialogo import COPIA, RISPIEGA, TRADUCI, Dialogo, contenuto, immagine_url
from soki.motore import SISTEMA, VISTA, Motore, Occupato, accorcia, corpo, limite, pezzi, senza_cinese, separa
from soki.studio import Studio, altra_slide, da_rileggere
from soki.server import Server
from soki.velo import rettangolo
from soki.windows import accanto, campione, png

FORMULE_JS = Path(__file__).resolve().parent.parent / "soki" / "web" / "formule.js"


def riga(**dati):
    return b"data: " + json.dumps(dati).encode() + b"\n"


def numerati(*voci):
    return {str(i): v for i, v in enumerate(voci, 1)}


class Soki(unittest.TestCase):
    def test_png_conserva_i_colori_e_le_righe(self):
        # 2x2: rosso, verde / blu, bianco, in ordine BGRA
        dati = png(2, 2, bytes([0, 0, 255, 0, 0, 255, 0, 0, 255, 0, 0, 0, 255, 255, 255, 0]))
        self.assertEqual(struct.unpack(">II", dati[16:24]), (2, 2))
        i = dati.index(b"IDAT")
        n = struct.unpack(">I", dati[i - 4:i])[0]
        self.assertEqual(zlib.decompress(dati[i + 4:i + 4 + n]), bytes([0, 255, 0, 0, 0, 255, 0, 0, 0, 0, 255, 255, 255, 255]))

    def test_rettangolo_in_ogni_verso_anche_sul_monitor_a_sinistra(self):
        self.assertEqual(rettangolo((-100, 50), (20, 10)), (-100, 10, 120, 40))
        self.assertEqual(rettangolo((20, 10), (-100, 50)), (-100, 10, 120, 40))

    def test_pannello_dai_preferiti_alla_barra_delle_app(self):
        self.assertEqual(accanto((0, 0, 2560, 1392), 121, 480), (2080, 121, 480, 1271))
        self.assertEqual(accanto((-1920, 40, 1920, 1000), 121, 480), (-480, 161, 480, 879))  # monitor a sinistra
        self.assertEqual(accanto((0, 0, 2560, 1392), 121, 480, 24), (2056, 121, 480, 1271))  # barra di scorrimento libera
        self.assertEqual(accanto((0, 0, 500, 900), 121, 480, 24), (0, 121, 476, 779))

    def test_flusso_separa_pensiero_testo_e_fine(self):
        righe = [b"\n", riga(choices=[{"delta": {"role": "assistant", "content": None}}]),
                 riga(choices=[{"delta": {"reasoning_content": "mm"}}]), riga(choices=[{"delta": {"content": "perché"}}]),
                 riga(choices=[{"delta": {}, "finish_reason": "stop"}]), b"data: [DONE]\n"]
        self.assertEqual(list(pezzi(righe)), [("pensiero", "mm"), ("testo", "perché"), ("fine", "stop")])
        with self.assertRaises(Occupato):
            list(pezzi([riga(error={"message": "x"})]))

    def test_niente_parole_cinesi_in_mezzo_all_italiano(self):
        def vieta(testo, sistema="studio", ruolo="user"):
            return bool(senza_cinese([{"role": ruolo, "content": testo}], sistema))
        self.assertTrue(vieta("Che cos'è una cache?"))
        self.assertTrue(vieta([{"type": "image_url", "image_url": {"url": "data:"}}, {"type": "text", "text": "Spiega"}]))
        self.assertTrue(vieta("può\u7f13\u5b58are", ruolo="assistant"))  # uno sbaglio già fatto non dà il permesso di rifarlo
        self.assertFalse(vieta("Che cosa vuol dire \u732b?"))
        self.assertFalse(vieta([{"type": "text", "text": "Come si dice gatto in giapponese?"}]))
        self.assertFalse(vieta("Trascrivi tutto il testo", SISTEMA))  # un ritaglio può averne

    def test_pause(self):
        p = [{"da": "12:55", "a": "13:15"}]
        self.assertEqual([config.pausa(p, *o) is not None for o in ((12, 54), (12, 55), (13, 15), (13, 16))], [False, True, True, False])

    def test_impostazioni_sbagliate_spiegate(self):
        file = self.radice / "config.json"
        with self.assertRaisesRegex(config.ConfigErrata, "Manca config.json"):
            config.leggi(file)
        file.write_text("{", encoding="utf-8")
        with self.assertRaisesRegex(config.ConfigErrata, "scritto male"):
            config.leggi(file)
        dati = {"server": str(file), "modello": str(file), "occhi": str(self.radice / "manca.gguf")}
        file.write_text(json.dumps(dati), encoding="utf-8")
        with self.assertRaisesRegex(config.ConfigErrata, "occhi.*manca.gguf"):
            config.leggi(file)
        file.write_text(json.dumps({**dati, "occhi": str(file), "contesto": 8192}), encoding="utf-8")
        letta = config.leggi(file)
        self.assertEqual((letta["contesto"], letta["porta"]), (8192, 8092))
        comando = Server(letta, self.radice).comando()
        self.assertEqual(comando[comando.index("--host") + 1], "127.0.0.1")  # mai visibile dalla rete

    def test_impostazioni_per_un_programma_gia_acceso(self):
        file = self.radice / "config.json"

        def letta(**dati):
            file.write_text(json.dumps(dati), encoding="utf-8")
            return config.leggi(file)
        for scritto, vero in (("http://127.0.0.1:11434", "http://127.0.0.1:11434/v1"), ("http://127.0.0.1:1234/v1/", "http://127.0.0.1:1234/v1")):
            self.assertEqual(letta(indirizzo=scritto)["indirizzo"], vero)
        self.assertEqual(letta(indirizzo="http://a", ragionamento={"a_fondo": {"x": 1}})["ragionamento"], {"veloce": {}, "a_fondo": {"x": 1}})
        for sbagliato in ("127.0.0.1:11434", "http://a:porta", 5):
            with self.assertRaisesRegex(config.ConfigErrata, "indirizzo"):
                letta(indirizzo=sbagliato)

    def test_richiesta_adattata_al_modello(self):
        base = {"contesto": 16384, "ragionamento": config.RAGIONAMENTO}
        m = [{"role": "user", "content": "ciao"}]
        c = corpo(base, None, m, "a_fondo", "s")
        self.assertEqual((c["max_tokens"], c["chat_template_kwargs"]), (8192, {"reasoning_effort": "high"}))
        self.assertNotIn("model", c)
        c = corpo({"contesto": 8192, "ragionamento": {"veloce": {"temperature": 1}}}, "altro", m, "veloce", "s")
        self.assertEqual((c["model"], c["temperature"], c["max_tokens"]), ("altro", 1, 4096))
        grande = {**base, "contesto": 32768}
        self.assertEqual([corpo(grande, None, m, r, "s")["max_tokens"] for r in ("veloce", "a_fondo")], [6000, 16000])
        self.assertEqual((limite(16384, 3000), limite(16384, 8000)), (27999, 16999))

    def test_ragionamento_lasciato_nel_testo(self):
        def esito(*testi):
            uniti = {"pensiero": "", "testo": ""}
            for tipo, pezzo in separa([*(("testo", t) for t in testi), ("fine", "stop")]):
                if tipo != "fine":
                    uniti[tipo] += pezzo
            return uniti["pensiero"], uniti["testo"]
        self.assertEqual(esito("<th", "ink>mm", "m</thi", "nk>\n\nCi", "ao"), ("mmm", "Ciao"))
        self.assertEqual(esito("Se $a", "<b$ e <think>"), ("", "Se $a<b$ e <think>"))
        self.assertEqual(esito("<"), ("", "<"))

    def test_collegamento_a_un_programma_gia_acceso(self):
        ricevute, nomi = [], ["gemma:latest"]

        class Finto(BaseHTTPRequestHandler):
            def manda(self, dati, stato=200):
                self.send_response(stato)
                self.end_headers()
                self.wfile.write(dati)

            def do_GET(self):
                self.manda(json.dumps({"data": [{"id": n} for n in nomi] or None}).encode())

            def do_POST(self):
                ricevute.append((self.path, self.headers["Authorization"], json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
                if ricevute[-1][2]["messages"][-1]["content"] == "foto":
                    return self.manda(b'{"error": "this model does not support image input"}', 400)
                self.manda(riga(choices=[{"delta": {"reasoning": "mm"}}]) + riga(choices=[{"delta": {"content": "ok"}, "finish_reason": "stop"}]))

            def log_message(self, *a):
                pass
        finto = HTTPServer(("127.0.0.1", 0), Finto)
        threading.Thread(target=finto.serve_forever, daemon=True).start()
        self.addCleanup(finto.server_close)
        self.addCleanup(finto.shutdown)
        file = self.radice / "config.json"
        motore = Motore()
        self.addCleanup(motore.chiudi)
        leggi = config.leggi

        def chiedi(testo="ciao", **dati):
            file.write_text(json.dumps({"indirizzo": f"http://127.0.0.1:{finto.server_port}", **dati}), encoding="utf-8")
            with patch("soki.config.leggi", lambda: leggi(file)):
                return list(motore.chiedi([{"role": "user", "content": testo}], "veloce", threading.Event()))
        self.assertEqual(chiedi(modello="gemma", chiave="k"), [("pensiero", "mm"), ("testo", "ok"), ("fine", "stop")])
        self.assertEqual((ricevute[0][0], ricevute[0][1], ricevute[0][2]["model"]), ("/v1/chat/completions", "Bearer k", "gemma"))
        chiedi()  # un solo modello: non serve scriverne il nome
        self.assertEqual((ricevute[1][1], ricevute[1][2]["model"]), (None, "gemma:latest"))
        motore.spegni()  # non è nostro: non si tocca
        with self.assertRaisesRegex(Occupato, "non legga le immagini"):
            chiedi("foto")
        with self.assertRaisesRegex(Occupato, "“altro”.*gemma:latest"):
            chiedi(modello="altro")
        nomi.append("qwen")
        with self.assertRaisesRegex(Occupato, "Scegli il modello.*gemma:latest, qwen"):
            chiedi()
        nomi.clear()
        with self.assertRaisesRegex(Occupato, "nessun modello"):
            chiedi()
        with self.assertRaisesRegex(Occupato, "Nessuno risponde"):
            chiedi(indirizzo="http://127.0.0.1:1")

    def test_acceso_da_subito_e_di_nuovo_dopo_una_pausa(self):
        class Finto:
            nostro, modello, indirizzo, chiave = True, None, "http://127.0.0.1:1/v1", ""

            def __init__(self):
                self.config, self.vivo = impostazioni, False

            def avvia(self):
                accensioni.append(self)
                self.vivo = True
                return self

            def acceso(self):
                return self.vivo

            def chiudi(self):
                self.vivo = False
        accensioni, avvisi, richieste = [], [], []
        impostazioni = {**config.PREDEFINITE, "ragionamento": config.RAGIONAMENTO}
        motore = Motore(avvisi.append)
        self.addCleanup(motore.chiudi)
        sempre = [{"da": "00:00", "a": "23:59", "motivo": "x"}]
        with (patch("soki.config.leggi", lambda: impostazioni), patch("soki.motore.scegli", lambda *a: Finto()),
              patch.object(motore, "_controlla_scheda", lambda: None),
              patch.object(motore, "_manda", lambda *a, **k: iter(richieste.append(a[3:]) or ()))):
            impostazioni["pause"] = sempre
            motore.prepara("istruzioni")
            self.assertRegex(avvisi[-1], "23:59.*si accende da solo")
            motore._controlla()  # ancora in pausa: ci riprova senza ripetere l'avviso
            self.assertEqual((len(accensioni), len(avvisi)), (0, 1))
            impostazioni["pause"] = []
            motore._controlla()
            self.assertEqual((len(accensioni), richieste, avvisi[-1]), (1, [("istruzioni", 1)], "Pronto: il modello è acceso."))
            motore.uso -= 10 ** 6  # fermo da giorni: resta acceso finché Soki è aperto
            motore._controlla()
            self.assertTrue(accensioni[0].vivo)
            impostazioni["pause"] = sempre
            motore._controlla()
            self.assertFalse(accensioni[0].vivo)
            impostazioni["pause"] = []
            motore._controlla()
            self.assertEqual(len(accensioni), 2)
            motore.spegni()  # spento dall'utente: non si riaccende da solo
            motore._controlla()
            self.assertEqual((len(accensioni), motore.server), (2, None))

    def test_slide_cambiata_ma_non_per_un_cursore(self):
        def vista(neri, largo=400, alto=300):
            pixel = bytearray(b"\xff" * (largo * alto * 4))
            pixel[:neri * 4] = b"\0" * (neri * 4)
            return largo, alto, campione(bytes(pixel))
        self.assertTrue(altra_slide(None, vista(0)))
        self.assertFalse(altra_slide(vista(0), vista(0)))
        self.assertFalse(altra_slide(vista(0), vista(40)))  # un cursore, 2x20
        self.assertTrue(altra_slide(vista(0), vista(1200)))  # una riga in più
        self.assertTrue(altra_slide(vista(0), vista(0, 410)))

    def test_dialogo_ricorda_la_conversazione_e_copia_solo_quando_serve(self):
        class Finto:
            def chiedi(self, messaggi, ragionamento, ferma, sistema, **k):
                visti.append((messaggi, ragionamento))
                yield "testo", "risposta"
                yield "fine", "stop"
        visti, eventi, copiati = [], [], []
        d = Dialogo(Finto(), lambda n, v=None: eventi.append((n, v)), "s", ((COPIA, "Trascrivi"),), lambda domanda: "" if domanda != "vuota" else None, copiati.append)

        def chiedi(*a, **k):
            self.assertTrue(d.chiedi(*a))
            fine = time.time() + 5
            while d.occupata and time.time() < fine:
                time.sleep(0.01)
        d.nuova_immagine(b"x")
        chiedi(COPIA, True)
        chiedi("e poi?", False, True)
        self.assertEqual(copiati, ["risposta"])
        self.assertEqual([len(m) for m, _ in visti], [3, 5])  # prima l'immagine, da sola
        self.assertEqual([r for _, r in visti], ["veloce", "a_fondo"])
        self.assertEqual(visti[0][0][2]["content"], "Trascrivi")
        self.assertEqual(visti[1][0][:3], visti[0][0])
        self.assertIn(("domanda", {"testo": COPIA, "ritaglio": None, "citazione": "", "pagina": None}), eventi)
        self.assertEqual([(v["domanda"], v["risposta"]) for v in d.voci], [(COPIA, "risposta"), ("e poi?", "risposta")])
        chiedi(RISPIEGA, False, False, None, "un pezzo $x$")
        ultima = visti[-1][0][-1]["content"]
        self.assertIn("un pezzo $x$", ultima)
        self.assertNotIn(RISPIEGA, ultima)
        self.assertEqual(d.voci[-1]["citazione"], "un pezzo $x$")
        # riprendendo da ciò che era salvato gli scambi stanno prima dell'immagine: la domanda nuova la segue subito
        prima = d.messaggi
        d.nuova_immagine(b"x", voci=d.voci)
        self.assertEqual(d.messaggi, prima[2:] + prima[:2])
        self.assertFalse(d.chiedi("   "))
        self.assertFalse(d.chiedi("vuota"))

    def test_conti_rifatti(self):
        a = "Matrix([[1,2],[3,4]])"
        casi = [(f"det({a})", "-2", True), (f"det({a})", "2", False), (f"eigenvals({a})", "[5.37,-0.37]", True), (f"eigenvals({a})", "[5.37,0.37]", False),
                ("solve(lambda**2+3*lambda+2,lambda)", "[-1,-2]", True), ("solve(x**2-2*x+1,x)", "1", True), ("diff(t*exp(-2*t),t)", "exp(-2*t)*(1+2*t)", False),
                ("integrate(2*x,x)", "x**2+3", True), ("integrate(2*x,x)", "x**3", False), ("gradi(atan(2))-360", "63.4", True), ("sqrt(2)", "1.41", True),
                (f"{a}*Matrix([1,1])", "[3,7]", True), (f"{a}*Matrix([1,1])", "[7,3]", False), ("Matrix([[1,0],[0,1]])*Matrix([[a,1],[2,3]])", "Matrix([[a,1],[2,3])", True),
                ("Abs((1+0.1*j)/(1+j))", "0.71", True), ("Abs((1+0.1*j)/(1+j))", "0.81", False), ("Abs(1+2j)", "sqrt(5)", True), ("Sum(j,(j,1,4))", "10", True),
                ("(1-sin(radianti(30)))/(1+sin(radianti(30)))", "1/3", True), ("Abs(1/(1+omega))", "0.5", None), ("diff(x**2,x)", "2", False),
                ("[-0.45*10,10*sqrt(1-0.45**2)]", "-4.5+8.9*I", True), ("[-0.45*10,10*sqrt(1-0.45**2)]", "-4.5+7.9*I", False), ("eigenvals(Matrix([[2,0],[0,3]]))", "2+3*I", False),
                ("20*log10(0.1)", "20", False), ("maggiori([-1,-1,-1],0)", "0", True), ("maggiori([-1,-1,-1],0)", "3", False), ("maggiori([-1,-3],-3)", "2", True), ("maggiori([0,-1,-2],0)", "3", False), ("minori([-1,-3],-1)", "2", True), ("minori([-1,-3,2],-2)", "1", True), ("maggiori([p,-1],0)", "1", None),
                # di questi non si dice niente: non calcolano, non si capiscono, oppure non sono matematica
                ("-2", "-2", None), ("9**9**9", "1", None), ("y = x", "x", None), ("__import__('os').getcwd()", "1", None), ("(1).__class__", "1", None)]
        fatti = {f["cosa"]: f for f in conti.rifai([{"cosa": str(i), "calcolo": k, "scritto": s, "circa": False} for i, (k, s, _) in enumerate(casi)])}
        for i, (calcolo, scritto, atteso) in enumerate(casi):
            with self.subTest(calcolo=calcolo, scritto=scritto):
                self.assertIs(fatti.get(str(i), {}).get("torna"), atteso)
        attenua = conti.rifai([{"cosa": f"{c} in dB", "calcolo": "20*log10(0.1)", "scritto": s} for c, s in (("attenuazione", "20"), ("attenuazione", "30"))])
        self.assertEqual([f["torna"] for f in attenua], [True, False])
        self.assertEqual((fatti["1"]["scritto"], fatti["1"]["giusto"]), ("2", "-2"))
        self.assertEqual(conti.leggi('```json\n{"conti": [{"cosa": "a", "calcolo": "1+1", "scritto": "2"}, {"cosa": 3}]}```')[0]["scritto"], "2")
        self.assertEqual((conti.leggi("niente"), conti.leggi('{"conti": 5}'), conti.rifai([])), ([], [], []))
        self.assertEqual([conti.possibili(x) for x in ("$\\det A = -2$", "circa: $\\omega \\approx 3$", "Il sistema è lineare.")], [True, True, False])

    def test_conti_che_non_tornano_riguardati(self):
        def conto(cosa, calcolo, scritto):
            return {"cosa": cosa, "calcolo": calcolo, "scritto": scritto, "circa": False}
        fatti = conti.rifai([conto("soglia", "180-80", "-100"), conto("somma", "1+1", "2"), conto("det", "2*3", "5"), conto("altro", "2*4", "9")])
        dubbi = [f for f in fatti if not f["torna"]]
        self.assertEqual([f["cosa"] for f in dubbi], ["soglia", "det", "altro"])
        domanda, formato = conti.da_riguardare(dubbi)
        self.assertIn("1. soglia\n2. det\n3. altro\n", domanda)
        self.assertNotIn("-100", domanda)  # se sa che non torna, aggiusta il risultato
        ancora = conti.riscritti(json.dumps({"1": {"calcolo": "-180+80"}, "2": {"calcolo": "3*2", "scritto": "6"}, "3": {"calcolo": "boh("}}), dubbi)
        self.assertEqual([x["scritto"] for x in ancora], ["-100", "5", "9"])
        self.assertEqual(conti.riscritti('{"1": 3}', dubbi), [])
        self.assertEqual(list(formato["json_schema"]["schema"]["properties"]), ["1", "2", "3"])
        # il primo era trascritto male; il terzo adesso non si capisce, e vale com'era
        self.assertEqual([(f["cosa"], f["torna"]) for f in conti.confermati(fatti, ancora)], [("somma", True), ("det", False), ("altro", False)])
        self.assertEqual(conti.confermati(fatti, []), fatti)

    def test_conti_controllati_dopo_la_risposta(self):
        class Finto:
            def chiedi(self, *a, **k):
                yield "testo", "fa $1+1=3$"
                yield "fine", "stop"

            def verifica(self, messaggi, ferma, sistema, dubbi=None):
                if dubbi:
                    return [x["conto"] for x in dubbi]
                visti.append(messaggi[-1]["content"])
                if len(visti) == 1:
                    inizio.set()
                    ferma.wait(5)  # una domanda nuova deve interromperlo
                return [] if ferma.is_set() else [{"cosa": "somma", "calcolo": "1+1", "scritto": "3"}]
        visti, eventi, tenuti, inizio = [], [], [], threading.Event()
        d = Dialogo(Finto(), lambda n, v=None: eventi.append((n, v)), "s", (), lambda _: "", None, contati=lambda *a: tenuti.append(a))
        self.assertTrue(d.chiedi("uno"))
        self.assertTrue(inizio.wait(5))
        self.assertFalse(d.occupata)  # intanto si può già chiedere altro
        self.assertTrue(d.chiedi("due"))
        fine = time.time() + 10
        while not tenuti and time.time() < fine:
            time.sleep(0.01)
        self.assertEqual(visti, ["fa $1+1=3$"] * 2)
        self.assertEqual(tenuti, [(d.voci[1]["id"], [{"n": 0, "cosa": "somma", "conto": {"cosa": "somma", "calcolo": "1+1", "scritto": "3", "circa": None}, "torna": False, "scritto": "3", "giusto": "2"}])])
        self.assertIn(("conti", {"id": d.voci[0]["id"], "conti": []}), eventi)

    def test_conversazione_lunga_perde_solo_gli_scambi_vecchi(self):
        foto = immagine_url(png(28, 28, bytes(28 * 28 * 4)))  # pesa 3
        m = [{"role": "user", "content": contenuto("x" * 47, foto)}]
        m += [{"role": "ab"[i % 2], "content": str(i) * 50} for i in range(6)]
        self.assertEqual(accorcia(m, 1000), m)
        self.assertEqual(accorcia(m, 260), [m[0], m[1], *m[4:]])
        self.assertEqual(accorcia(m, 1), [m[0], m[1], m[6]])
        storia = [*m[1:5], m[0], {"role": "assistant", "content": VISTA}, *m[1:4]]  # con gli scambi di prima: la pagina resta sempre
        self.assertEqual(accorcia(storia, 320), storia[2:])
        self.assertEqual(accorcia(storia, 1), [*storia[4:6], storia[-1]])

    def test_memoria_e_appunti(self):
        foto = immagine_url(png(1, 1, bytes(4)))
        voce = {"id": "a1", "domanda": "Perché?", "risposta": "IN PIÙ\nVedi [p. 2, B p. 3] e [p. 9]: $x$", "ritaglio": foto,
                "fonti": {"documenti": ["a b.pdf", "due.pdf"], "sigle": ["p. 2", "B p. 3"]},
                "conti": [{"cosa": "somma", "torna": False, "scritto": "3", "giusto": "2"}, {"cosa": "altro", "torna": True, "scritto": "1", "giusto": "1"}]}
        with tempfile.TemporaryDirectory() as t, patch.object(memoria, "MEMORIA", Path(t, "m")), patch.object(memoria, "APPUNTI", Path(t, "a")):
            chiave = memoria.chiave("A.pdf", ["", "testo"])
            self.assertEqual(chiave, memoria.chiave("a.PDF", ["", "testo", "una pagina in più"]))
            self.assertNotEqual(chiave, memoria.chiave("a.pdf", ["altro corso"]))
            self.assertEqual(memoria.leggi(chiave), [])
            memoria.scrivi(chiave, "a.pdf", [voce])
            self.assertEqual(memoria.leggi(chiave), [voce])
            memoria.dimentica(chiave)
            self.assertEqual(memoria.leggi(chiave), [])
            self.assertIsNone(memoria.pagina_appunti("Corso"))
            file = {"a b.pdf": Path("C:/x/a b.pdf"), "due.pdf": Path("C:/x/due.pdf")}
            for _ in range(2):
                dove = memoria.salva_appunto("Corso", voce, "p. 2", (file["a b.pdf"], 2), file)
            testo = dove.read_text(encoding="utf-8")
            self.assertEqual((testo.count("# Corso\n"), testo.count("**Perché?**")), (1, 2))
            self.assertIn("[p. 2](file:///C:/x/a%20b.pdf#page=2), [due, p. 3](file:///C:/x/due.pdf#page=3)", testo)
            self.assertIn("[p. 9?]", testo)
            self.assertIn("un conto non torna.** somma: sopra c'è $3$, rifacendolo viene $2$", testo)
            self.assertNotIn("altro", testo)
            self.assertTrue(Path(t, "a", "immagini", "a1.png").exists())
            self.assertNotIn("@", memoria.pagina_appunti("Corso").read_text(encoding="utf-8").replace("@media", ""))

    def test_conversazioni_per_pagina_unite_in_quella_del_pdf(self):
        def voce(n):
            return {"id": f"{n:x}", "domanda": f"d{n}", "risposta": "r", "fonti": {"documenti": ["a.pdf"], "sigle": []}}
        testi = ["uno", "due", "tre"]
        for numero, voci in ((3, [voce(9), voce(16)]), (1, [voce(12)])):
            memoria.salva_dati(memoria.MEMORIA / f"{memoria.impronta('a.pdf', numero, testi[numero - 1])}.json", {"file": "a.pdf", "pagina": numero, "voci": voci})
        altro = memoria.MEMORIA / f"{memoria.impronta('a.pdf', 1, 'altro corso')}.json"
        memoria.salva_dati(altro, {"voci": [voce(1)]})
        chiave = memoria.chiave("a.pdf", testi)
        for _ in range(2):  # rifarlo non cambia niente
            memoria.unisci(chiave, "a.pdf", testi)
            self.assertEqual([(v["domanda"], v["pagina"]) for v in memoria.leggi(chiave)], [("d9", 3), ("d12", 1), ("d16", 3)])
        self.assertEqual(len(list((memoria.MEMORIA / "per-pagina").iterdir())), 2)  # gli originali restano
        self.assertTrue(altro.exists())

    def test_scambi_da_rileggere(self):
        def voce(n, pagina, risposta="r", documenti=("a.pdf",), sigle=()):
            return {"id": str(n), "domanda": f"d{n}", "pagina": pagina, "risposta": risposta, "fonti": {"documenti": list(documenti), "sigle": list(sigle)}}
        voci = [voce(i, 1 if i < 6 else 2) for i in range(14)]
        self.assertEqual([v["id"] for v in da_rileggere(voci, 1, ["a.pdf"])[0]], ["2", "3", "4", "5", "8", "9", "10", "11", "12", "13"])
        self.assertEqual([v["id"] for v in da_rileggere(voci, 7, ["a.pdf"])[0]], ["8", "9", "10", "11", "12", "13"])
        # B era c.pdf: adesso c.pdf è C, e un documento che manca si aggiunge in fondo
        documenti = ["a.pdf", "b.pdf", "c.pdf"]
        vecchia = voce(1, 1, "vedi [p. 4], [B p. 3; C p. 7] e [D p. 1]", ("a.pdf", "c.pdf", "d.pdf"), ("p. 4", "B p. 3", "C p. 7"))
        scelte, citate = da_rileggere([vecchia], 2, documenti)
        self.assertEqual(scelte[0]["risposta"], "vedi [p. 4], [C p. 3; D p. 7] e [D p. 1]")
        self.assertEqual(documenti, ["a.pdf", "b.pdf", "c.pdf", "d.pdf"])
        self.assertEqual(citate, {("a.pdf", 4), ("c.pdf", 3), ("d.pdf", 7)})
        self.assertIn("[B p. 3; C p. 7]", vecchia["risposta"])  # ciò che è salvato non cambia

    def test_solo_i_pdf_del_computer(self):
        self.assertEqual(percorso("file:///C:/Corsi/Parte%202%C3%A0%231.PDF#page=4"), Path("C:/Corsi/Parte 2à#1.PDF"))
        for altro in ("https://x.it/a.pdf", "file:///C:/a.txt", "chrome-extension://abc/index.html", ""):
            self.assertIsNone(percorso(altro))

    def test_posizione_nei_pdf_con_numerazione_propria(self):
        self.assertEqual([posizione(t) for t in ("(20 di 42)", "(42 中 20)", "di 74", "7", "")], ["20", "20", None, None, None])

    def test_accenti_e_plurali(self):
        self.assertEqual(pulisci("Propriet`a, `e, perch´e"), "Proprietà, è, perché")
        self.assertEqual(parole("Gli autovalori"), parole("autovalore"))

    def test_lettere_greche_e_sigle(self):
        self.assertEqual(parole("Come scelgo tau e alfa?"), parole("τ α"))
        self.assertEqual(parole("cos'è wc"), parole("ωc"))
        self.assertEqual(parole("|L(jw)|"), parole("L(jω)"))
        self.assertIn("cos", parole("cos(x)"))
        self.assertIn("mf", parole("dammi la formula di Mf"))
        self.assertIn("ip", parole("l'indirizzo IP"))
        self.assertEqual(parole("quando è che lo posso usare?"), [])

    def test_posti_per_libri_ed_esami(self):
        a = self.archivio(self.radice, Reti={"slide.pdf": ["Introduzione", *(f"argomento {c}{c}{c} protocollo finestra" for c in "abcd"), "Porta servizio registro mapper"],
                                             "libro.pdf": [f"protocollo finestra capitolo {c}{d}x" for c in "abcdefghijklmnop" for d in "abcdefghijklmnopqrst"],
                                             "Domande.pdf": ["protocollo finestra domanda"]})
        d = a.aggiorna(self.radice / "Reti" / "slide.pdf")

        def file(domanda, termini=()):
            return [p.documento.file.stem for p in a.collegate(d.pagine[0], domanda, 5, termini)]
        trovate = file("protocollo finestra")
        self.assertEqual((trovate.count("slide"), trovate.count("libro"), trovate.count("Domande")), (4, 2, 0))
        self.assertIn("Domande", file("un esercizio d'esame su protocollo finestra"))
        # i termini del modello portano una pagina che le parole della domanda non trovano, senza togliere le altre
        self.assertNotIn(6, [p.numero for p in a.collegate(d.pagine[0], "protocollo", 1)])
        con = a.collegate(d.pagine[0], "protocollo", 1, ["port mapper"])
        self.assertIn(6, [p.numero for p in con])
        self.assertTrue(set(a.collegate(d.pagine[0], "protocollo", 1)) <= set(con))

    def test_aprire_un_pdf_in_inglese(self):
        for testo, atteso in (("open the lecture on RPC", True), ("can you open page 12?", True), ("what is an open loop?", False), ("is an open set closed?", False)):
            self.assertIs(apri.possibile(testo), atteso, testo)

    def test_lingua_della_domanda(self):
        for testo, atteso in (("Cosa vuol dire questa formula?", "it"), ("What does this formula mean?", "en"), ("cos'è lo stub?", "it"), ("what's a stub?", "en"),
                              ("spiegami il deadlock e il race condition", "it"), ("explain eigenvalues", "en"), ("perché?", "it"), ("why?", "en"),
                              ("come funziona fork() in C?", "it"), ("$the a of$ perché", "it"), ("ora in inglese", "en"), ("now translate it into Italian", "it"), ("come si dice in inglese?", "it"), ("$x^2$", None), ("RPC", None), ("", None)):
            self.assertEqual(lingua.riconosci(testo), atteso, testo)
        it, en, muta = {"lingua": "it"}, {"lingua": "en"}, {}
        self.assertEqual([lingua.della_chat(v) for v in ([], [muta], [en, muta], [en, it, muta])], ["it", "it", "en", "it"])
        self.assertEqual([lingua.richiamo("it", v) for v in ([], [it])], ["", ""])  # in italiano non si aggiunge niente
        self.assertEqual((lingua.richiamo("it", [en]), lingua.richiamo("en", [])), (lingua.ITALIANO, lingua.INGLESE))

    def test_il_dialogo_segue_la_lingua_dello_studente(self):
        class Finto:
            def chiedi(self, messaggi, *a, **k):
                visti.append(messaggi[-1]["content"])
                yield "testo", "r"
        visti = []
        d = Dialogo(Finto(), lambda *a: None, "s", (("Spiega", "Spiegami"), (TRADUCI, "Traduci tutto")), lambda _: "", None)
        for domanda, pulsante in (("che cos'è?", False), ("what is it?", False), ("Spiega", True), (TRADUCI, True), ("RPC", False), ("e in italiano?", False)):
            self.assertTrue(d.chiedi(domanda, pulsante))
            fine = time.time() + 5
            while d.occupata and time.time() < fine:
                time.sleep(0.01)
        self.assertEqual([lingua.INGLESE in v for v in visti], [False, True, True, False, True, False])
        self.assertEqual([lingua.ITALIANO in v for v in visti], [False] * 5 + [True])
        self.assertEqual([v.get("lingua") for v in d.voci], ["it", "en", None, None, None, "it"])

    def test_testo_spostato_dei_pdf_senza_corrispondenze(self):
        def chiaro(t):
            return "".join(segno(ord(c)) for c in t)
        self.assertEqual(chiaro(")RQGDPHQWL\x03GL\x03,QIRUPDWLFD"), "Fondamenti di Informatica")
        self.assertEqual(chiaro("O¶XWHQWH\x03SXz"), "l’utente può")
        for t, atteso in ((")RQGDPHQWL\x03GL", True), ("O¶XWHQWH\x03SXz", True), ("Fondamenti di", False), ("PROGRAMMI APPLICATIVI E SISTEMA", False), ("TCP", False),
                          ("XXX\x12\x13X", False), ("1+11=2", False), ("", False)):
            self.assertIs(cifrato(t), atteso, t)

    def test_termini_scritti_dal_modello(self):
        class Finto:
            def decidi(self, messaggi, *a, **k):
                self.visti = messaggi
                return self.dice
        m, prima = Finto(), [{"role": "user", "content": "slide"}]
        for dice, attesi in (('{"termini": ["port mapper", 3]}', ["port mapper"]), ("", []), ("[]", []), ('{"altro": 1}', [])):
            m.dice = dice
            self.assertEqual(termini.trova(m, prima, "come sa la {porta}?", threading.Event(), "s"), attesi)
        self.assertEqual(m.visti[:-1], prima)  # la slide già letta non va riletta
        self.assertIn("come sa la {porta}?", m.visti[-1]["content"])

    def archivio(self, radice, **corsi):
        """Una cartella finta: Corso={"file.pdf": ["testo pagina 1", ...]}. I testi stanno nei file stessi."""
        for corso, file in corsi.items():
            for nome, testi in file.items():
                Path(radice, corso).mkdir(exist_ok=True)
                Path(radice, corso, nome).write_text("\f".join(testi), encoding="utf-8")
        return Archivio(Path(radice))

    def setUp(self):
        vera = tempfile.TemporaryDirectory()  # nessun test deve toccare la memoria vera
        self.addCleanup(vera.cleanup)
        a_parte = patch.object(memoria, "MEMORIA", Path(vera.name, "memoria"))
        a_parte.start()
        self.addCleanup(a_parte.stop)
        finta = patch("soki.corso.leggi", side_effect=lambda f: f.read_text(encoding="utf-8").split("\f"))
        finta.start()
        self.addCleanup(finta.stop)
        cartella = tempfile.TemporaryDirectory()
        self.addCleanup(cartella.cleanup)
        self.radice = Path(cartella.name, "Corsi")
        self.radice.mkdir()

    def test_pagine_collegate(self):
        a = self.archivio(self.radice, Fisica={"a.pdf": [
            "Introduzione corso", "Autovalori matrice definizione", "Serbatoio livello acqua", "Pendolo",
            "Pendolo equazione moto", "Pendolo equazione moto attrito viscoso", "Circuito elettrico", "Stabilità autovalori pendolo"]})
        d = a.aggiorna(self.radice / "Fisica" / "a.pdf")
        self.assertEqual([p.numero for p in d.pagine if p.superata], [4, 5])
        # dalla slide 5, ancora incompleta: le due prima senza il suo stesso passo 4, quella dopo la 6, poi gli argomenti vicini
        self.assertEqual([p.numero for p in a.collegate(d.pagine[4])], [2, 3, 7, 8])
        self.assertEqual([p.numero for p in a.collegate(d.pagine[7], "autovalori", 1)], [2, 6, 7])
        nomi = [d.nome]
        testo, sigle = materiale(a.collegate(d.pagine[4]), nomi, 90)
        self.assertTrue(testo.startswith("[p. 2]") and len(testo) <= 100)
        self.assertEqual(nomi, ["Fisica/a.pdf"])

    def test_prima_il_corso_poi_gli_altri(self):
        a = self.archivio(self.radice, Controlli={"lezione1.pdf": ["Sistema lineare matrice stato", "Matrice esponenziale stato"],
                                                  "lezione2.pdf": ["Stabilità sistema autovalori"]},
                          Analisi={"lezione1.pdf": ["Matrice hessiana massimi minimi", "Integrale curvilineo campo vettoriale", "Serie Taylor"]})
        d = a.aggiorna(self.radice / "Controlli" / "lezione1.pdf")

        def trova(domanda):
            return [(p.documento.nome, p.numero) for p in a.collegate(d.pagine[0], domanda)]
        self.assertNotIn("Analisi/lezione1.pdf", [n for n, _ in trova("")])
        self.assertEqual(trova("stabilità e autovalori")[0], ("Controlli/lezione2.pdf", 1))
        self.assertNotIn("Analisi/lezione1.pdf", [n for n, _ in trova("la matrice dello stato")])
        self.assertIn(("Analisi/lezione1.pdf", 2), trova("che cos'è un integrale curvilineo?"))
        # stesso nome in due corsi: lettere diverse, e quelle già usate non cambiano
        nomi = ["Controlli/lezione1.pdf"]
        sigle = materiale(a.collegate(d.pagine[0], "integrale curvilineo"), nomi, 5000)[1]
        self.assertIn(f"{chr(65 + nomi.index('Analisi/lezione1.pdf'))} p. 2", sigle)
        prima = list(nomi)
        materiale(a.collegate(d.pagine[0], "stabilità autovalori"), nomi, 5000)
        self.assertEqual(nomi[:len(prima)], prima)
        # senza slide si cerca ovunque, e una domanda che non c'entra non trova niente
        self.assertEqual([(p.documento.nome, p.numero) for p in a.collegate(None, "serie di Taylor")], [("Analisi/lezione1.pdf", 3)])
        self.assertEqual(a.collegate(None, "ricetta della carbonara"), [])

    def test_slide_letta_in_anticipo_uguale_a_quella_della_domanda(self):
        self.archivio(self.radice, Fisica={"a.pdf": ["Pendolo semplice equazione", "Pendolo smorzato attrito", "Serbatoio livello acqua",
                                                     "Autovalori matrice", "Circuito elettrico resistenza"]})
        file, visti, eventi = self.radice / "Fisica" / "a.pdf", [], []

        class Finto:
            def chiedi(self, messaggi, *a, **k):
                visti.append(messaggi)
                yield "testo", "risposta [p. 1]"
                yield "fine", "stop"
        foto = png(1, 1, bytes(4))
        with (patch.object(memoria, "MEMORIA", self.radice.parent / "m"), patch("soki.studio.immagine", lambda f, n: foto + bytes([n])),
              patch("soki.studio.pdf_aperto", lambda *a: aperta), patch("soki.studio.memoria.impostazioni", lambda **k: {"cartella": str(self.radice)})):
            studio = Studio(lambda n, v=None: eventi.append((n, v)))
            studio.finestra = 1
            d = Dialogo(Finto(), lambda *a: None, "s", (("Spiega", "Spiegami"),), lambda q: studio.guarda(d, q), None, studio.concluso)

            def chiedi(*a, **k):
                studio.davanti = aperta
                letti = studio.anticipo(d)
                self.assertTrue(d.chiedi(*a))
                fine = time.time() + 5
                while d.occupata and time.time() < fine:
                    time.sleep(0.01)
                self.assertEqual(visti[-1][:-1], letti)
                return visti[-1][-1]["content"]
            cercati = []

            class Traduce:
                def decidi(self, messaggi, *a, **k):
                    cercati.append(messaggi)
                    return '{"termini": ["resistenza"]}'
            d.cerca = lambda q, ferma: studio.cerca(Traduce(), d, q, ferma)
            aperta = (file, 2)
            self.assertEqual(chiedi("Spiega", True), "Spiegami")
            self.assertIn("[p. 1]", visti[-1][0]["content"][1]["text"])  # le pagine vicine stanno con la slide
            self.assertIn("p. 1", studio.fonti["sigle"])
            self.assertEqual(cercati, [])  # i pulsanti usano le pagine vicine, già lette
            self.assertTrue(chiedi("e il circuito elettrico?").endswith("e il circuito elettrico?"))
            with patch("soki.studio.materiale", return_value=("[p. 5]\ntesto", ["p. 5"])):
                self.assertIn("La slide aperta è [p. 2], l'immagine che hai già visto.", studio.cerca(Traduce(), d, "circuito", threading.Event()))
            cercati.pop()
            self.assertEqual(cercati[0][:-1], visti[-1][:-1])
            # una chat piena lascia le pagine date per le domande di prima, non le domande
            slide, d.messaggi[4] = d.messaggi[:2], {"role": "user", "content": "pagine trovate\n\nDOMANDA\ne il circuito elettrico?"}
            with patch("soki.studio.PIENA", 10):
                studio.guarda(d, "x")
            self.assertEqual(d.messaggi[:2], slide)  # già letta: non cambia
            self.assertEqual([m["content"] for m in d.messaggi[2::2]], ["Spiegami", "e il circuito elettrico?"])
            aperta = (file, 4)
            chiedi("Spiega", True)
            # la chat è una sola per il PDF: cambiando slide continua, e le domande di prima dicono di quale pagina erano
            self.assertEqual(len(visti[-1]), 7)
            self.assertTrue(visti[-1][0]["content"].startswith("(Domanda di prima, su p. 2)"))
            self.assertIn("[p. 4]", visti[-1][4]["content"][1]["text"])  # la slide sta subito prima della domanda
            self.assertEqual([n for n, _ in eventi].count("riprendi"), 1)
            aperta = (file, 2)
            chiedi("ancora")
            self.assertEqual(len(visti[-1]), 9)
            self.assertEqual([v["pagina"] for v in d.voci], [2, 2, 4, 2])
            studio.contati(d.voci[0]["id"], ["un conto"])  # i conti arrivano tardi: le domande fatte dopo non si perdono
            self.assertEqual(memoria.leggi(studio.pagina_ora["chiave"]), d.voci)
            aperta = studio.davanti = (file, 4)
            chiedi("e qui?")
            d.riprende = lambda q, codice: studio.continua(d, q, codice)  # si cita una risposta di p. 2 con davanti p. 4: vale p. 2
            self.assertTrue(d.chiedi("perché?", citazione="risposta", citata=d.voci[1]["id"]))
            fine = time.time() + 5
            while d.occupata and time.time() < fine:
                time.sleep(0.01)
            self.assertEqual((len(visti[-1]), studio.pagina_ora["numero"], d.voci[-1]["citazione"], d.voci[-1]["pagina"]), (13, 2, "risposta", 2))
            # riaprendo Soki si ritrova tutto, e le domande si salvano ancora con la loro pagina
            nuovo, dopo = Studio(lambda n, v=None: eventi.append((n, v))), Dialogo(Finto(), lambda *a: None, "s", (), None, None)
            nuovo.finestra = 1
            nuovo.mostra(dopo)
            self.assertEqual(eventi[-2][0], "riprendi")
            self.assertEqual(dopo.voci, d.voci)
            self.assertEqual(nuovo.salvabili[d.voci[0]["id"]][2]["numero"], 2)
            nuovo.ricomincia(dopo)
            self.assertEqual((memoria.leggi(nuovo.pagina_ora["chiave"]), dopo.voci), ([], []))
            studio.davanti = None
            self.assertIsNone(studio.anticipo(d))

    def test_orale_dalla_raccolta_al_resoconto(self):
        self.archivio(self.radice, Fisica={"a.pdf": ["Pendolo semplice equazione", "Serbatoio livello acqua", "Circuito elettrico resistenza"],
                                           "domande orale.pdf": ["Domande", "Domande"], "temporale.pdf": ["Fulmini"]})
        righe = ["pendolo semplice", "Pendolo semplice", "serbatoio", "circuito", "disegna il circuito", "zebra"]
        risposte, attesa, giudizi, fondi = [], threading.Event(), [], set()

        class Finto:
            def decidi(self, messaggi, ferma, sistema, formato, ragionamento, fondo, **k):
                fondi.add((ragionamento, fondo))
                chiesto = messaggi if isinstance(messaggi, str) else "\n".join(str(x["content"]) for x in messaggi[-2:])
                campi = formato["json_schema"]["schema"]["properties"] if formato else {}
                if "domande" in campi:
                    risposte.append("pagina")
                    return json.dumps({"domande": righe})
                if "argomenti" in campi:
                    return json.dumps({"argomenti": [{"nome": "Moto", "comprende": ""}, {"nome": "Altro", "comprende": ""}]})
                if "1" in campi:
                    return json.dumps({str(i): {"argomento": "Moto" if "endolo" in r else "Altro", "disegno": r.startswith("dis")} for i, r in enumerate(righe, 1)})
                if "altre_parole" in campi:
                    testo = chiesto.split('raccolta: "')[1].split('"')[0]
                    sigle = campi["pagine"]["items"]["enum"]
                    return json.dumps({"pagine": [] if testo == "zebra" else sigle[:1], "altre_parole": "acqua", "domanda": f"Mi dica: {testo}"})
                if "esito" in campi:
                    giudizi.append(ragionamento)
                    attesa.wait(5)
                    if ferma.is_set():
                        return "{"
                    p = campi["slide"]["items"]["properties"]["pagina"]["enum"][0]
                    male = "sbaglio" in str(messaggi)
                    return json.dumps({"slide": [{"pagina": p, "dice": "x"}], "manca": ["y"], "esito": "male" if male else "bene",
                                       "errori": [{"detto": "sbaglio", "slide_dice": "", "contraddice": True, "correzione": "così", "pagina": p}] if male else []})
                return "Bene. e perché?" if "rincalzo" in chiesto else "indizio"
        eventi = []

        def fino_a(fase):
            fine = time.time() + 5
            while time.time() < fine:
                for i, e in enumerate(eventi):
                    if e["fase"] == fase:
                        del eventi[:i + 1]
                        return e
                time.sleep(0.01)
            self.fail(f"manca {fase}: {eventi}")
        with (patch.object(memoria, "MEMORIA", self.radice.parent / "m"), patch("soki.orale.immagine", lambda f, n: png(1, 1, bytes(4))),
              patch("soki.studio.memoria.impostazioni", lambda **k: {"cartella": str(self.radice)})):
            o = orale.Orale(Finto(), Studio(lambda *a: None), eventi.append)
            o.apri()
            self.assertEqual(fino_a("scelta")["da_leggere"], ["domande orale"])  # "temporale" non è una raccolta
            o.leggi()
            scelta = fino_a("scelta")
            self.assertEqual(risposte, ["pagina"])  # due pagine uguali si leggono una volta
            self.assertEqual([(a["nome"], a["quante"], a["a_voce"], a["esito"]) for a in scelta["argomenti"]], [("Altro", 4, 3, None), ("Moto", 2, 2, None)])
            o.comincia(None)
            d = fino_a("domanda")
            self.assertEqual((d["n"], d["di"]), (1, 3))
            self.assertTrue(o.rispondi("uno sbaglio"))
            self.assertFalse(o.rispondi("troppo presto"))
            self.assertEqual(fino_a("rincalzo")["testo"], "E perché?")
            self.assertTrue(o.rispondi("ancora"))
            fino_a("domanda")  # il primo giudizio è ancora in corso e lascia il posto
            self.assertTrue(o.rispondi("giusto"))
            fino_a("rincalzo")
            attesa.set()
            self.assertTrue(o.rispondi("sì"))
            self.assertEqual(fino_a("domanda")["n"], 3)
            o.indizio()
            fino_a("indizio")
            self.assertTrue(o.non_so())
            voci = fino_a("resoconto")["voci"]
            self.assertEqual(len(voci), 3)
            fine = time.time() + 5
            while any(p["stato"] != "fatta" for p in o.prove) and time.time() < fine:
                time.sleep(0.01)
            with o.stato:  # l'ultimo giudizio finisce di scrivere la sua scheda
                pass
            self.assertEqual([(p["bene"], p["muto"]) for p in o.prove], [(False, False), (True, False), (False, True)])
            self.assertEqual(set(giudizi), {"a_fondo"})
            self.assertEqual(fondi, {("veloce", False), ("a_fondo", True)})  # solo i giudizi lasciano il posto a chi aspetta
            self.assertEqual(o._storia().get("mute", {}).get("Fisica", {}).keys() - {"zebra"}, set())  # nelle slide non c'è: non si chiede
            self.assertEqual({s["id"] for s in ripasso.leggi()}, {o.prove[0]["id"], o.prove[2]["id"]})
            self.assertIn("così [p. ", ripasso.leggi()[0]["commento"])
            o.decide(o.prove[0]["id"], True)  # l'ultima parola è dello studente
            self.assertEqual([s["id"] for s in ripasso.leggi()], [o.prove[2]["id"]])
            o.termina()
            self.assertFalse(o.attivo)
            o.apri()
            self.assertIn("argomenti", fino_a("scelta"))  # la raccolta non è cambiata: non si rilegge
            attesa.clear()
            o.comincia("Moto")
            domanda = fino_a("domanda")["raccolta"]
            o.rispondi("uno sbaglio")
            fino_a("rincalzo")
            o.rispondi("ancora")
            o.termina()
            o.termina()  # si esce mentre sta ancora valutando: la risposta arriva lo stesso al ripasso
            self.assertTrue(o.impegnato and not o.attivo)
            attesa.set()
            fine = time.time() + 5
            while o.impegnato and time.time() < fine:
                time.sleep(0.01)
            self.assertIn(orale.codice("Fisica", domanda), {s["id"] for s in ripasso.leggi()})
            self.assertEqual(len(ripasso.leggi()), len({s["domanda"] for s in ripasso.leggi()}))  # la stessa domanda non fa due schede

    def test_lavoro_di_fondo_lascia_il_posto(self):
        motore, entrato, giri = Motore(), threading.Event(), []

        def manda(messaggi, ragionamento, ferma, *_a, **_k):
            giri.append(messaggi[0]["content"])
            if messaggi[0]["content"] == "fondo":
                entrato.set()
                ferma.wait(5)
            yield "testo", "ok"
        with patch.object(motore, "_manda", manda), patch.object(motore, "_accendi"):
            ferma = threading.Event()
            threading.Timer(0.2, ferma.set).start()
            self.assertEqual(motore.decidi("fondo", ferma, "s", fondo=True), "")  # a modello spento aspetta e non lo accende
            self.assertEqual(giri, [])
            motore.server, ferma = Mock(), threading.Event()
            lavoro = threading.Thread(target=motore.decidi, args=("fondo", ferma, "s"), kwargs={"fondo": True})
            lavoro.start()
            self.assertTrue(entrato.wait(5))
            self.assertEqual(motore.decidi("domanda", threading.Event(), "s"), "ok")
            lavoro.join(5)
            self.assertTrue(ferma.is_set())  # chi lo ha chiesto sa di doverlo rifare
            self.assertEqual((giri, motore.urgenti, motore.di_fondo), (["fondo", "domanda"], 0, None))
        motore.server = None
        motore.chiudi()
        with self.assertRaises(Occupato):
            motore.decidi("tardi", threading.Event(), "s")

    def test_orale_ordine_e_pulizia(self):
        r = {"argomenti": ["A", "B"], "domande": [{"testo": t, "argomento": a, "disegno": d} for t, a, d in
                                                  (("a1", "A", False), ("a2", "A", False), ("b1", "B", False), ("b2", "B", True), ("p", orale.PERSONALE, False))]}
        ordine = [d["testo"] for d in orale.in_ordine(r, {"b1": {"bene": True}}, None)]
        self.assertEqual((sorted(ordine[:2])[1], sorted(ordine)), ("b1", ["a1", "a2", "b1"]))  # misto: prima un argomento per volta
        self.assertEqual([d["testo"] for d in orale.in_ordine(r, {"a1": {"bene": False}}, "A")], ["a2", "a1"])
        self.assertEqual(orale.in_ordine(r, {}, "B", {"b1"}), [])
        for prima, dopo in (("Bene. Mi dica: perché?", "Mi dica: perché?"), ("Molto bene, e allora?", "E allora?"), ("No, perché?", "Perché?"),
                            ("Non è bene?", "Non è bene?"), ("Quando vale?", "Quando vale?")):
            self.assertEqual(orale.senza_commento(prima), dopo)
        self.assertEqual([orale.barre_rotte(t) for t in (r'{"a": "$\\frac$ e \n"}', r'{"a": "$\frac$"}', r'{"a": "\\\\rho"}', r'{"a": "\\\rho"}')], [False, True, False, True])
        falso = {"slide": [], "errori": [{"contraddice": False}], "manca": ["x"], "esito": "male"}
        self.assertEqual((orale.ripulito(falso)["esito"], orale.ripulito(falso)["errori"]), ("in parte", []))
        self.assertEqual(orale.ripulito({**falso, "esito": "bene"})["manca"], [])
        self.assertEqual(orale.ripulito({**falso, "esito": "bene"}, muto=True)["esito"], "male")
        archivio = self.archivio(self.radice, C={"a.pdf": ["Uno"], "b.pdf": ["Due"]})
        archivio.aggiorna()
        a, b = (d.pagine[0] for d in archivio.documenti)
        with patch("soki.orale.materiale", lambda pagine, documenti, massimo: (documenti.append(a.documento.nome), ("testo", ["p. 1"]))[1]):
            self.assertIs(orale.in_testo([a, b], [])[1]["p. 1"], a)  # b non ci stava: non deve prendere il posto di a

    def test_ripasso_a_distanza_di_giorni(self):
        oggi = date(2026, 12, 27)

        def tra(giorni):
            return [s["id"] for s in ripasso.da_fare(oggi + timedelta(days=giorni))]
        with patch.object(memoria, "MEMORIA", self.radice / "m"):
            self.assertEqual(ripasso.leggi(), [])
            ripasso.aggiungi({"id": "a"}, oggi)
            ripasso.aggiungi({"id": "b"}, oggi)
            ripasso.aggiungi({"id": "a"}, oggi)  # segnata due volte: resta una
            self.assertEqual((tra(0), sorted(tra(1)), len(ripasso.leggi())), ([], ["a", "b"], 2))
            self.assertEqual(ripasso.esito("a", True, oggi), 3)
            self.assertEqual((tra(2), tra(3)), (["b"], ["b", "a"]))  # prima quella rimasta indietro
            self.assertEqual(ripasso.esito("a", False, oggi), 1)
            self.assertEqual([ripasso.esito("a", True, oggi) for _ in range(5)], [3, 7, 14, 30, None])
            self.assertEqual([s["id"] for s in ripasso.leggi()], ["b"])
            self.assertIsNone(ripasso.esito("mai vista", True, oggi))
            ripasso.togli("b")
            self.assertEqual(ripasso.leggi(), [])
            (memoria.MEMORIA / "ripasso.json").write_text("[{", encoding="utf-8")
            self.assertEqual(ripasso.leggi(), [])
            self.assertTrue((memoria.MEMORIA / "ripasso.rovinato").exists())  # non si perde

    def test_giudizio_dello_studente(self):
        eventi = []
        with patch.object(memoria, "MEMORIA", self.radice / "m"):
            studio = Studio(lambda n, v=None: eventi.append((n, v)))
            studio.pagina_ora = {"file": self.radice / "a.pdf", "numero": 2, "chiave": "x", "corso": "c"}
            voci = []
            for i, domanda in enumerate(("Interrogami", "è lineare", "e perché?", "Interrogami", "Spiegamelo semplice")):
                voci.append({"id": str(i), "domanda": domanda, "risposta": f"r{i}"})
                studio.concluso(voci[-1], voci)
            self.assertEqual([v.get("ripasso", False) for v in voci], [False, True, False, False, False])
            studio.giudica("1", False)
            scheda, = ripasso.leggi()
            self.assertEqual((scheda["domanda"], scheda["tua"], scheda["commento"], scheda["pagina"]), ("r0", "è lineare", "r1", 2))
            self.assertEqual(memoria.leggi("x")[1]["giudizio"], "rivedere")
            self.assertIsNone(studio.slide_ripasso("1"))  # il PDF non c'è più: niente immagine, nessun errore
            studio.giudica("1", True)  # si può cambiare idea
            self.assertEqual((ripasso.leggi(), voci[1]["giudizio"]), ([], "sapevo"))
            self.assertIn(("ripasso", 0), eventi)
            for i, v in enumerate(({"domanda": "Interrogami"}, {"domanda": "che intendi?", "citazione": "r"}, {"domanda": "la mia risposta"}), 5):
                voci.append({"id": str(i), "risposta": f"r{i}", **v})
                studio.concluso(voci[-1], voci)
            self.assertEqual([v.get("ripasso", False) for v in voci[5:]], [False, False, True])  # chiedere di un pezzo non è rispondere
            studio.giudica("7", False)
            self.assertEqual(ripasso.leggi()[0]["domanda"], "r5")

    def test_cartella_che_cambia(self):
        a = self.archivio(self.radice, Controlli={"uno.pdf": ["Pendolo semplice"]})
        a.aggiorna()
        primo = a.documenti[0]
        self.archivio(self.radice, Analisi={"due.pdf": ["Serie Fourier"], "rotto.pdf": ["x"]})
        letto = a.documenti
        with patch("soki.corso.leggi", side_effect=lambda f: 1 / 0 if f.name == "rotto.pdf" else ["Serie Fourier"]):
            a.aggiorna()
        self.assertIsNot(a.documenti, letto)
        self.assertIn(primo, a.documenti)  # ciò che non è cambiato non viene riletto
        self.assertEqual(a.riassunto(), "Analisi: 1 PDF, Controlli: 1 PDF. 2 pagine senza testo: le leggo quando non mi chiedi niente. Non leggibili: Analisi/rotto.pdf.")
        (self.radice / "Analisi" / "rotto.pdf").unlink()
        (self.radice / "Controlli" / "uno.pdf").unlink()
        a.aggiorna()
        self.assertEqual([d.nome for d in a.documenti], ["Analisi/due.pdf"])
        # una copia altrove vale come quella della cartella
        copia = self.radice.parent / "Downloads"
        copia.mkdir()
        (copia / "due.pdf").write_text("Serie Fourier", encoding="utf-8")
        self.assertEqual(a.aggiorna(copia / "due.pdf").nome, "Analisi/due.pdf")

    def lettore(self, risposta, **cartelle):
        """Un Lettore su una cartella finta. `risposta(ferma)` fa le veci del modello."""
        a = self.archivio(self.radice, **cartelle)
        a.aggiorna()
        motore = SimpleNamespace(server=SimpleNamespace(nostro=True), ultima=float("-inf"), chieste=0)

        def decidi(domanda, ferma, sistema, fondo, **k):
            self.assertTrue(fondo)
            motore.chieste += 1
            return risposta(ferma)
        motore.decidi = decidi
        detti = []
        return scansioni.Lettore(motore, SimpleNamespace(archivio=a, davanti=None), avvisa=detti.append, smesso=lambda: detti.append("smesso")), a, motore, detti

    def test_scansioni_lette_una_volta_e_poi_trovate(self):
        lungo = "Il margine di fase misura quanto ritardo sopporta un anello prima di diventare instabile"
        with patch("soki.scansioni.immagine", return_value=png(1, 1, bytes(4))):
            l, a, motore, detti = self.lettore(lambda ferma: "Luogo delle radici\nFigura: asintoti del luogo", Controlli={"slide.pdf": [lungo, "Titolo"]})
            self.assertEqual(a.collegate(None, "asintoti"), [])
            self.assertEqual([p.numero for p in l.mancano()], [2])  # quella con il testo non serve guardarla
            l.passo()
            self.assertTrue(l.impegnato)
            l.passo()
            self.assertEqual((l.impegnato, motore.chieste, detti), (False, 1, ["smesso", "Ho letto una pagina senza testo: ora la trovo con la ricerca."]))
            trovata = a.collegate(None, "asintoti")[0]
            self.assertEqual((trovata.numero, trovata.testo), (2, "Titolo"))  # la pagina si riconosce ancora dal testo del PDF
            self.assertIn("(letta da un'immagine: può avere errori)\nLuogo delle radici", materiale([trovata], [], 5000)[0])
            nuovo = Archivio(self.radice)  # al prossimo avvio è già letta
            nuovo.aggiorna()
            self.assertEqual(len(nuovo.collegate(None, "asintoti")), 1)
            self.assertNotIn("senza testo", nuovo.riassunto())

    def test_scansioni_quando_si_puo(self):
        def interrotta(ferma):
            ferma.set()
            return "a met"
        with patch("soki.scansioni.immagine", return_value=png(1, 1, bytes(4))):
            l, a, motore, detti = self.lettore(interrotta, Analisi={"a.pdf": ["Uno"]}, Reti={"b.pdf": ["Due"]})
            l.passo()
            self.assertEqual((motore.chieste, len(l.mancano())), (1, 2))  # interrotta da una domanda: resta da leggere
            l.studio.davanti = (self.radice / "Reti" / "b.pdf", 1)
            self.assertEqual([p.documento.materia for p in l.mancano()], ["Reti", "Analisi"])
            motore.ultima = time.monotonic()  # si è appena risposto: il modello deve ricordarsi la slide
            l.passo()
            self.assertEqual((motore.chieste, l.impegnato), (1, False))
            motore.ultima, motore.server.nostro = float("-inf"), False  # programma esterno: solo se lo si chiede
            l.passo()
            self.assertEqual(motore.chieste, 1)
            l.attesi = {"Analisi/a.pdf"}
            self.assertEqual(l.mancano()[0].documento.materia, "Analisi")
            l.passo()
            self.assertEqual(motore.chieste, 2)

    def test_scansioni_errori_e_pagine_bianche(self):
        with patch("soki.scansioni.immagine", return_value=png(1, 1, bytes(4))):
            l, a, motore, detti = self.lettore(lambda ferma: 1 / 0, Reti={"b.pdf": ["Uno", "Due", "Tre", "Quattro", "Cinque"]})
            for _ in range(6):
                l.passo()
            self.assertEqual((motore.chieste, l.mancano()), (3, []))  # dopo tre errori di fila smette
            l, a, motore, detti = self.lettore(lambda ferma: "VUOTA", Vuoti={"c.pdf": [""]})
            l.studio.archivio.documenti = [d for d in a.documenti if d.materia == "Vuoti"]
            l.passo()
            self.assertEqual((l.mancano(), a.collegate(None, "vuota")), ([], []))
        self.assertEqual(scansioni.ripulita("```latex\nCiao\n```"), "Ciao")
        self.assertEqual(scansioni.ripulita("Inizio\n" + "a a\n" * 50 + "fine"), "Inizio\na a\nfine")

    def test_mappa_nuova_aspetta_le_scansioni(self):
        eventi, giri = [], [["p1", "p2"], ["p1", "p2"], ["p2"], []]
        lettore = SimpleNamespace(attesi={"altro"}, mancano=lambda nomi: giri.pop(0))
        t = traccia.Traccia(None, None, eventi.append, lettore)
        t._aspetta_scansioni([SimpleNamespace(nome="d")])
        self.assertEqual([e["testo"] for e in eventi], ["Leggo le pagine senza testo (1 di 2)…", "Leggo le pagine senza testo (2 di 2)…"])
        self.assertEqual(lettore.attesi, {"altro"})
        giri[:], t.annullata = [["p1"]], True
        with self.assertRaises(lavoro.Annullato):
            t._aspetta_scansioni([SimpleNamespace(nome="d")])

    def test_quali_domande_possono_essere_richieste_di_aprire(self):
        for si in ("apri la lezione 3", "Aprimi il pdf sulla stabilità", "puoi aprirmi reti 7?", "Mi riapri le slide di prima?", "aprimelo",
                   "adesso vorrei per favore aprire il pdf di OSI", "apri CAT parte 5 su chrome", "aprimi OSI nel browser"):
            self.assertTrue(apri.possibile(si), si)
        for no in ("che cos'è un sistema aperto?", "quando il circuito è aperto la lezione dice che i = 0?", "come si scrive un socket che apre la porta 80?",
                   "copri questa parte", "spiegami la pagina"):
            self.assertFalse(apri.possibile(no), no)

    def test_scelta_del_pdf_controllata(self):
        a = self.archivio(self.radice, Controlli={"p1.pdf": ["Introduzione", "Forma di Jordan autovalori"], "p2.pdf": ["Stabilità"]},
                          Reti={"osi.pdf": ["Livelli OSI"]})
        a.aggiorna()
        documenti, testo = apri.richiesta(a, "aprimi la pagina sulla forma di Jordan", (self.radice / "Reti" / "osi.pdf", 1), "ne parla la p. 2")
        self.assertEqual([d.nome for d in documenti], ["Controlli/p1.pdf", "Controlli/p2.pdf", "Reti/osi.pdf"])
        for pezzo in ("- Controlli/p1.pdf (2 pagine): Introduzione", "[Controlli/p1.pdf, pagina 2] Forma di Jordan", "APERTO Reti/osi.pdf, pagina 1", "ne parla la p. 2"):
            self.assertIn(pezzo, testo)

        def letta(*scelte, si=True):
            esito = apri.leggi(json.dumps({"apri": si, "scelte": [{"file": f, "pagina": p} for f, p in scelte]}), documenti)
            return esito and [(d.nome, p) for d, p in esito]
        self.assertIsNone(letta(si=False))
        self.assertEqual(letta(("Controlli/p1.pdf", 2), ("Controlli/p1.pdf", 2), ("Controlli/p2.pdf", 0)), [("Controlli/p1.pdf", 2), ("Controlli/p2.pdf", None)])
        self.assertEqual(letta(("Reti/osi.pdf", 99), ("altro.pdf", 1), (1, 1), (None, 1)), [("Reti/osi.pdf", None)])  # pagine e file che non esistono
        for rotto in ("", "non so", "{}", '{"apri": true, "scelte": [3]}', "[1]"):
            self.assertEqual(apri.leggi(rotto, documenti), [], rotto)
        with patch.object(apri, "QUANTI", 1):  # con troppi PDF restano quelli che c'entrano
            self.assertEqual([d.nome for d in apri.richiesta(a, "apri osi")[0]], ["Reti/osi.pdf"])

    def test_apre_il_pdf_o_risponde(self):
        self.archivio(self.radice, Reti={"6 osi.pdf": ["Livelli OSI", "Trasporto"], "7 servizi.pdf": ["Servizi"]})
        eventi, risposte, aperti = [], [], []

        class Finto:
            def decidi(self, *a, **k):
                return risposte.pop(0)

            def chiedi(self, *a, **k):
                yield "testo", "Eccoti la risposta"
                yield "fine", "stop"
        with (patch("soki.studio.memoria.impostazioni", lambda **k: {"cartella": str(self.radice)}),
              patch("soki.studio.apri.nel_browser", lambda *a: aperti.append(a)), patch("soki.studio.finestra_attiva", lambda: 7),
              patch("soki.studio.pdf_aperto", lambda *a: visto)):
            studio = Studio(lambda n, v=None: eventi.append((n, v)))
            d = Dialogo(Finto(), studio.invia, "s", (), lambda q: "", None, apre=lambda q, f: studio.apre(d.motore, d, q, f))

            def chiedi(*scelte, si=True):
                risposte.append(json.dumps({"apri": si, "scelte": [{"file": f, "pagina": p} for f, p in scelte]}))
                eventi.clear()
                self.assertTrue(d.chiedi("apri la lezione"))
                fine = time.time() + 5
                while (d.occupata or eventi[-1:] != [("occupata", False)]) and time.time() < fine:
                    time.sleep(0.01)
            osi = self.radice / "Reti" / "6 osi.pdf"
            chiedi(("Reti/6 osi.pdf", 2))
            self.assertEqual(aperti, [(osi, 2)])
            self.assertIn(("stato", "Aperto: 6 osi, p. 2."), eventi)
            self.assertNotIn("domanda", dict(eventi))  # non entra nella conversazione
            visto = osi, 1  # il browser non è ancora arrivato alla pagina
            studio.segui()
            self.assertIsNotNone(studio.atteso)
            visto = osi, 2
            self.assertTrue(studio.segui())
            self.assertEqual((studio.finestra, studio.atteso), (7, None))
            chiedi(("Reti/6 osi.pdf", 0), ("Reti/7 servizi.pdf", 0))
            self.assertIn(("scelte", [{"nome": "Reti/6 osi.pdf", "pagina": None}, {"nome": "Reti/7 servizi.pdf", "pagina": None}]), eventi)
            chiedi()
            self.assertIn("Non trovo un PDF", dict(eventi)["stato"])
            studio.apri_pdf("C:/Windows/altro.pdf")  # solo i PDF conosciuti
            self.assertEqual(len(aperti), 1)
            risposte.append('{"apri": false, "scelte": []}')
            d.chiedi("apri una parentesi sul livello di trasporto")
            fine = time.time() + 5
            while not d.voci and time.time() < fine:
                time.sleep(0.01)
            self.assertEqual(d.voci[0]["domanda"], "apri una parentesi sul livello di trasporto")

    def test_albero_della_cartella(self):
        self.archivio(self.radice, Reti={"a.pdf": ["x"]})
        (self.radice / "Reti" / "Esami").mkdir()
        (self.radice / "Reti" / "Esami" / "b.pdf").write_text("y", encoding="utf-8")
        (self.radice / "Reti" / "note.txt").write_text("z", encoding="utf-8")
        aperti = []
        with (patch("soki.studio.memoria.impostazioni", lambda **k: {"cartella": str(self.radice)}),
              patch("soki.studio.apri.nel_browser", lambda *a: aperti.append(a))):
            studio = Studio(lambda *a: None)
            atteso = {"nome": "Corsi", "file": ["Reti/a.pdf", "Reti/Esami/b.pdf"], "tagliata": False, "aperto": None}
            self.assertEqual(studio.albero(), atteso)
            studio.apri_pdf("Reti/Esami/b.pdf")  # anche se non è ancora stato letto
            self.assertEqual(aperti, [(self.radice / "Reti" / "Esami" / "b.pdf", None)])
            studio.davanti = self.radice / "Reti" / "a.pdf", 3
            self.assertEqual(studio.albero()["aperto"], "Reti/a.pdf")
            studio.archivio.cartella = None
            self.assertIsNone(studio.albero())

    def mappa_di_prova(self, **file):
        """Un archivio con un corso solo, "Reti", e la memoria in una cartella a parte."""
        finta = patch.object(memoria, "MEMORIA", self.radice.parent / "memoria")
        finta.start()
        self.addCleanup(finta.stop)
        a = self.archivio(self.radice, Reti={f"{n}.pdf": testi for n, testi in file.items()})
        a.aggiorna()
        return a

    def test_mappa_ogni_slide_in_una_parte_sola(self):
        dati = {"argomenti": [{"nome": "  Primo  argomento ", "parti": [{"nome": "x", "mio": True, "slide": [["a", 1, 3]]}, {"nome": "y", "slide": [["a", 2, 9], ["b", 0, 1]]},
                                                                        {"nome": "vuota", "slide": [["a", 1, 2], ["ignoto", 1, 5]]}]}],
                "fuori": [{"nome": "", "slide": [["b", 1, 2]]}]}
        self.assertEqual(mappa.ripulita(dati, {"a": 4, "b": 2}), {
            "argomenti": [{"nome": "Primo argomento", "parti": [{"nome": "x", "mio": True, "slide": [["a", 1, 3]]}, {"nome": "y", "slide": [["a", 4, 4], ["b", 1, 1]]}]}],
            "fuori": [{"nome": "Senza nome", "slide": [["b", 2, 2]]}]})

    def test_mappa_nomi_brevi_dei_pdf(self):
        nomi = ["R/3 - Modelli 26.pdf", "R/6 - OSI 26.pdf", "R/6 bis no - Internet 26.pdf", "C/CAT_parte2a_stato_2026_09_14.pdf", "R/Esercizi.pdf"]
        self.assertEqual(list(mappa.sigle(nomi).values()), ["3", "6", "6 bis", "2a", "Esercizi"])
        self.assertEqual(list(mappa.sigle(["R/1 - a.pdf", "S/1 - b.pdf"]).values()), ["1 - a", "1 - b"])  # lo stesso numero due volte non distingue

    def test_mappa_segue_i_pdf_che_cambiano(self):
        testi = ["Indice", "Socket", "Porte", "Datagrammi", "Connessioni", "Chiusura"]
        a = self.mappa_di_prova(a=[f"{t} {i}" for i, t in enumerate(testi, 1)], domande=["Che cos'è?"])
        self.assertIsNone(mappa.apri("Reti", a.documenti))
        self.assertFalse(mappa.salva("Reti", [], []))
        n = "Reti/a.pdf"
        mappa.crea("Reti", [d for d in a.documenti if d.nome == n], [{"nome": "Socket", "parti": [{"nome": "Basi", "slide": [[n, 2, 3]]}, {"nome": "Tipi", "mio": True, "slide": [[n, 4, 6]]}]}],
                   [{"nome": "Indici", "slide": [[n, 1, 1]]}])
        ora = mappa.apri("Reti", a.documenti)
        self.assertEqual(ora["file"], [{"nome": n, "sigla": "a", "quante": 6, "manca": False}])
        self.assertEqual(ora["esclusi"], ["Reti/domande.pdf"])  # una raccolta di domande non è materia da studiare

        # una slide in più dentro "Tipi", una tra due parti, e il numero di pagina stampato che cambia su tutte le altre; il file cambia nome
        nuovi = ["Indice", "Socket", "Porte", "Sommario", "Datagrammi", "Esempio", "Connessioni", "Chiusura"]
        (self.radice / "Reti" / "a.pdf").unlink()
        a = self.archivio(self.radice, Reti={"b.pdf": [f"{t} {i}" for i, t in enumerate(nuovi, 1)]})
        a.aggiorna()
        ora, b = mappa.apri("Reti", a.documenti), "Reti/b.pdf"
        self.assertEqual([(p["nome"], p["slide"]) for p in ora["argomenti"][0]["parti"]], [("Basi", [[b, 2, 3]]), ("Tipi", [[b, 5, 8]])])  # la 4 è da assegnare
        self.assertEqual([f["nome"] for f in ora["file"]], [b])
        self.assertTrue(ora["argomenti"][0]["parti"][1]["mio"])

        # un PDF tolto non porta via le correzioni, finché non lo decide lo studente
        (self.radice / "Reti" / "b.pdf").unlink()
        a.aggiorna()
        ora = mappa.apri("Reti", a.documenti)
        self.assertTrue(ora["file"][0]["manca"])
        self.assertEqual(len(ora["argomenti"][0]["parti"]), 2)
        mappa.dimentica("Reti", b)
        mappa.includi("Reti", "Reti/domande.pdf")
        ora = mappa.apri("Reti", a.documenti)
        self.assertEqual((ora["argomenti"][0]["parti"], ora["esclusi"], ora["file"][0]["quante"]), ([], [], 1))

    def test_mappa_salva_le_correzioni(self):
        a, n = self.mappa_di_prova(a=["Uno", "Due", "Tre"]), "Reti/a.pdf"
        mappa.crea("Reti", a.documenti, [{"nome": "A", "parti": [{"nome": "x", "slide": [[n, 1, 3]]}]}], [])
        nuovi = [{"nome": "B", "mio": True, "parti": [{"nome": "x", "slide": [[n, 1, 2]]}]}]
        self.assertTrue(mappa.salva("Reti", nuovi, [{"nome": "y", "slide": [[n, 3, 3]]}]))
        ora = mappa.apri("Reti", a.documenti)
        self.assertEqual((ora["argomenti"], ora["fuori"]), (nuovi, [{"nome": "y", "slide": [[n, 3, 3]]}]))

    def test_mappa_del_corso_che_si_sta_guardando(self):
        a = self.mappa_di_prova(a=["Uno", "Due"])
        self.archivio(self.radice, Controlli={"c.pdf": ["Poli"]})
        with patch("soki.studio.memoria.impostazioni", lambda **k: {"cartella": str(self.radice)}):
            studio = Studio(lambda *a: None)
            self.assertEqual(studio.mappa(), {"corsi": ["Controlli", "Reti"], "corso": "Controlli", "qui": None, "mappa": None, "pagine": 1, "mute": 1})
            mappa.crea("Reti", a.documenti, [], [])
            self.assertEqual(studio.mappa()["corso"], "Reti")  # se non si guarda niente, un corso che la mappa ce l'ha
            studio.davanti = self.radice / "Controlli" / "c.pdf", 1
            ora = studio.mappa()
            self.assertEqual((ora["corso"], ora["qui"]), ("Controlli", ["Controlli/c.pdf", 1]))
            self.assertEqual(studio.mappa("Reti")["corso"], "Reti")
            studio.archivio.cartella = None
            self.assertIsNone(studio.mappa())

    def test_mappa_nuova_confini_tra_le_parti(self):
        testi = {1: "Corso di Reti", 2: "Socket\nuna", 3: "Porte (1)\nx", 4: "Porte (2)\ny", 5: "Porte (3)", 6: "Addio"}
        parti = [(1, "Corso", "copertina"), (2, "Socket", "da studiare"), (4, "Porte", "da studiare"), (5, "Porte", "da studiare"), (6, "Fine", "da studiare")]
        self.assertEqual([(p["nome"], p["da"], p["a"]) for p in traccia.unisci(parti, testi, 7)],
                         [("Copertine", 1, 1), ("Socket", 2, 2), ("Porte", 3, 5), ("Fine", 6, 7)])  # "Porte" cominciava una slide tardi ed era ripetuta
        self.assertEqual(sorted(["10 - b", "2 - a", "2 - A bis"], key=traccia.naturale), ["2 - a", "2 - A bis", "10 - b"])

    def test_mappa_nuova_pdf_lungo_e_copertina_sospetta(self):
        a = self.mappa_di_prova(a=[f"Tema{chr(65 + i // 10)}{'z' * (i % 10)} contenuto{chr(65 + i % 26)}{i}" for i in range(100)])
        viste = []

        def chiama(testo, formato, tetto):
            pagine = formato["json_schema"]["schema"]["properties"]["parti"]["items"]["properties"]["da"]["enum"]
            viste.append((pagine[0], pagine[-1]))
            if pagine[0] == 1:  # si ferma alla copertina, come a volte fa davvero
                return {"parti": [{"da": 1, "tipo": "copertina", "nome": "Copertina"}]}
            return {"parti": [{"da": p, "tipo": "da studiare", "nome": f"Parte {p}"} for p in pagine if p == pagine[0] or p % 10 == 1]}
        parti = traccia.dividi(chiama, a.documenti[0])
        self.assertEqual(viste, [(1, 40), (2, 40), (31, 70), (61, 100)])  # l'ultima parte di ogni finestra si rilegge con il seguito
        self.assertEqual([(p["da"], p["a"]) for p in parti], [(1, 1), (2, 10), *((n, n + 9) for n in range(11, 100, 10))])
        self.assertEqual(parti[0]["nome"], "Copertine")

    def test_mappa_nuova_dal_corso_alla_memoria(self):
        self.mappa_di_prova(**{"2 - b": ["Titolo", "Porte"], "10 - a": ["Socket", "Datagrammi"], "domande": ["Che cos'è?"], "tema": ["Esercizio"]})
        eventi, chieste, interrotto = [], [], []

        class Finto:
            server, voluto, guasto = True, True, True

            def decidi(self, testo, ferma, sistema, formato, fondo, tetto, **k):
                campi = formato["json_schema"]["schema"]["properties"]
                chieste.append(testo)
                if not interrotto:  # arriva una domanda dello studente: la richiesta va rifatta
                    interrotto.append(ferma.set())
                    return "{"
                if "parti" in campi:
                    if "10 - a" in testo and self.guasto:
                        self.guasto = False
                        raise Occupato("Collegamento interrotto")
                    pagine = campi["parti"]["items"]["properties"]["da"]["enum"]
                    return json.dumps({"parti": [{"da": p, "tipo": "copertina" if "Titolo" in testo and p == 1 else "da studiare", "nome": f"P{p}"} for p in pagine]})
                scelte = campi["1"].get("enum")
                if scelte == ["lezione", "altro"]:
                    return json.dumps({k: "altro" if f"{k}. tema.pdf" in testo else "lezione" for k in campi})
                return json.dumps({k: "nuovo" if scelte else f"Nome {k}" for k in campi})
        with patch("soki.studio.memoria.impostazioni", lambda **k: {"cartella": str(self.radice)}):
            studio = Studio(lambda *a: None)
            t = traccia.Traccia(Finto(), studio, eventi.append)
            self.assertTrue(t.comincia("Reti"))
            t.lavoro.join(5)
            self.assertEqual(eventi[-1], {"corso": "Reti", "errore": "Collegamento interrotto"})
            self.assertIsNone(studio.mappa("Reti")["mappa"])
            self.assertEqual(chieste[0], chieste[1])
            quante = sum("«2 - b»" in c and "una per riga" in c for c in chieste)
            self.assertTrue(t.comincia("Reti"))
            t.lavoro.join(5)
            self.assertEqual(sum("«2 - b»" in c and "una per riga" in c for c in chieste), quante)  # già diviso: non si rilegge
            self.assertEqual(eventi[-1], {"corso": "Reti", "pronta": True})
            self.assertEqual([e["fatto"] for e in eventi if "fatto" in e][-4:], sorted(e["fatto"] for e in eventi if "fatto" in e)[-4:])
            m = studio.mappa("Reti")["mappa"]
            self.assertEqual([(a["nome"], [p["slide"] for p in a["parti"]]) for a in m["argomenti"]],
                             [("Nome 1", [[["Reti/2 - b.pdf", 2, 2]]]), ("Nome 2", [[["Reti/10 - a.pdf", 1, 1]], [["Reti/10 - a.pdf", 2, 2]]])])
            self.assertEqual(m["fuori"], [{"nome": "Copertine", "slide": [["Reti/2 - b.pdf", 1, 1]]}])
            self.assertEqual(sorted(m["esclusi"]), ["Reti/domande.pdf", "Reti/tema.pdf"])
            self.assertFalse(t.comincia("Reti"))  # la mappa c'è: le correzioni non si toccano

    def test_mappa_nuova_capitoli_uniti_tra_le_lezioni(self):
        def pdf(nome, pagine):
            return SimpleNamespace(nome=f"Reti/{nome}.pdf", file=Path(f"{nome}.pdf"), pagine=[None] * pagine)

        def parti(*nomi):
            return [{"nome": n, "tipo": "da studiare", "da": i, "a": i} for i, n in enumerate(nomi, 1)]
        massimi = []

        def chiama(testo, formato, tetto):
            campi = formato["json_schema"]["schema"]["properties"]
            if "capitoli" in campi:
                massimi.append(campi["capitoli"]["maxItems"])
                return {"capitoli": [{"da": 3, "nome": "Nomi"}, {"da": 1, "nome": "Clienti"}]}
            if "enum" in campi["1"]:
                self.assertEqual(campi["1"]["enum"], ["nuovo"])
                return {"1": "nuovo", "2": "nuovo", "3": "2", "4": "3"}  # il quarto si unisce al terzo, e con lui al secondo
            return {k: "Uguale" for k in campi}
        divisi = [(pdf("lunga", 60), parti("a", "b", "c", "d")), (pdf("corta", 4), parti("e", "f", "g", "h")), (pdf("vuota", 1), [{**parti("i")[0], "tipo": "copertina"}])]
        argomenti, fuori = traccia.raccogli(chiama, "Reti", divisi)
        self.assertEqual([(a["nome"], "".join(p["nome"] for p in a["parti"])) for a in argomenti], [("Clienti", "ab"), ("Nomi", "cdefgh")])  # nomi doppi: restano i provvisori
        self.assertEqual(fuori, [{"nome": "i", "slide": [["Reti/vuota.pdf", 1, 1]]}])
        self.assertEqual(massimi, [2, 2])  # mai più capitoli che coppie di parti

    def test_riassunto_parti_e_rimandi(self):
        d = SimpleNamespace(nome="Reti/a.pdf", pagine=[SimpleNamespace(numero=n, superata=n == 3) for n in range(1, 8)])
        m = {"file": [{"nome": "Reti/a.pdf"}], "fuori": [{"nome": "Copertine", "slide": [["Reti/a.pdf", 1, 1]]}],
             "argomenti": [{"parti": [{"nome": "Dopo", "slide": [["Reti/a.pdf", 5, 6]]}, {"nome": "Altrove", "slide": [["Reti/b.pdf", 1, 9]]}]},
                           {"parti": [{"nome": "Prima", "slide": [["Reti/b.pdf", 1, 1], ["Reti/a.pdf", 2, 3]]}, {"nome": "Ripetuta", "slide": [["Reti/a.pdf", 3, 3]]}]}]}
        parti = riassunto.nella_mappa(d, m)
        self.assertEqual(riassunto.utili(parti, d), [("Prima", [2]), (riassunto.LIBERE, [4, 7]), ("Dopo", [5, 6])])
        self.assertIsNone(riassunto.nella_mappa(SimpleNamespace(nome="Reti/c.pdf"), m))  # esclusa dalla mappa: la divide il modello
        self.assertEqual([len(g) for g in riassunto.gruppi(list(range(19)), 9)], [6, 6, 7])
        self.assertEqual(riassunto.pulito("- Uno [p. 3-5]\n- Due (p. 7).\n- Tre (p. 7) e poi [pp. 8–9][p. 2]"), "- Uno [p. 3, 4, 5]\n- Due [p. 7].\n- Tre (p. 7) e poi [p. 8, 9] [p. 2]")

    def test_riassunto_a_pezzi_e_ripreso(self):
        self.mappa_di_prova(a=["Copertina", "Uno", "Due"])
        eventi, chieste = [], []

        class Finto:
            server, voluto, guasto = True, True, True

            def decidi(self, domanda, ferma, sistema, formato, fondo, tetto, **k):
                if formato:
                    return json.dumps({"parti": [{"da": 1, "tipo": "copertina", "nome": "C"}, {"da": 2, "tipo": "da studiare", "nome": "Prima"},
                                                 {"da": 3, "tipo": "da studiare", "nome": "Seconda"}]})
                testo = domanda if isinstance(domanda, str) else "".join(c.get("text", "") for c in domanda[0]["content"])
                chieste.append(testo)
                if "«Seconda»" in testo and self.guasto:
                    self.guasto = False
                    raise Occupato("Collegamento interrotto")
                return "### Tutto\n- breve [p. 2]" if isinstance(domanda, str) else f"- voce {len(chieste)} [p. 2]"
        with patch("soki.studio.memoria.impostazioni", lambda **k: {"cartella": str(self.radice)}), patch("soki.riassunto.immagine", return_value=png(1, 1, bytes(4))):
            studio = Studio(lambda *a: None)
            ri = riassunto.Riassunti(Finto(), studio, eventi.append)
            self.assertEqual(ri.elenco()["lezioni"], [{"nome": "Reti/a.pdf", "slide": 3, "fatto": False, "iniziato": False}])
            ri.comincia("Reti/a.pdf")
            ri.lavoro.join(5)
            self.assertEqual(eventi[-1], {"lezione": "Reti/a.pdf", "errore": "Collegamento interrotto"})
            aperto = ri.apri("Reti/a.pdf")
            self.assertEqual((aperto["sezioni"], aperto["breve"]), ([{"nome": "Prima", "testo": "- voce 1 [p. 2]"}], ""))  # si può già leggere
            self.assertIn("[p. 2]\nUno", chieste[0])
            ri.comincia("Reti/a.pdf")
            ri.lavoro.join(5)
            self.assertEqual(eventi[-1], {"lezione": "Reti/a.pdf", "pronta": True})
            self.assertEqual(sum("«Prima»" in c for c in chieste), 1)  # riprende da dove era
            aperto = ri.apri("Reti/a.pdf")
            self.assertEqual(([s["nome"] for s in aperto["sezioni"]], aperto["breve"], aperto["cambiato"]), (["Prima", "Seconda"], "### Tutto\n- breve [p. 2]", False))
            self.assertTrue(ri.elenco("Reti")["lezioni"][0]["fatto"])
            pagina = ri.nel_browser("Reti/a.pdf", True).read_text(encoding="utf-8")
            self.assertIn("a.pdf#page=2", pagina)
            ri.motore.guasto = True  # rifarlo non toglie quello che c'è finché il nuovo non è finito
            ri.comincia("Reti/a.pdf")
            ri.lavoro.join(5)
            self.assertEqual(ri.apri("Reti/a.pdf")["breve"], "### Tutto\n- breve [p. 2]")
            (self.radice / "Reti" / "a.pdf").write_text("Copertina\fUno\fDue\fTre", encoding="utf-8")
            studio._aggiorna()
            self.assertTrue(ri.apri("Reti/a.pdf")["cambiato"])
            self.assertIsNone(ri.apri("Reti/z.pdf"))

    def test_spiego_controlla_le_citazioni(self):
        self.assertTrue(spiego.trovata("il server NON se ne accorge", "Il  server non\nse ne accòrge, mai"))
        self.assertTrue(spiego.trovata("il cliente [...] ritrasmette", "Prima il cliente aspetta, poi ritrasmette"))
        self.assertFalse(spiego.trovata("", "testo"))
        self.assertFalse(spiego.trovata("...", "testo"))
        testi = {"p. 1": "rami e poli", "p. 2": "asintoti", "p. 3": ""}
        punti = [{"punto": n, "citazione": c, "pagina": s} for n, c, s in (("a", "Rami e poli", "p. 1"), ("b", "asintoti", "p. 1"), ("c", "mai scritto", "p. 2"), ("d", "in una figura", "p. 3"))]
        punti = spiego.punti_buoni(punti, testi)
        self.assertEqual(punti, [{"testo": "a", "pagina": "p. 1"}, {"testo": "b", "pagina": "p. 2"}, {"testo": "d", "pagina": "p. 3"}])

        def e(parole, esito, consiglio=""):
            return {"parole": parole, "confronto": "", "esito": esito, "consiglio": consiglio}
        spiegazione = "I rami sono tanti quanti gli zeri. Vanno all'infinito."
        punti = [{"testo": r"i rami sono $\sum x$", "pagina": "p. 1"}] * 4
        esiti, altri = spiego.esiti_buoni({**numerati(e("tanti quanti gli zeri", "sbagliato", "sono i poli"), e("frase mai detta", "sbagliato", "no"), e("vanno all'infinito", "a metà", r"aggiungi $\bigcap x$"), e("", "detto", "x")),
                                           "altri_errori": [{"parole": "I rami sono tanti quanti gli zeri", "slide_dice": "doppione"}, {"parole": "Vanno all'infinito", "slide_dice": "alcuni"}, {"parole": "mai detto", "slide_dice": "no"}]}, punti, spiegazione)
        self.assertEqual(esiti, [{"esito": "sbagliato", "parole": "tanti quanti gli zeri", "consiglio": "Sono i poli"}, {"esito": "non detto", "parole": "", "consiglio": ""},
                                 {"esito": "a metà", "parole": "vanno all'infinito", "consiglio": ""}, {"esito": "detto", "parole": "", "consiglio": ""}])
        self.assertEqual(altri, [{"parole": "Vanno all'infinito", "slide": "alcuni"}])

    def test_spiego_dai_punti_al_ripasso(self):
        archivio = self.mappa_di_prova(a=["Copertina", "Il cliente ritrasmette", "Il server esegue"])
        mappa.crea("Reti", archivio.documenti, [{"nome": "Clienti", "parti": [{"nome": "Invii", "slide": [["Reti/a.pdf", 2, 3]]}]}], [])
        eventi, chieste = [], []

        class Finto:
            server, voluto = True, True

            def decidi(self, messaggi, ferma, sistema, formato, fondo, tetto, ragionamento="veloce", **k):
                chieste.append((messaggi, sistema, ragionamento))
                if "altri_errori" not in formato["json_schema"]["schema"]["properties"]:
                    return json.dumps({"punti": [{"punto": t, "citazione": t, "pagina": p} for t, p in (("Il cliente ritrasmette", "p. 2"), ("Il server esegue", "p. 3"))]})
                testo = messaggi[-1]["content"]
                return json.dumps({**numerati({"parole": "ritrasmette", "confronto": "", "esito": "detto", "consiglio": ""},
                                             {"parole": "dorme" if "dorme" in testo else "", "confronto": "", "esito": "sbagliato" if "dorme" in testo else "non detto", "consiglio": "esegue"}), "altri_errori": []})
        with patch("soki.studio.memoria.impostazioni", lambda **k: {"cartella": str(self.radice)}), patch("soki.spiego.immagine", return_value=png(1, 1, bytes(4))):
            studio = Studio(lambda *a: None)
            sp = spiego.Spiego(Finto(), studio, eventi.append)
            studio._aggiorna()
            studio.davanti = (studio.archivio.documenti[0].file, 1)  # la copertina non sta in nessun pezzo: vale il primo dopo
            d = sp.elenco()
            pezzo = d["capitoli"][0]["pezzi"][0]
            self.assertEqual((d["corso"], d["qui"], pezzo["nome"], pezzo["slide"], pezzo["detti"]), ("Reti", pezzo["id"], "Invii", [["Reti/a.pdf", 2], ["Reti/a.pdf", 3]], None))
            self.assertFalse(sp.confronta("Reti", pezzo["id"], "  "))

            def spiega(testo):
                self.assertTrue(sp.confronta("Reti", pezzo["id"], testo))
                sp.lavoro.join(5)
                self.assertEqual(eventi[-1], {"corso": "Reti", "pezzo": pezzo["id"], "pronta": True})
                return sp.apri("Reti", pezzo["id"])
            a = spiega("Il cliente ritrasmette e il server dorme")
            self.assertEqual([e["esito"] for e in a["esiti"]], ["detto", "sbagliato"])
            self.assertEqual([r for _, _, r in chieste], ["veloce", "a_fondo"])
            a = sp.ripassa("Reti", pezzo["id"], True)
            self.assertTrue(a["ripasso"])
            self.assertIn("- Il server esegue [p. 3]", ripasso.leggi()[0]["commento"])
            a = sp.decide("Reti", pezzo["id"], 1, True)
            self.assertEqual((a["esiti"][1]["esito"], a["esiti"][1]["prima"], a["ripasso"]), ("detto", "sbagliato", False))
            a = spiega("The client sends it again: ritrasmette, and that is what it does")
            self.assertEqual(len(chieste), 4)  # in un'altra lingua i punti si riscrivono
            self.assertIn("only in English", chieste[-1][1])
            a = spiega("The client sends it again: ritrasmette, and that is it")
            self.assertEqual(len(chieste), 5)  # altrimenti restano gli stessi
            a = sp.decide("Reti", pezzo["id"], 1, True)
            a = spiega("The client sends it again: ritrasmette, the end")
            self.assertEqual((a["esiti"][1]["esito"], a["esiti"][1]["prima"]), ("detto", "non detto"))  # la decisione dello studente resta
            self.assertEqual(sp.decide("Reti", pezzo["id"], 1, False)["esiti"][1]["esito"], "non detto")
            self.assertEqual(sp.elenco("Reti")["capitoli"][0]["pezzi"][0]["detti"], 1)
            self.assertIsNone(sp.apri("Reti", "inventato"))

    def test_mappa_nuova_annullata(self):
        self.mappa_di_prova(a=["Uno"])
        eventi, partita = [], threading.Event()

        class Lento:
            server, voluto = True, True

            def decidi(self, testo, ferma, *a, **k):
                partita.set()
                ferma.wait(5)
                return ""
        with patch("soki.studio.memoria.impostazioni", lambda **k: {"cartella": str(self.radice)}):
            t = traccia.Traccia(Lento(), Studio(lambda *a: None), eventi.append)
            t.comincia("Reti")
            partita.wait(5)
            self.assertFalse(t.comincia("Reti"))
            t.annulla()
            t.lavoro.join(5)
        self.assertEqual((eventi[-1], t.stato, mappa.pronta("Reti")), ({"corso": "Reti", "annullata": True}, None, False))

    def test_indirizzo_aperto_nel_browser(self):
        with patch.object(apri, "browser", return_value="firefox.exe"), patch("soki.apri.subprocess.Popen") as avviato:
            file = Path("C:/Corsi/8  - Chiamate à#1.pdf")
            apri.nel_browser(file, 3)
            programma, indirizzo = avviato.call_args[0][0]
            self.assertTrue(indirizzo.startswith("file:///C:/Corsi/8%20%20-") and indirizzo.endswith("#page=3"))
            self.assertEqual(percorso(indirizzo), file)
        with patch.object(apri, "browser", return_value=None), patch("soki.apri.os.startfile") as predefinito:
            apri.nel_browser(file)
            predefinito.assert_called_with(file)

    def test_pezzo_allegato_in_attesa_del_testo(self):
        app = Mock()
        app._zona.return_value = [0, 0, 50, 50]
        app.pannello.dialogo.occupata = app.orale.attivo = False
        with patch("soki.app.cattura", return_value=b"x"), patch("soki.app.in_primo_piano"):
            App.ritaglia(app)
            foto = immagine_url(b"x")
            app.pannello.dialogo.chiedi.assert_not_called()  # si aspetta il testo
            app.pannello.invia.assert_any_call("allega", foto)
            ponte = Ponte(app, app.pannello)
            ponte.chiedi("perché?", False, True, True)
            app.pannello.dialogo.chiedi.assert_called_with("perché?", False, True, foto, "", citata="")
            ponte.chiedi("e poi?", False, False, False, "un pezzo", "a1")
            app.pannello.dialogo.chiedi.assert_called_with("e poi?", False, False, None, "un pezzo", citata="a1")
            App.ritaglia(app, "già scritta", True)
            app.pannello.dialogo.chiedi.assert_called_with("già scritta", False, True, foto)

    def test_ricomincia_non_tocca_le_slide_dalla_cattura(self):
        app = Mock()
        Ponte(app, app.ritaglio).ricomincia()
        app.lavori.put.assert_not_called()
        Ponte(app, app.pannello).ricomincia()
        app.lavori.put.assert_called_once()

    @unittest.skipUnless(shutil.which("node"), "serve node")
    def test_rimandi_alle_pagine(self):
        casi = {"[p. 12]": ["p. 12"], "[B p. 3, 4]": ["B p. 3", "B p. 4"], "[p. 7; C p. 2]": ["p. 7", "C p. 2"],
                "[C p. 2, p. 7]": ["C p. 2", "p. 7"], "[p. 1 del libro]": None}
        codice = f"const f=require({json.dumps(str(FORMULE_JS))});console.log(JSON.stringify({json.dumps(list(casi))}.map(t=>{{const r=f.rimandi(t);return r&&r.map(x=>x.sigla)}})))"
        esito = subprocess.run(["node", "-e", codice], capture_output=True, text=True, encoding="utf-8", check=True)
        self.assertEqual(json.loads(esito.stdout), list(casi.values()))

    @unittest.skipUnless(shutil.which("node"), "serve node")
    def test_formule_distinte_dai_dollari(self):
        casi = {"Se $x_0=1$ allora": ["testo", "formula", "testo"], "$$a\n=b$$": ["formula"], "\\(a\\) e \\[b\\]": ["formula", "testo", "formula"],
                "costa 5$ e poi 7$ in tutto": ["testo"], "arriva $e^{A": ["testo", "sospesa"], "tre \\$ scritti": ["testo"]}
        codice = f"const f=require({json.dumps(str(FORMULE_JS))});console.log(JSON.stringify({json.dumps(list(casi))}.map(t=>f.dividi(t).map(p=>p.tipo))))"
        esito = subprocess.run(["node", "-e", codice], capture_output=True, text=True, encoding="utf-8", check=True)
        self.assertEqual(json.loads(esito.stdout), list(casi.values()))

    @unittest.skipUnless(shutil.which("node"), "serve node")
    def test_grassetto_intorno_alle_formule(self):
        casi = {"**Con $u=-h x$** (h)": "**Con** $u=-h x$ (h)", "**A** $x$ **B**": "**A** $x$ **B**", "**Il $K$ statico**": "**Il** $K$ **statico**", "costa **5$** oggi": "costa **5$** oggi"}
        codice = f"const f=require({json.dumps(str(FORMULE_JS))});console.log(JSON.stringify({json.dumps(list(casi))}.map(f.grassetti)))"
        esito = subprocess.run(["node", "-e", codice], capture_output=True, text=True, encoding="utf-8", check=True)
        self.assertEqual(json.loads(esito.stdout), list(casi.values()))


if __name__ == "__main__":
    unittest.main()
