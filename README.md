<img src="soki/web/icona.png" width="96" alt="Soki icon">

# Soki

[![tests](https://github.com/lorearte-pixel/Soki/actions/workflows/tests.yml/badge.svg)](https://github.com/lorearte-pixel/Soki/actions/workflows/tests.yml)

**A local AI study companion for Windows.** Soki sits next to your lecture slides, sees the page you are on, searches the rest of
your course PDFs, and explains it with typeset formulas and links back to the source pages. The model runs on your own PC.

The interface is in Italian; answers come in the language you write in, Italian or English. 🇮🇹 [Guida completa in italiano](docs/guida.md)

![A sample slide next to the Soki panel, which works through a numerical example and checks its calculations](docs/immagini/pannello.png)

<sub>A real answer from Qwen4 35B, running locally, about one of the [sample lectures](docs/esempio) in this repository. Slide and
panel were rendered separately and placed side by side.</sub>

## What it does

- **Follows your slides.** It reads the open file and page number from Chrome, Edge or Firefox. No browser extension needed.
- **Separates sources from additions.** Each explanation is split into what the slide says, what the rest of the course says (with
  page links) and what the model added.
- **Checks its own math.** After an answer, the calculations are redone with SymPy, and any mismatch is shown.
- **Maps a course.** It splits the PDFs into topics and parts. You can correct the map, and your corrections survive when a PDF is
  renamed or gains slides.
- **Helps you revise.** Lecture summaries, a check of your own explanations against the slides, a simulated oral exam based on your own
  question sheets, and spaced repetition.
- **Works across two languages.** Ask in Italian or English and get the answer in the same language, whatever language the slides are in.
- **Reads scans and handwriting.** Pages without text are transcribed in the background so that search can find them.

## How it works

```mermaid
flowchart LR
    B["Browser with a PDF"] -- "file and page<br>(UI Automation)" --> S["Study context"]
    F["Course PDFs"] -- "text and images<br>(PDFium)" --> R["Page search<br>(BM25-style)"]
    R --> S
    S -- "slide image +<br>relevant pages" --> M["Local vision model<br>(llama.cpp or OpenAI-compatible)"]
    M -- "streamed answer" --> P["Side panel<br>(pywebview + KaTeX)"]
    M -- "calculations as JSON" --> C["SymPy checker<br>(separate process)"]
    C --> P
```

Some of the design decisions behind it:

- **Model output is never executed.** The calculation checker parses expressions into a syntax tree and accepts only a fixed list of
  operations. It runs in a separate process with a time limit. See [`conti.py`](soki/conti.py).
- **Invented citations are visible.** Only pages that were actually sent to the model become links. Any other citation is struck
  through. See [`pagina.js`](soki/web/pagina.js).
- **Questions come first.** One GPU serves everything, so summaries, maps and transcriptions stop when you ask something, then
  redo the interrupted step. See [`motore.py`](soki/motore.py) and [`lavoro.py`](soki/lavoro.py).
- **Slides are read ahead.** When you pause on a page, llama.cpp processes it before you ask, so the answer starts sooner.
- **Search is lexical.** It needs no embedding model, which would compete for the same video memory. It favours the current course
  and skips the intermediate steps of slides that build up gradually. See [`corso.py`](soki/corso.py).
- **Few dependencies.** Three direct Python packages (pywebview, pypdfium2 and SymPy), plus a bundled copy of KaTeX. The interface
  is plain JavaScript with no build step.

## Try it

You need Windows 11, Python 3.14 and a model that can read images.

1. Clone the repository.
2. For Ollama, LM Studio or another OpenAI-compatible server, copy `config.esterno.example.json` to `config.json` and set the
   address, model name and context size. To let Soki start and stop llama.cpp itself, use `config.example.json` instead.
3. Run `Soki.cmd`. The first run installs the dependencies in `.venv`.
4. Open a PDF from your computer in the browser. The panel attaches itself. To try the sample lectures, press **Cartella** and choose
   `docs/esempio`.

All settings are described in the [Italian guide](docs/guida.md#installazione). Soki was developed with Qwen4 35B on a 12 GB
graphics card and 32 GB of RAM; in that setup it uses about 18 GB of RAM and almost all the video memory.

Run the tests with:

```powershell
.venv\Scripts\python -m unittest discover -s tests
```

## Limits

- Windows only: page detection, screen capture and hotkeys use Windows APIs.
- Models make mistakes. The checker covers at most six calculations per answer, not the reasoning, and can only check what the model
  transcribes for it.
- Generated course maps and summaries are starting points to review.
- Page detection works only with PDFs saved on your computer. Elsewhere, Soki sees a screenshot of the window.
- If you point Soki at a model on another machine, your slides are sent there.

## Credits

Developed by Lorenzo Arte with contributions from Claude (Anthropic), credited as co-author in the commit history. Responsibility for
decisions, review and publication rests with the human maintainer.

Released under the [MIT License](LICENSE). [KaTeX](https://katex.org) is included under its own
[MIT License](soki/web/katex/LICENSE).
