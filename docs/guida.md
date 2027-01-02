<img src="../soki/web/icona.png" width="96" alt="Icona di Soki">

# Guida a Soki

[Presentazione del progetto, in inglese](../README.md)

Soki è un pannello accanto alle slide. Vede la pagina che stai leggendo, cerca negli altri PDF dei tuoi corsi e risponde con
formule impaginate e rimandi alle pagine. Il modello lo scegli tu, purché legga le immagini, e gira in locale: slide,
domande e appunti non escono dal computer.

## Come si usa

1. Avvia `Soki.cmd` e apri un PDF nel browser: il pannello si aggancia da solo. Il modello si accende intanto, in circa mezzo minuto. Con altri programmi premi `Ctrl+Alt+S`.
2. Premi un pulsante o scrivi una domanda. I pulsanti spuntano quando porti il mouse in basso o clicchi nel campo vuoto; spariscono appena scrivi, o con Esc. A ogni domanda Soki guarda la pagina che c'è in quel momento.

| Tasto | Che cosa fa |
|---|---|
| `Ctrl+Alt+S` | Porta davanti il pannello e lo aggancia alla finestra in uso |
| `Ctrl+Alt+P` | **Spiegami questo pezzo:** trascini un rettangolo su una formula o un grafico, poi scrivi una domanda o premi `Invio`; `Esc` lo toglie |
| `Ctrl+Alt+Q` | Cattura una zona qualsiasi dello schermo, in una finestra a parte: errori, testi da tradurre o copiare |

Le risposte sono divise in parti:

- **DALLA SLIDE:** ciò che si legge nella pagina.
- **DAL CORSO:** ciò che viene da altre pagine dei tuoi PDF, con rimandi da premere. Un rimando barrato indica una pagina che
  il modello non ha ricevuto: da ignorare.
- **IN PIÙ:** ciò che aggiunge il modello. Può contenere errori, anche ben scritti: controllalo.

La lampadina ("Pensaci di più") è più lenta, utile per matematica e problemi difficili. "Interrogami" serve per ripassare, ma il commento alla
tua risposta può sbagliare.

Quando ti fermi un paio di secondi su una pagina di un PDF, Soki la fa già leggere al modello, insieme alle pagine vicine: se poi
chiedi, la risposta comincia prima. Succede solo con llama.cpp acceso da Soki e finché il modello è libero.

### Esercizi

Chiedi di risolvere un esercizio, tuo o della slide: Soki scrive i dati, il metodo del corso, i passaggi uno per uno e il risultato, senza
dividere la risposta nelle tre parti. Se scrivi il tuo svolgimento cerca il primo errore e corregge da lì; se chiedi solo un aiuto ti dice come
cominciare. Il risultato può essere sbagliato: guarda anche il controllo dei conti qui sotto.

### Chiedere di un pezzo della risposta

Evidenzia con il mouse un pezzo di una risposta: "Rispiega" te lo rispiega subito con parole più semplici, "Rispondi" lo cita nella tua
prossima domanda. La risposta riguarda solo quel pezzo e la slide di quella conversazione, anche se intanto hai cambiato pagina. Nella
domanda il pezzo citato resta in piccolo: premilo per tornare al punto.

### Controllo dei conti

Dopo una risposta con dei calcoli, Soki li fa rifare a un programma di matematica ([SymPy](https://www.sympy.org)) e sotto scrive se
tornano. Se uno non torna mostra il risultato giusto, e lo aggiunge anche agli appunti. Intanto puoi già fare un'altra domanda: il
controllo si ferma e lascia il posto.

Controlla al massimo sei conti, scelti e trascritti dal modello: **non** il ragionamento, né i conti che non elenca. Se non sa
rifarne uno, non dice niente. Se uno non torna, prima di avvisarti lo fa
trascrivere una seconda volta: di solito quindi l'errore è nella risposta, ma qualche volta è ancora un conto trascritto male. Guarda i passaggi.

### Mappa del corso

Nel menu ⋯, "Mappa del corso" mostra gli argomenti del corso, le parti di ognuno e le slide in cui si trovano. Premi una parte o le sue
pagine per vedere la slide; da lì puoi aprire il PDF nel browser. "Sei a …", in verde, porta alla parte che stai guardando.

Per correggere, passa sopra una riga e premi la matita: cambi il nome, sposti la parte in un altro argomento, scegli da che slide a che
slide va, la dividi o la unisci a un'altra. Ogni slide sta in una parte sola: se allarghi una parte, le slide si tolgono a quella vicina;
se la restringi, vanno in "Da assegnare". Tutto si salva subito e la freccia in alto (o Ctrl+Z) annulla, finché non chiudi la mappa o
cambi corso. Un pallino dorato segna ciò che hai corretto tu.

Se un PDF cambia nome o acquista slide, le correzioni restano. Le slide nuove in mezzo a una parte entrano in quella parte, le altre
in "Da assegnare". Le raccolte di domande restano fuori, ma si possono aggiungere.

Se un corso non ha ancora una mappa, "Crea la mappa" la fa fare a Soki: legge i PDF, li divide in parti e le raccoglie in argomenti. Ci
mette circa un minuto ogni 90 slide. Intanto puoi chiudere la mappa e fare domande: passano davanti. **È un punto di partenza da
correggere**: qualche parte può essere troppo grande o cominciare una slide prima o dopo. Lascia fuori temi d'esame e progetti. Se ci sono
pagine senza testo prima le trascrive, e ci mette di più. Se un corso ha già una mappa, non la rifà.

### Riassunti

Nel menu ⋯, "Riassunti" elenca le lezioni del corso, cioè i suoi PDF. "Scrivi il riassunto" ne fa due versioni, che scegli in alto:

- **Completo**: per studiare. Definizioni, formule, ipotesi e risultati, una parte alla volta, guardando anche le figure. Lo leggi man mano.
- **Breve**: per ripassare il giorno prima. Si ricava dal completo, quindi arriva alla fine.

Ogni voce ha accanto la sua slide: un clic la mostra. Ci mette circa 4 secondi a slide, quindi più di otto minuti per una lezione da 127. Intanto puoi chiudere
e fare domande; se lo fermi, poi riprende da dov'era. Le parti sono quelle della mappa del corso, se c'è; ciò che lì "non è da studiare" resta
fuori. "Apri nel browser" lo mostra in grande, da stampare.

**Può sbagliare o saltare qualcosa**, soprattutto il breve, che semplifica: per le ipotesi esatte di un teorema guarda il completo o la slide.
"Rifallo" lo riscrive da capo, e il vecchio resta finché il nuovo non è pronto. Se il PDF cambia, Soki lo segnala.

### Lo spiego io

Nel menu ⋯, "Lo spiego io" ti fa spiegare un pezzo del corso con parole tue, a slide nascoste. I pezzi sono le parti della mappa, quindi
serve una mappa del corso; quelle lunghe si spiegano in più volte. In alto trovi il pezzo di cui parla la slide che hai aperta.

"Confronta con le slide" (o `Ctrl+Invio`) ti dice che cosa hai detto bene, che cosa è da correggere, che cosa è a metà e di che cosa non hai
parlato, sempre con la slide accanto. Le tue frasi sono sottolineate: premine una per andare al suo punto. La prima volta su un
pezzo ci vogliono uno o due minuti, poi circa mezzo; intanto puoi chiudere: il risultato resta lì. Poi puoi completare la spiegazione e riconfrontarla con gli stessi punti, oppure mettere nel
ripasso ciò che manca. Se scrivi in inglese, il confronto è in inglese.

**Il giudizio può essere pignolo o sbagliare**: se non sei d'accordo premi "Era giusto" o "L'avevo detto". Se la slide contiene un errore,
Soki lo ripete.

### Simula l'orale

Nel menu ⋯, "Simula l'orale" ti fa tre domande prese dalle raccolte del corso: i PDF con "domande" oppure "orale" nel nome, dentro la
cartella del corso. La prima volta Soki le legge e le divide per argomento: ci vogliono alcuni minuti, poi si rifà solo se cambi una
raccolta. Legge al massimo 12 pagine in tutto, contando una volta sola quelle doppie.

A ogni risposta segue una domanda di rincalzo. Puoi chiedere un indizio o dire "Non lo so". Alla fine vedi che cosa correggere, con la
slide accanto; le domande andate male finiscono nel ripasso. **Il giudizio può sbagliare**: confrontalo con la slide e, se non sei
d'accordo, cambialo con "La sapevo" o "Da rivedere".

Soki chiede solo ciò di cui trova la risposta nelle slide. Salta le domande che richiedono un disegno, come i diagrammi di Bode, e
quelle sul progetto personale, che non conosce.

### Ripasso

Dopo la tua risposta a "Interrogami" scegli tu tra "La sapevo" e "Da rivedere". Le domande da rivedere tornano dopo 1, 3, 7, 14 e 30
giorni con il pulsante "Ripasso", che compare in alto quando ce n'è qualcuna: leggi la domanda, ci pensi, poi scopri la tua
risposta di allora, il commento e la slide. Se non la sapevi si riparte dal giorno dopo. "Togli" elimina una domanda fatta male.
"Ricomincia" non cancella il ripasso.

### Formule

Un clic su una formula ne copia il LaTeX. Puoi scriverne anche tu, tra dollari: `$e^{At}$`. `Maiusc+Invio` va a capo.

### La cartella dei corsi

Per provare subito puoi scegliere `docs/esempio`: contiene due brevi lezioni scritte per questo progetto.

Con "Cartella" scegli una volta sola dove tieni i PDF, con una sottocartella per corso. Soki può consultarli tutti e si accorge
da solo dei file aggiunti o tolti.

Poi lo stesso pulsante apre l'albero delle cartelle: un clic su un PDF lo apre nel browser predefinito, quello che stai guardando è in verde. In
fondo c'è "Cambia cartella".

- Le pagine del corso aperto hanno la precedenza. Quelle degli altri corsi entrano solo se rispondono meglio alla domanda
  scritta; i pulsanti usano solo il corso del PDF aperto.
- Si può chiedere anche senza slide, per esempio "dove si parla della forma di Jordan?".
- La ricerca è per parole e dà al modello fino a una quindicina di pagine per domanda scritta. Prima il modello traduce la domanda nei termini
  delle slide: "come fa a sapere la porta" cerca anche "port mapper". Puoi scrivere "tau" o "wc" per τ e ω_c. I libri, oltre 300 pagine, hanno
  posti a parte; raccolte di domande ed esami entrano solo se parli di esami o esercizi.
- Al massimo 500 PDF. I file dentro uno zip non si leggono: vanno estratti.
- In certi PDF vecchi il testo si vede bene ma, copiato, esce come ")RQGDPHQWL" invece di "Fondamenti": Soki lo rimette a posto.

### Italiano e inglese

Soki risponde nella lingua in cui scrivi, italiano o inglese, qualunque sia la lingua delle slide. I pulsanti seguono la lingua
dell'ultima domanda scritta. Per cambiare basta scrivere nell'altra lingua, oppure "in inglese". La ricerca prova i termini in tutte e due,
quindi una domanda in italiano trova anche i PDF in inglese.

Mappa, riassunti e orale sono in italiano.

### Scansioni, appunti a mano e figure

Le pagine senza testo, o con il solo titolo sopra una figura, Soki le trascrive da solo, così poi la ricerca le trova. Lo fa una volta
sola, in circa 7 secondi a pagina (di più se è fitta), quando il modello è acceso e non chiedi niente da un minuto; se arriva una domanda le lascia il posto.
Comincia dal PDF che hai aperto, e quando ha finito lo dice. Mentre legge, la prima risposta su una slide può tardare un paio di secondi in più.

**La trascrizione può avere errori**, soprattutto con la scrittura a mano e le formule: se Soki cita una di queste pagine, aprila. I PDF
non vengono modificati: le trascrizioni stanno in `memoria/`. Se un PDF cambia, le sue pagine si rileggono. Con un programma esterno
(`indirizzo`) Soki trascrive solo quando crei una mappa, per non mandargli niente che non hai chiesto.

### Aprire un PDF

Scrivi per esempio "aprimi la lezione su RMI", "apri la parte 5 a pagina 12" o "apri la pagina che spiega il luogo delle radici". Il
modello sceglie tra i PDF della cartella e Soki lo apre in una scheda del browser predefinito di Windows; poi il pannello passa a quella pagina. Se vanno bene
più PDF, ti chiede quale. Per usarne un altro cambialo nelle Impostazioni di Windows: vale subito.

### Memoria e appunti

- Ogni PDF salvato sul computer ha una sua conversazione, in ordine di tempo. Sopra ogni domanda c'è la pagina a cui si riferisce: un clic
  la mostra. Se cambi slide la chat continua, e la domanda nuova riguarda la slide che hai davanti.
- Soki rilegge solo gli ultimi scambi e quelli recenti sulla stessa slide. Per riprendere una risposta vecchia evidenziala e premi "Rispondi".
- "Ricomincia" cancella la conversazione di tutto il PDF.
- "Salva negli appunti" aggiunge la risposta a `Soki\<corso>.md` nella tua cartella utente: è un file di testo che puoi
  correggere. "Appunti", nel menu ⋯, lo apre nel browser, da stampare o salvare in PDF.
- Se rinomini un PDF, le sue conversazioni non si ritrovano più. Spostarlo non è un problema.

### Limiti

- Pagina e file si leggono dal browser solo per i PDF salvati sul computer. Provato con Chrome, Edge e Firefox; quelli derivati da
  Chrome, come Brave, Opera e Vivaldi, dovrebbero funzionare. Per i PDF aperti da internet, o in altri programmi,
  Soki vede soltanto lo schermo e non ricorda la conversazione.
- Il numero di pagina è la posizione nel PDF, non quello stampato sulla slide.

## Installazione

Servono Windows 11, Python 3.14 e un modello che legga anche le immagini. Scegli uno dei due modi, poi avvia `Soki.cmd`: la
prima volta scarica tre componenti in `.venv`; poi internet non serve.

### Con Ollama, LM Studio o simili

Va bene ogni programma compatibile con le API di OpenAI. Copia `config.esterno.example.json` in `config.json` e scrivi:

- `indirizzo`: di solito `http://127.0.0.1:11434/v1` per Ollama e `http://127.0.0.1:1234/v1` per LM Studio;
- `modello`: il nome che ha in quel programma. Se è sbagliato, Soki elenca quelli disponibili;
- `contesto`: lo stesso impostato in quel programma, meglio almeno 16384. **Controllalo:** se lì è più piccolo, il programma può
  tagliare le slide senza avvisare.

Il programma lo accendi e lo spegni tu, quindi il pulsante "Spegni" non c'è. Se l'indirizzo non è di questo PC, le slide escono
dal computer. `chiave` serve solo se il programma ne chiede una.

### Con llama.cpp, acceso e spento da Soki

Copia `config.example.json` in `config.json` e scrivi dove si trovano `llama-server.exe`
([llama.cpp](https://github.com/ggml-org/llama.cpp)), il modello (`modello`) e il suo file `mmproj` (`occhi`). Il
modello si accende con Soki e si spegne quando lo chiudi; per farlo spegnere anche dopo un po' senza domande scrivi i minuti in
`minuti_fermo` (0: mai). `argomenti` sono opzioni in più per `llama-server`: quelle dell'esempio sono per Qwen4, con un
altro modello parti da `[]`. `-ub 2048 -b 2048` lascia più memoria video al modello: su una scheda da 12 GB scrive circa l'8% più in fretta. `--spec-type draft-mtp` fa scrivere più in fretta i modelli che hanno lo strato MTP, come Qwen4.
`contesto` è quanto il modello tiene a mente: a 32768 risposte e ragionamenti lunghi non si interrompono; se la scheda è piena
abbassalo. Soki non parte se un altro `llama-server` è acceso.

Provato con Qwen4 35B, una scheda da 12 GB e 32 GB di RAM: usa circa 18 GB di RAM e quasi tutta la scheda.

### In tutti e due i casi

- `nome` è come chiamare il modello nei messaggi, `pause` sono gli orari in cui lasciare libera la scheda video.
- `pannello`, facoltativo, è un indirizzo a cui Soki manda le prestazioni del modello, per esempio
  `http://127.0.0.1:8765/api/push/modello`: stato, tempi e token di ogni richiesta, in JSON. Solo numeri, mai il testo di domande e
  risposte né i nomi dei PDF. Se manca non si manda niente; se nessuno risponde, Soki non rallenta.
- `ragionamento` è ciò che si aggiunge alla richiesta per una risposta normale (`veloce`) e per "Pensaci di più" (`a_fondo`), perché
  ogni modello ha il suo modo. Con llama.cpp, se manca, vale quello di Qwen4; con gli altri programmi non si aggiunge niente e
  "Pensaci di più" permette solo risposte più lunghe. Esempio per i modelli che si regolano con `enable_thinking`:

      "ragionamento": {"veloce": {"chat_template_kwargs": {"enable_thinking": false}},
                       "a_fondo": {"chat_template_kwargs": {"enable_thinking": true}}}

## Per chi ci mette le mani

    .venv\Scripts\python -m unittest discover -s tests

| File in `soki/` | Contenuto |
|---|---|
| `app.py` | Finestre, tasti rapidi, avvio |
| `studio.py` | Che cosa si sta guardando, istruzioni di studio |
| `corso.py` | Lettura dal browser, testo dei PDF, ricerca delle pagine |
| `termini.py` | Traduce la domanda nei termini delle slide, per la ricerca |
| `lingua.py` | In che lingua rispondere |
| `memoria.py` | Conversazioni e appunti |
| `apri.py` | Sceglie e apre un PDF su richiesta |
| `conti.py` | Rifà i conti delle risposte |
| `ripasso.py` | Domande da rivedere, a distanza di giorni |
| `mappa.py` | La mappa di un corso: argomenti, parti, slide e correzioni |
| `traccia.py` | Crea la mappa con il modello |
| `riassunto.py` | Riassume una lezione |
| `lavoro.py` | Ciò che mappa e riassunto hanno in comune: avanzamento, annullamento, precedenza alle domande |
| `spiego.py` | Confronta la spiegazione dello studente con i punti chiave delle slide |
| `orale.py` | Simula l'orale: raccolte, domande, rincalzi e giudizi |
| `dialogo.py` | Domande e risposte, in comune tra le due finestre |
| `motore.py` | Richieste al modello e risposte |
| `misure.py` | Tempi e token di ogni richiesta, per un pannello esterno |
| `scansioni.py` | Trascrive le pagine senza testo |
| `schema.py` | La forma delle risposte in JSON |
| `server.py`, `config.py` | Dove gira il modello (acceso da Soki o da altri) e impostazioni |
| `windows.py`, `velo.py` | Cattura dello schermo e scelta del rettangolo |
| `web/` | Aspetto e formule, con [KaTeX](https://katex.org) 0.19.4 (licenza MIT, incluso) |

Conversazioni (`memoria/`), `config.json` e modelli sono esclusi da Git.
