"""In che lingua si risponde: quella in cui lo studente scrive, italiano o inglese. Le slide possono essere in un'altra."""
import re

PAROLE = {
    "it": set("""il lo la gli le un uno una di del dello della dei degli delle da dal dalla nel nella nei che chi non si mi ti ci sono è e ho hai ha abbiamo
        come cosa cos perché perche quando dove quale quali quanto con per tra fra più piu questo questa questi queste quello quella puoi fammi dimmi spiegami spiega
        traduci qui qua anche ma se al alla ai sul sulla cioè cioe serve vuol dire fa essere""".split()),
    "en": set("""the an of to and or is are was were be been do does did can could should would will what how why when where which who whose this that these those
        it its on at for from with by as not but if then than about between my you your we they there here have has explain tell show give
        translate mean means meaning example please slide's i i'm don't doesn't isn't what's""".split()),
}
CHIESTA = {"it": r"\b(?:in italiano|(?:in|into|to) italian)\b", "en": r"\b(?:in inglese|(?:in|into|to) english)\b"}
UN_TERMINE = r"\b(?:dice|dicono|chiama|chiamano|say|said|called?|term|termine|parola|word)\b"  # "come si dice in inglese?" non chiede di cambiare lingua
INGLESE = """Answer in English, even though the instructions, the previous messages or the slides may be in Italian. If you divide the answer into parts, use these
titles instead of the Italian ones: FROM THE SLIDE (for DALLA SLIDE), FROM THE COURSE (for DAL CORSO), EXTRA (for IN PIÙ)."""
ITALIANO = "Rispondi in italiano, anche se le pagine o i messaggi di prima sono in inglese. Se dividi la risposta in parti, i titoli sono DALLA SLIDE, DAL CORSO e IN PIÙ."


def riconosci(testo):
    """"it", "en" o None se non si capisce: una formula, una sigla, "ok". Se chiede una lingua per nome ("in inglese"), è quella."""
    if not re.search(UN_TERMINE, testo, re.I):
        for quale, modo in CHIESTA.items():
            if re.search(modo, testo, re.I):
                return quale
    trovate = re.findall(r"[a-zàèéìòù]+(?:['’][a-z]+)?", re.sub(r"\$[^$]*\$", " ", testo.lower()).replace("’", "'"))
    it, en = (sum(p in PAROLE[l] or p.split("'")[0] in PAROLE[l] for p in trovate) for l in ("it", "en"))
    return "it" if it > en else "en" if en > it else None


def della_chat(voci):
    """La lingua delle ultime domande scritte: serve ai pulsanti e alle domande troppo corte per capirlo."""
    return next((v["lingua"] for v in reversed(voci) if v.get("lingua")), "it")


def richiamo(lingua, voci):
    """La riga da aggiungere alla domanda. In italiano serve solo dopo aver parlato inglese."""
    return INGLESE if lingua == "en" else ITALIANO if any(v.get("lingua") == "en" for v in voci[-10:]) else ""
