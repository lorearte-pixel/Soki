# Soki

A private, local AI study companion for Windows. It sits next to your lecture slides, sees the page you are on, searches
the rest of your course PDFs and explains, with properly typeset formulas and links back to the source pages. Everything
runs on your own PC. The interface is in Italian.

---

Soki è un pannello accanto alle slide. Vede la pagina che stai leggendo, cerca negli altri PDF dei tuoi corsi e risponde con
formule impaginate e rimandi alle pagine. Il modello è Qwen4 35B, acceso in locale con llama.cpp: slide, domande e appunti
non escono dal computer.

## Come si usa

1. Avvia `Soki.cmd` e apri un PDF in Chrome: il pannello si aggancia da solo. Con altri programmi premi `Ctrl+Alt+S`.
2. Premi un pulsante o scrivi una domanda. A ogni domanda Soki guarda la pagina che c'è in quel momento.

| Tasto | Che cosa fa |
|---|---|
| `Ctrl+Alt+S` | Porta davanti il pannello e lo aggancia alla finestra in uso |
| `Ctrl+Alt+P` | **Spiegami questo pezzo:** trascini un rettangolo su una formula o un grafico |
| `Ctrl+Alt+Q` | Cattura una zona qualsiasi dello schermo, in una finestra a parte: errori, testi da tradurre o copiare |

Le risposte sono divise in parti:

- **DALLA SLIDE:** ciò che si legge nella pagina.
- **DAL CORSO:** ciò che viene da altre pagine dei tuoi PDF, con rimandi da premere. Un rimando barrato indica una pagina che
  il modello non ha ricevuto: da ignorare.
- **IN PIÙ:** ciò che aggiunge il modello. Può contenere errori, anche ben scritti: controllalo.

"Pensaci di più" è più lento, utile per matematica e problemi difficili. "Interrogami" serve per ripassare, ma il commento alla
tua risposta può sbagliare.

### Formule

Un clic su una formula ne copia il LaTeX. Puoi scriverne anche tu, tra dollari: `$e^{At}$`. `Maiusc+Invio` va a capo.

### La cartella dei corsi

Con "Cartella" scegli una volta sola dove tieni i PDF, con una sottocartella per corso. Soki può consultarli tutti e si accorge
da solo dei file aggiunti o tolti.

- Le pagine del corso aperto hanno la precedenza. Quelle degli altri corsi entrano solo se rispondono meglio alla domanda
  scritta; i pulsanti usano solo il corso del PDF aperto.
- Si può chiedere anche senza slide, per esempio "dove si parla della forma di Jordan?".
- La ricerca è per parole e dà al modello circa otto pagine per domanda. Se non trova qualcosa, prova con i termini delle slide.
- Al massimo 500 PDF. Le scansioni, senza testo, si vedono quando ci sei sopra ma non si trovano con la ricerca.

### Memoria e appunti

- Ogni pagina di un PDF salvato sul computer conserva la sua conversazione. "Ricomincia" la cancella.
- "Salva negli appunti" aggiunge la risposta a `Soki\<corso>.md` nella tua cartella utente: è un file di testo che puoi
  correggere. "Appunti" lo apre nel browser, da stampare o salvare in PDF.
- Se rinomini un PDF, le sue conversazioni non si ritrovano più. Spostarlo non è un problema.

### Limiti

- Pagina e file si leggono da Chrome solo per i PDF salvati sul computer. Per quelli aperti da internet, o in altri programmi,
  Soki vede soltanto lo schermo e non ricorda la conversazione.
- Il numero di pagina è quello di Chrome, non quello stampato sulla slide.

## Installazione

Serve Windows 11, Python 3.14, [llama.cpp](https://github.com/ggml-org/llama.cpp) con CUDA e un modello che legga anche le
immagini, con il suo file `mmproj`. Provato con una scheda da 12 GB e 32 GB di RAM: Qwen4 acceso usa circa 18 GB di RAM e
quasi tutta la scheda.

1. Copia `config.example.json` in `config.json` e scrivi dove si trovano `llama-server.exe` e i due file del modello.
2. Avvia `Soki.cmd`. La prima volta scarica due componenti in `.venv`; poi internet non serve.

In `config.json`, `minuti_fermo` è dopo quanto Qwen4 si spegne da solo, `argomenti` sono opzioni in più per `llama-server` e
`pause` sono gli orari in cui lasciare libera la scheda video. Soki non parte se un altro `llama-server` è acceso.

## Per chi ci mette le mani

    .venv\Scripts\python -m unittest discover -s tests

| File in `soki/` | Contenuto |
|---|---|
| `app.py` | Finestre, tasti rapidi, avvio |
| `studio.py` | Che cosa si sta guardando, istruzioni di studio |
| `corso.py` | Lettura da Chrome, testo dei PDF, ricerca delle pagine |
| `memoria.py` | Conversazioni e appunti |
| `dialogo.py` | Domande e risposte, in comune tra le due finestre |
| `motore.py`, `server.py`, `config.py` | Accensione, spegnimento e impostazioni di Qwen4 |
| `windows.py`, `velo.py` | Cattura dello schermo e scelta del rettangolo |
| `web/` | Aspetto e formule, con [KaTeX](https://katex.org) 0.19.4 (licenza MIT, incluso) |

Conversazioni (`memoria/`), `config.json` e modelli sono esclusi da Git.
