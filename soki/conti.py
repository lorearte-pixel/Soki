"""Rifà i conti di una risposta. Il modello indica quali sono e come si calcolano, il risultato lo trova SymPy.

Le espressioni del modello non vengono mai eseguite: si leggono e si accettano solo numeri, lettere, operazioni e le funzioni
elencate qui. Il calcolo avviene in un processo a parte (`python -m soki.conti`), così un conto troppo pesante si interrompe."""
import ast
import json
import re
import subprocess
import sys

from .config import RADICE
from .schema import TESTO, VERO, lista, oggetto, schema
from .windows import chiudi_con_me

SECONDI = 15
MASSIMO = 6  # conti per risposta
SINTASSI = r"""Sintassi di SymPy: 2*x, x**2, sqrt(2), exp(-t), pi, I per l'unità immaginaria, Matrix([[1,2],[3,4]]), [1,2] per un elenco
di soluzioni o autovalori. Il separatore decimale è il punto. Funzioni: det(A), inv(A), transpose(A), trace(A), rank(A), eigenvals(A), expm(A),
factor(f), expand(f), diff(f,x), integrate(f,x), integrate(f,(x,a,b)), limit(f,x,a), solve(f,x) per f=0, Sum(f,(k,a,b)), sin, cos, tan, asin, acos, atan, atan2, sinh, cosh, tanh,
log (naturale), log10, Abs, arg, re, im, conjugate, factorial, binomial.
Gli angoli sono in radianti: sin, cos e tan di un angolo in gradi si scrivono sin(radianti(30)); gradi(x) porta in gradi un risultato in radianti, come gradi(atan(2)).
Numeri complessi con I, mai j. Copia i segni dei dati come stanno nella risposta.
Altre funzioni:
maggiori([-1,-2],x) e minori([-1,-2],x) per quanti valori dell'elenco sono a destra o a sinistra di x: i valori doppi si ripetono, e per un intervallo x è un suo punto. Scrivi le matrici per esteso ogni volta."""
RICHIESTA = r"""Prepara il controllo dei conti della tua ultima risposta. Non rifare i conti e non correggerli: li rifà un programma.
Elenca solo i risultati di un calcolo che hai scritto nella risposta: numeri, determinanti, autovalori, prodotti di matrici, derivate, integrali,
limiti, soluzioni, passaggi algebrici, e quanti valori stanno a destra o a sinistra di un punto. Non elencare definizioni, dati iniziali, ipotesi o formule generali. Al massimo 6, prima i più importanti.
Se non ce ne sono, l'elenco è vuoto.

Per ognuno:
- "cosa": che cosa si calcola, in poche parole, con le formule tra dollari;
- "calcolo": come si ottiene partendo dai dati, senza usare il risultato;
- "scritto": il risultato copiato esattamente dalla tua risposta, anche se ora ti sembra sbagliato;
- "circa": true se nella risposta è arrotondato.

"calcolo" e "scritto" si scrivono così. {sintassi}

Esempio: se nella risposta c'è "det(A) = 1·4 − 2·3 = −2" scrivi
{"conti": [{"cosa": "$\\det(A)$", "calcolo": "det(Matrix([[1,2],[3,4]]))", "scritto": "-2", "circa": false}]}
Se c'è "poli in 2 e 5, a destra di 3 c'è un solo polo" il calcolo è "maggiori([2,5],3)" e scritto "1".
Rispondi solo con il JSON.""".replace("{sintassi}", SINTASSI)
RIGUARDA = r"""Trascrivi per un programma di matematica come si calcolano questi risultati della tua ultima risposta. Non rifare i conti: li rifà il programma.

{elenco}

Per ognuno, sotto il suo numero, scrivi in "calcolo" l'operazione che porta al risultato partendo dai dati: dati e segni come stanno nella risposta, senza usare
il risultato stesso, e tutto il risultato, non una parte sola. Se nella risposta l'operazione o il risultato ti sembrano sbagliati, scrivi l'operazione giusta.
"calcolo" è una sola espressione: niente uguali, righe, nomi definiti a parte o risultato in fondo.
{sintassi}
Rispondi solo con il JSON.""".replace("{sintassi}", SINTASSI)
FORMATO = schema(conti=lista(oggetto(cosa=TESTO, calcolo=TESTO, scritto=TESTO, circa=VERO), MASSIMO))


def possibili(testo):
    """Se in una risposta può esserci un conto: un "uguale" o un "circa" vicino a una cifra."""
    return bool(re.search(r"(=|\\approx|≈|\\simeq)[^=\n]{0,80}\d|\d[^=\n]{0,80}(=|\\approx|≈|\\simeq)", testo))


def leggi(testo):
    """I conti scritti dal modello. Ciò che non ha la forma giusta si ignora."""
    try:
        conti = json.loads(testo[testo.index("{"):testo.rindex("}") + 1])["conti"]
        return [c for c in conti if all(isinstance(c.get(k), str) and c[k].strip() for k in ("cosa", "calcolo", "scritto"))][:MASSIMO]
    except (ValueError, KeyError, TypeError, AttributeError):
        return []


def da_riguardare(dubbi):
    """(domanda, formato) per far scrivere di nuovo come si calcolano i conti che non tornano, senza dire che non tornano: il modello
    aggiusterebbe il risultato e l'errore sparirebbe. Sotto chiavi numerate, perché in un elenco perde il conto."""
    elenco = "\n".join(f"{i}. {d['cosa']}" for i, d in enumerate(dubbi, 1))
    return RIGUARDA.replace("{elenco}", elenco), schema(**{str(i): oggetto(calcolo=TESTO) for i in range(1, len(dubbi) + 1)})


def riscritti(testo, dubbi):
    """I `dubbi` con il calcolo scritto di nuovo. Il risultato resta quello della risposta."""
    try:
        dati = json.loads(testo[testo.index("{"):testo.rindex("}") + 1])
        return [{**d["conto"], "calcolo": str(dati[str(i)]["calcolo"])} for i, d in enumerate(dubbi, 1)]
    except (ValueError, KeyError, TypeError):
        return []


def confermati(fatti, ancora):
    """Un conto che non torna si segnala solo se non torna nemmeno con il calcolo scritto di nuovo: altrimenti di solito ha sbagliato chi
    l'ha trascritto, e non si dice niente. `ancora` sono i conti riscritti, nell'ordine di quelli che non tornavano."""
    secondi = {f["n"]: f for f in rifai(ancora)}
    dubbi = [f["n"] for f in fatti if not f["torna"]]
    esito = []
    for f in fatti:
        if not f["torna"]:
            f = secondi.get(dubbi.index(f["n"]), f)  # riscritto in modo illeggibile: vale il primo
            if f["torna"]:
                continue
        esito.append(f)
    return esito


def rifai(conti):
    """[{"n", "cosa", "conto", "torna": True | False, "scritto", "giusto"}], solo per i conti che si sono potuti rifare."""
    if not conti:
        return []
    processo = subprocess.Popen([sys.executable, "-m", "soki.conti"], cwd=RADICE, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
    chiudi_con_me(processo)
    try:
        esito, _ = processo.communicate(json.dumps(conti).encode(), timeout=SECONDI)
    except subprocess.TimeoutExpired:
        processo.kill()
        esito, _ = processo.communicate()  # restano validi quelli finiti prima
    return [json.loads(r) for r in esito.decode("ascii", "ignore").splitlines() if r.endswith("}")]


# --- da qui in poi si lavora nel processo a parte ---

class NonSo(Exception):
    """Un conto che non si sa rifare: non si dice niente, né che torna né che è sbagliato."""


def funzioni():
    import sympy as s

    def quadrata(f):
        def con(a):
            if not isinstance(a, s.MatrixBase) or a.rows != a.cols:
                raise NonSo
            return f(a)
        return con

    def risolvi(f, x):
        soluzioni = s.solve(f, x)
        if not isinstance(soluzioni, list) or any(isinstance(v, (dict, tuple)) for v in soluzioni):
            raise NonSo
        return soluzioni

    def piccolo(f):
        def con(*n):
            if any(not v.is_number or abs(v) > 200 for v in n):
                raise NonSo
            return f(*n)
        return con

    def quanti(verso):
        def con(elenco, x):
            if not isinstance(elenco, list) or any(not getattr(v, "is_real", False) or not v.is_number for v in [*elenco, x]):
                raise NonSo
            return s.Integer(sum(bool(verso(v, x)) for v in elenco))
        return con

    tutte = {n: getattr(s, n) for n in ("sqrt", "exp", "log", "sin", "cos", "tan", "asin", "acos", "atan", "atan2", "sinh", "cosh", "tanh", "Abs", "arg",
                                       "re", "im", "conjugate", "factor", "expand", "simplify", "diff", "integrate", "limit")}
    return {**tutte, "ln": s.log, "abs": s.Abs, "log10": lambda x: s.log(x) / s.log(10), "gradi": lambda x: x * 180 / s.pi, "radianti": lambda x: x * s.pi / 180, "solve": risolvi,
            "Matrix": s.Matrix, "maggiori": quanti(lambda a, b: a > b), "minori": quanti(lambda a, b: a < b), "det": quadrata(lambda a: a.det()), "inv": quadrata(lambda a: a.inv()), "trace": quadrata(lambda a: a.trace()),
            "expm": quadrata(lambda a: a.exp()), "rank": lambda a: s.Integer(a.rank()), "transpose": lambda a: a.T,
            "eigenvals": quadrata(lambda a: [v for v, volte in a.eigenvals().items() for _ in range(volte)]),
            "Sum": lambda f, limiti: s.Sum(f, limiti).doit(), "factorial": piccolo(s.factorial), "binomial": piccolo(s.binomial)}


def variabili(testo):
    """Le lettere rispetto a cui si deriva, si integra, si somma o si risolve."""
    dove = [a for n in ast.walk(ast.parse(testo, mode="eval")) if isinstance(n, ast.Call) and getattr(n.func, "id", "") in ("diff", "integrate", "limit", "solve", "Sum")
            for a in n.args[1:]]
    return {(a.elts[0] if isinstance(a, ast.Tuple) and a.elts else a).id for a in dove if isinstance(a.elts[0] if isinstance(a, ast.Tuple) and a.elts else a, ast.Name)}


def lettere(v):
    import sympy as s
    return set().union(*map(lettere, v)) if isinstance(v, (list, tuple)) else v.free_symbols if isinstance(v, (s.Expr, s.MatrixBase)) else set()


def espressione(testo, note):
    """Da testo a oggetto di SymPy, un pezzo alla volta. Tutto ciò che non è previsto è un NonSo."""
    import sympy as s
    costanti = {"pi": s.pi, "I": s.I, "E": s.E, "oo": s.oo}
    if "j" not in variabili(testo):  # l'unità immaginaria degli ingegneri, se non è l'indice di una somma
        costanti["j"] = s.I

    def fai(n):
        if isinstance(n, ast.Constant) and type(n.value) in (int, float):
            return s.Rational(ast.get_source_segment(testo, n)) if type(n.value) is float else s.Integer(n.value)
        if isinstance(n, ast.Constant) and type(n.value) is complex:
            return s.Rational(ast.get_source_segment(testo, n)[:-1]) * s.I
        if isinstance(n, ast.Name):
            if n.id in note:
                raise NonSo
            return costanti.get(n.id) or s.Symbol(n.id)
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.USub, ast.UAdd)):
            v = fai(n.operand)
            return -v if isinstance(n.op, ast.USub) else v
        if isinstance(n, ast.BinOp):
            a, b = fai(n.left), fai(n.right)
            if isinstance(a, (list, tuple)) or isinstance(b, (list, tuple)):
                raise NonSo
            if isinstance(n.op, ast.Pow):
                if b.is_number and abs(b) > 100:
                    raise NonSo
                return a ** b
            fatto = {ast.Add: lambda: a + b, ast.Sub: lambda: a - b, ast.Mult: lambda: a * b, ast.Div: lambda: a / b}.get(type(n.op))
            if fatto:
                return fatto()
        if isinstance(n, ast.List) and len(n.elts) <= 12:
            return [fai(e) for e in n.elts]
        if isinstance(n, ast.Tuple) and len(n.elts) <= 12:
            return tuple(fai(e) for e in n.elts)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in note and not n.keywords:
            return note[n.func.id](*(fai(a) for a in n.args))
        raise NonSo
    if len(testo) > 600:
        raise NonSo
    return fai(ast.parse(testo, mode="eval").body)


def sistema(testo):
    """Le sviste più comuni: `lambda`, che in Python è riservata (SymPy mostra λ per "lamda"), e una parentesi quadra dimenticata nelle matrici."""
    testo, aperte, esce = re.sub(r"\blambda\b", "lamda", testo.strip()), [], ""
    for c in testo:
        if c in "([":
            aperte.append(c)
        elif c in ")]" and aperte:
            if aperte[-1] != "(["[")]".index(c)] and len(aperte) > 1:
                esce += ")]"["([".index(aperte.pop())]
            aperte.pop()
        esce += c
    return esce + "".join(")]"["([".index(a)] for a in reversed(aperte))


def banale(scritto, calcolo):
    """Un "calcolo" che ripete il risultato, o che non calcola niente, tornerebbe sempre: non è un controllo."""
    a, b = ast.parse(scritto, mode="eval"), ast.parse(calcolo, mode="eval")
    fa = any(isinstance(n, ast.BinOp) or isinstance(n, ast.Call) and getattr(n.func, "id", "") != "Matrix" for n in ast.walk(b))
    return not fa or ast.dump(a) == ast.dump(b)


def precisione(testo, circa):
    """Quanto può differire un risultato scritto con quelle cifre: un'unità sull'ultima, perché c'è chi arrotonda e chi tronca."""
    decimali = [len(d) for d in re.findall(r"\d*\.(\d+)", testo)]
    return 10.0 ** -min(decimali) if decimali else 1.0 if circa else 0.0


def uguali(a, b, margine):
    """Confronta provando valori a caso al posto delle lettere: più affidabile che semplificare."""
    import random

    import sympy as s
    if isinstance(a, tuple):
        a = list(a)
    if isinstance(b, tuple):
        b = list(b)
    if isinstance(a, list) and isinstance(b, s.MatrixBase) and 1 in b.shape:  # un vettore scritto come elenco: qui l'ordine conta
        a = s.Matrix(b.rows, b.cols, a) if len(a) == len(b) else a
    if isinstance(a, list) and len(a) == 1 and not isinstance(b, list):
        a = a[0]
    if isinstance(b, list) and isinstance(a, s.Expr):  # una sola delle soluzioni, per esempio quella positiva
        return any(uguali(a, y, margine) for y in b)
    if isinstance(a, list) and isinstance(b, list):  # soluzioni e autovalori: l'ordine non conta
        if len(a) != len(b):
            if margine == 0 and {str(s.simplify(x)) for x in a} == {str(s.simplify(x)) for x in b}:
                return True  # soluzioni doppie scritte una volta sola
            return False
        resto = list(b)
        for x in a:
            trovato = next((i for i, y in enumerate(resto) if uguali(x, y, margine)), None)
            if trovato is None:
                return False
            del resto[trovato]
        return True
    if isinstance(a, s.MatrixBase) and isinstance(b, s.MatrixBase):
        if a.shape != b.shape:
            raise NonSo
        return all(uguali(x, y, margine) for x, y in zip(a, b))
    if not isinstance(a, s.Expr) or not isinstance(b, s.Expr):
        raise NonSo
    if a == b:
        return True
    lettere, caso, provati = sorted(a.free_symbols | b.free_symbols, key=str), random.Random(1), 0
    for _ in range(12):
        valori = {x: s.Rational(caso.randint(20, 300), 100) for x in lettere}
        try:
            x, y = complex(a.subs(valori).evalf(25)), complex(b.subs(valori).evalf(25))
        except (TypeError, ValueError, OverflowError, ZeroDivisionError):
            continue
        if x != x or y != y or abs(x) == float("inf") or abs(y) == float("inf"):
            continue
        provati += 1
        if abs(x - y) > max(1e-9 * max(abs(x), abs(y), 1), margine * 1.001):
            return False
        if provati == 4 or not lettere:
            return True
    raise NonSo


def mostra(v, decimali=False):
    """Il risultato in LaTeX, con i decimali se era scritto così o se la forma esatta sarebbe illeggibile."""
    import sympy as s
    if isinstance(v, (list, tuple)):
        return ",\\ ".join(mostra(x, decimali) for x in v)
    if isinstance(v, s.MatrixBase):
        return "\\begin{bmatrix}" + " \\\\ ".join(" & ".join(mostra(x, decimali) for x in v.row(i)) for i in range(v.rows)) + "\\end{bmatrix}"
    v = s.simplify(v)
    if decimali and v.is_Rational and not v.is_integer:
        return f"{float(v):.10g}"
    esatto = s.latex(v)
    if v.is_number and not v.is_integer and (len(esatto) > 25 or v.is_Rational and v.q > 100):
        return "\\approx " + s.latex(s.N(v, 5))
    return esatto


def controlla(conto, note):
    import sympy as s
    scritto, calcolo = sistema(conto["scritto"]), sistema(conto["calcolo"])
    if banale(scritto, calcolo):
        raise NonSo
    a, b = espressione(scritto, note), espressione(calcolo, note)
    margine = precisione(scritto, conto.get("circa") is True)
    if not margine and "." in calcolo:
        margine = 1e-6
    corpo = ast.parse(calcolo, mode="eval").body
    if isinstance(corpo, ast.Call) and corpo.func.id == "integrate" and len(corpo.args) == 2 and isinstance(corpo.args[1], ast.Name):
        x = espressione(corpo.args[1].id, note)  # una primitiva vale a meno di una costante
        torna = uguali(a.diff(x), b.diff(x), margine)
    else:
        torna = uguali(a, b, margine)
        if not torna and "gradi" in calcolo and not isinstance(b, list):  # -145° e 215° sono lo stesso angolo
            torna = uguali(a, b + 360, margine) or uguali(a, b - 360, margine)
        if not torna and isinstance(corpo, ast.Call) and corpo.func.id in ("maggiori", "minori"):  # "a sinistra di -3" detto di un polo in -3: conta o no?
            elenco, x = (espressione(ast.get_source_segment(calcolo, n), note) for n in corpo.args)
            torna = uguali(a, note[corpo.func.id](elenco, x + s.Rational(1 if corpo.func.id == "minori" else -1, 10 ** 9)), margine)
        semplici = isinstance(a, s.Expr) and isinstance(b, s.Expr)
        if not torna and semplici and re.search(r"attenua|ritardo|diminui|perdita|\bcala", conto["cosa"].lower()):  # "attenua di 20 dB" è -20
            torna = uguali(-a, b, margine)
        if not torna and isinstance(corpo, ast.List) and len(b) == 2 and isinstance(a, s.Expr) and a.has(s.I) and not any(getattr(v, "has", lambda _: True)(s.I) for v in b):
            torna = uguali(s.re(a), b[0], margine) and uguali(s.Abs(s.im(a)), s.Abs(b[1]), margine)  # parte reale e parte immaginaria calcolate a parte
        if not torna and not lettere(a) and {str(x) for x in lettere(b)} - variabili(calcolo):
            raise NonSo  # nel calcolo è rimasta una lettera senza valore: il numero non si può confrontare
    return {"cosa": conto["cosa"], "conto": {k: conto.get(k) for k in ("cosa", "calcolo", "scritto", "circa")}, "torna": torna, "scritto": mostra(a, "." in scritto), "giusto": mostra(b)}


def main():
    note = funzioni()
    for n, conto in enumerate(json.load(sys.stdin.buffer)):
        try:
            print(json.dumps({"n": n, **controlla(conto, note)}), flush=True)
        except Exception:  # un conto scritto male non deve fermare gli altri, né far dire che è sbagliato
            continue


if __name__ == "__main__":
    main()
