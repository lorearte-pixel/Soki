"use strict";
const $ = (id) => document.getElementById(id);
let api = null, occupata = false, risposta = null, testo = "", fonti = { documenti: [], sigle: [] }, mostrata = null, pezzo = "";

// "Analisi/lezione1.pdf" diventa "lezione1", o "Analisi · lezione1" se il corso non è quello della pagina aperta.
function breve(nome) {
  const [corso, ...resto] = nome.split("/");
  const file = nome.split("/").pop().replace(/\.pdf$/i, "");
  return resto.length && corso !== fonti.documenti[0].split("/")[0] ? `${corso} · ${file}` : file;
}

// Solo le pagine davvero date al modello diventano un pulsante: una citazione inventata resta segnata come tale.
function rimando(r) {
  if (!fonti.sigle.includes(r.sigla)) {
    const n = nodo("span", "inventata", `[${r.sigla}?]`);
    n.title = "Pagina non consultata: citazione da non considerare";
    return n;
  }
  const b = nodo("button", "rimando", `p. ${r.numero}`);
  if (r.documento) b.append(nodo("small", "", " " + breve(fonti.documenti[r.documento])));
  b.title = `Mostra la pagina\n${fonti.documenti[r.documento]}`;
  b.dataset.testo = `[${r.sigla}]`;
  const nome = fonti.documenti[r.documento];
  b.onclick = () => mostra(nome, r.numero, b);
  return b;
}

// La pagina si ingrandisce dal rimando premuto; con le frecce scorre nel loro verso.
async function mostra(nome, numero, da, verso) {
  const p = await api.pagina(nome, numero);
  if (!p) { if (!mostrata || !$("lettore").open) $("stato").textContent = `Non trovo più ${nome}, p. ${numero}.`; return; }
  mostrata = [nome, numero];
  const foglio = $("foglio"), l = $("lettore");
  await new Promise((fatto) => { foglio.onload = foglio.onerror = fatto; foglio.src = p.immagine; });  // così la finestra ha già la sua misura
  $("titolo").textContent = p.titolo;
  foglio.className = "";
  if (verso) { void foglio.offsetWidth; foglio.className = verso > 0 ? "avanti" : "indietro"; }
  if (l.open) return;
  l.showModal();
  if (!da) return;
  const r = da.getBoundingClientRect();
  l.style.transformOrigin = `${r.left + r.width / 2 - l.offsetLeft}px ${r.top + r.height / 2 - l.offsetTop}px`;
}

// La domanda dell'utente, a destra, con la sua pagina, l'eventuale ritaglio e il pezzo di risposta citato.
function fumetto(t, ritaglio, citazione, pagina, nome) {
  const d = $("testo").appendChild(nodo("div", "domanda"));
  disegna(d, t, false);
  if (ritaglio) { const i = nodo("img"); i.src = ritaglio; i.alt = "Pezzo di slide"; d.prepend(i); }
  if (citazione) citato(d, citazione);
  if (pagina) {
    const b = nodo("button", "posto", `p. ${pagina}`);
    b.title = "Mostra la pagina";
    b.onclick = () => mostra(nome, pagina, b);
    d.prepend(b);
  }
  return d;
}

function segna(b) { b.textContent = "Negli appunti"; b.disabled = true; }

// I conti rifatti da un programma di matematica. Con null il controllo è in corso.
function mostraConti(id, conti) {
  const b = document.querySelector(`[data-voce="${id}"]`);
  if (!b) return;
  b.parentElement.querySelector(".conti")?.remove();
  if (!conti) { b.after(nodo("span", "conti attesa", "Controllo i conti…")); return; }
  if (!conti.length) return;
  const no = conti.filter((c) => !c.torna).length, n = conti.length;
  const d = nodo("details", no ? "conti sbagliati" : "conti giusti");
  d.append(nodo("summary", "", no ? (no === 1 ? "⚠ Un conto non torna" : `⚠ ${no} conti non tornano`)
    : n === 1 ? "✓ Un conto rifatto: torna" : `✓ ${n} conti rifatti: tornano`));
  const elenco = d.appendChild(nodo("div", "elenco"));
  for (const c of [...conti].sort((x, y) => x.torna - y.torna)) {
    disegna(elenco.appendChild(nodo("div", c.torna ? "torna" : "no")), c.torna ? `✓ ${c.cosa}: $${c.giusto}$`
      : `✗ ${c.cosa}: qui sopra c'è $${c.scritto}$, rifacendo il conto viene $${c.giusto}$`, false);
  }
  elenco.append(nodo("div", "tenue", "Rifatti da un programma di matematica. Il ragionamento e i conti non elencati non sono controllati."));
  d.open = no > 0;
  b.after(d);
}

function barra(id, salvata, ripasso, giudizio) {
  if (!document.body.classList.contains("studio")) return;
  const b = $("testo").appendChild(nodo("div", "sotto-risposta")).appendChild(nodo("button", "salva", "Salva negli appunti"));
  b.dataset.voce = id;
  b.onclick = () => api.salva(id);
  if (salvata) segna(b);
  if (!ripasso) return;
  for (const [testo, classe] of [["La sapevo", "si"], ["Da rivedere", "no"]]) {
    const g = b.parentElement.appendChild(nodo("button", classe, testo));
    g.dataset.giudizio = id;
    g.onclick = () => api.giudica(id, classe === "si");
  }
  if (giudizio) segnaGiudizio(id, giudizio);
}

function segnaGiudizio(id, giudizio) {
  document.querySelectorAll(`[data-giudizio="${id}"]`).forEach((g) => {
    g.classList.toggle("scelto", g.classList.contains(giudizio === "sapevo" ? "si" : "no"));
  });
}

// Il ripasso: una scheda per volta. Prima solo la domanda, poi la risposta con la slide.
let schede = [], fatte = 0, cambio = false;

// I rimandi di una scheda valgono per i suoi PDF, non per quelli della conversazione aperta.
function disegnaScheda(dove, t, s) {
  const adesso = fonti;
  fonti = s.fonti;
  disegna($(dove), t, false);
  fonti = adesso;
}

async function apriRipasso() {
  schede = await api.ripasso();
  fatte = 0;
  if (!schede.length) return;
  $("scheda").showModal();
  mostraScheda();
}

function gira(su) {
  $("carta").classList.toggle("girata", su);
  $("fronte").inert = su;
  $("retro").inert = !su;
}

function mostraScheda() {
  const s = schede[fatte], carta = $("carta");
  carta.classList.add("ferma");  // la scheda nuova arriva già dalla parte della domanda
  gira(false);
  void carta.offsetWidth;
  carta.classList.remove("ferma");
  $("tacche").replaceChildren(...schede.map((_, i) => nodo("i", i < fatte ? "fatta" : "")));
  $("scarta").hidden = !s;
  $("scopri").textContent = s ? "Mostra la risposta" : "Chiudi";
  $("quale").textContent = s ? `${fatte + 1} di ${schede.length}` + (s.file ? ` · ${s.file}, p. ${s.pagina}` : "") : "";
  if (s) disegnaScheda("chiesta", s.domanda, s); else $("chiesta").textContent = "Finito per oggi.";
  $("scopri").focus();
}

async function scopri() {
  const s = schede[fatte];
  if (!s) { $("scheda").close(); return; }
  disegnaScheda("richiesta", s.domanda, s);
  disegnaScheda("tua", s.tua, s);
  disegnaScheda("commento", s.commento, s);
  $("slide").hidden = true;
  document.querySelector("#retro .scorre").scrollTop = 0;
  gira(true);
  const foto = await api.slide_ripasso(s.id);
  if (foto && s === schede[fatte]) { $("slide").src = foto; $("slide").hidden = false; }
}

async function rispostaScheda(sapevo) {
  const s = schede[fatte], d = $("scheda");
  if (!s || cambio) return;
  cambio = true;
  d.className = sapevo ? "sapevo" : "rivedo";  // esce di lato, poi arriva la prossima
  setTimeout(() => {
    fatte += 1;
    mostraScheda();
    d.className = "arriva";
    cambio = false;
  }, 260);
  const giorni = await api.esito_ripasso(s.id, sapevo);
  $("stato").textContent = sapevo === null ? "Tolta dal ripasso." : giorni === null ? "Imparata: non la ripropongo più."
    : giorni === 1 ? "Te la ripropongo da domani." : `Te la ripropongo tra ${giorni} giorni.`;
}

// L'albero dei PDF, sotto il pulsante "Cartella". Le cartelle restano aperte o chiuse come le si lascia.
const inOrdine = new Intl.Collator("it", { numeric: true }).compare; // "6 - OSI" prima di "10 - RPC"
const cartelleAperte = new Set();

function ramo(dove, file, percorso, aperto) {
  const sotto = new Map(), qui = [];
  for (const f of file) {
    const [primo, ...resto] = f.slice(percorso.length).split("/");
    if (!resto.length) qui.push(primo);
    else sotto.set(primo, [...(sotto.get(primo) || []), f]);
  }
  for (const nome of [...sotto.keys()].sort(inOrdine)) {
    const suo = `${percorso}${nome}/`, d = dove.appendChild(nodo("details")), s = d.appendChild(nodo("summary", "", nome));
    s.append(nodo("small", "", ` ${sotto.get(nome).length}`));
    d.open = cartelleAperte.has(suo);
    d.ontoggle = () => { if (d.open) cartelleAperte.add(suo); else cartelleAperte.delete(suo); };
    ramo(d.appendChild(nodo("div", "ramo")), sotto.get(nome), suo, aperto);
  }
  for (const nome of qui.sort(inOrdine)) {
    const b = dove.appendChild(nodo("button", percorso + nome === aperto ? "foglia aperta" : "foglia", nome.replace(/\.pdf$/i, "")));
    b.title = percorso + nome === aperto ? "È quello che stai guardando" : "Apri nel browser";
    b.onclick = () => { $("albero").hidePopover(); api.apri(percorso + nome, null); };
  }
}

async function apriAlbero() {
  const sotto = $("cartella").getBoundingClientRect().bottom + 6;
  $("albero").style.top = `${sotto}px`;
  $("albero").style.maxHeight = `calc(100vh - ${sotto + 10}px)`;
  const a = await api.albero();
  $("cambia").textContent = a ? "Cambia cartella…" : "Scegli la cartella dei corsi…";
  $("rami").replaceChildren();
  if (!a) return;
  if (a.aperto) for (let i = a.aperto.indexOf("/"); i > 0; i = a.aperto.indexOf("/", i + 1)) cartelleAperte.add(a.aperto.slice(0, i + 1));
  $("rami").append(nodo("div", "radice", a.nome));
  if (!a.file.length) $("rami").append(nodo("div", "radice", "Nessun PDF: aggiungine quando vuoi."));
  ramo($("rami"), a.file, "", a.aperto);
  if (a.tagliata) $("rami").append(nodo("div", "radice", `Sono troppi: ne vedi solo ${a.file.length}.`));
  $("rami").querySelector(".aperta")?.scrollIntoView({ block: "nearest" });
}

const azioni = {
  stato: (t) => { $("stato").textContent = t; },
  guardo: (g) => {
    if (fase) guardato = [g.titolo || "Nessuna slide", g.sotto]; else insegna(g.titolo || "Nessuna slide", g.sotto);
    if (g.titolo) $("benvenuto").lastChild.replaceChildren("Sto guardando ", nodo("b", "", g.titolo), nodo("br"), g.sotto);
  },
  pulisci: () => { $("testo").replaceChildren(); $("altrove").hidden = true; citaPezzo(null); },
  riprendi: (voci) => {
    const adesso = fonti;
    for (const v of voci) {
      fumetto(v.domanda, v.ritaglio, v.citazione, v.pagina, v.fonti.documenti[0]);
      fonti = v.fonti;
      disegna($("testo").appendChild(nodo("div", "risposta")), v.risposta, false);
      barra(v.id, v.salvata, v.ripasso, v.giudizio);
      if (v.conti) mostraConti(v.id, v.conti);
    }
    fonti = adesso;
    $("ricomincia").hidden = !voci.length;
    $("testo").scrollTop = $("testo").scrollHeight;
    pronte(false);
  },
  voce: (v) => { barra(v.id, false, v.ripasso); $("ricomincia").hidden = false; },
  giudicata: (g) => segnaGiudizio(g.id, g.giudizio),
  ripasso: (n) => { $("ripasso").hidden = !n; $("ripasso").lastChild.textContent = n; },
  conti: (c) => mostraConti(c.id, c.conti),
  salvata: (id) => { const b = document.querySelector(`[data-voce="${id}"]`); if (b) segna(b); },
  altrove: (a) => {
    $("altrove").hidden = !a;
    if (a) $("dove").textContent = `Su ${a.nome} hai già ${a.domande === 1 ? "una domanda" : a.domande + " domande"}.`;
  },
  nota: (t) => { if ($("testo").childElementCount) $("testo").append(nodo("div", "nota", t)); },
  anteprima: (dati) => { $("anteprima").src = dati; $("anteprima").hidden = false; },
  domanda: (q) => {
    chiudiMappa();
    chiudiRiassunti();
    const d = fumetto(q.testo, q.ritaglio, q.citazione, q.pagina, fonti.documenti[0]);
    if ($("campo").value.trim() === q.testo) { $("campo").value = ""; anteprimaFormula(); }
    risposta = $("testo").appendChild(nodo("div", "risposta"));
    risposta.appendChild(nodo("div", "punti")).append(nodo("i"), nodo("i"), nodo("i"));
    testo = "";
    arrivi = [];
    mostrate = 0;
    d.scrollIntoView({ block: "start" });
  },
  pezzo: (t) => { testo += t; disegna(risposta, testo, true); sfuma(risposta); },
  occupata: (v) => {
    occupata = v;
    document.body.classList.toggle("occupata", v);
    $("invio").setAttribute("aria-label", $("invio").title = v ? "Ferma" : "Chiedi");
    if (v) { pronte(false); nascondiBarretta(); }
    if (!v && risposta) { if (testo) { disegna(risposta, testo, false); sfuma(risposta); } else risposta.remove(); risposta = null; }
  },
  // Più PDF vanno bene per la stessa richiesta: si sceglie con un clic.
  scelte: (lista) => {
    const d = $("testo").appendChild(nodo("div", "scelte"));
    for (const s of lista) {
      const b = d.appendChild(nodo("button", "", s.nome.replace(/\.pdf$/i, "").replace("/", " · ") + (s.pagina ? `, p. ${s.pagina}` : "")));
      b.onclick = () => api.apri(s.nome, s.pagina);
    }
    d.scrollIntoView({ block: "end" });
  },
  cartella: (c) => { $("cartella").title = `I PDF in ${c}`; },
  fonti: (f) => { fonti = f; },
  orale: (d) => orale[d.fase](d),
  mappa: (d) => avanzaMappa(d),
  riassunto: (d) => avanzaRiassunto(d),
  spiego: (d) => avanzaSpiego(d),
  allega: (dati) => { chiudiMappa(); chiudiRiassunti(); allega(dati); $("campo").focus(); },
  fuoco: () => $("campo").focus(),
};

// Fa comparire in dissolvenza le lettere appena arrivate. A ogni pezzo la risposta si ridisegna da capo, quindi `arrivi` ricorda
// da quale lettera comincia ogni pezzo recente e quando è arrivato: il ritardo negativo riprende la dissolvenza da dov'era.
let arrivi = [], mostrate = 0;
function sfuma(dove) {
  const ora = performance.now(), parti = [];
  let quante = 0;
  const giro = document.createTreeWalker(dove, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT, (n) => n.nodeType === 3 ? NodeFilter.FILTER_ACCEPT
    : n.parentElement.closest(".formula") ? NodeFilter.FILTER_REJECT : n.matches(".formula") ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_SKIP);
  while (giro.nextNode()) {  // una formula conta come una lettera
    const lunga = giro.currentNode.nodeType === 3 ? giro.currentNode.data.length : 1;
    parti.push([giro.currentNode, quante, lunga]);
    quante += lunga;
  }
  if (quante > mostrate) arrivi.push({ da: mostrate, quando: ora });
  mostrate = quante;
  arrivi = arrivi.filter((a) => ora - a.quando < 400);
  const quando = (lettera) => arrivi.findLast((a) => a.da <= lettera)?.quando;
  const nuova = (n, q) => { n.classList.add("nuova"); n.style.setProperty("--da", `${q - ora}ms`); return n; };
  for (const [n, inizio, lunga] of parti) {
    if (!arrivi.length || inizio + lunga <= arrivi[0].da) continue;
    if (n.nodeType !== 3) { if (quando(inizio)) nuova(n, quando(inizio)); continue; }
    const tagli = [0, ...arrivi.map((a) => a.da - inizio).filter((t) => t > 0 && t < lunga), lunga];
    n.replaceWith(...tagli.slice(0, -1).map((t, i) => {
      const pezzo = n.data.slice(t, tagli[i + 1]), q = quando(inizio + t);
      return q ? nuova(nodo("span", "", pezzo), q) : pezzo;
    }));
  }
}

// Chiamata dal programma con una lista di [nome, dato].
function ricevi(eventi) {
  const t = $("testo");
  const inFondo = t.scrollHeight - t.scrollTop - t.clientHeight < 40;
  for (const [nome, dato] of eventi) azioni[nome](dato);
  // Chi è risalito a rileggere resta dov'è.
  if (inFondo && eventi.some(([n]) => n === "pezzo" || n === "occupata" || n === "conti")) t.scrollTop = t.scrollHeight;
}

// Il pulsante è d'oro solo quando c'è qualcosa da mandare.
function segnaInvio() { $("invio").classList.toggle("vuoto", !$("campo").value.trim() && $("allegato").hidden); }

function anteprimaFormula() {
  const v = $("campo").value;
  $("prova").hidden = !dividi(v).some((p) => p.tipo === "formula");
  if (!$("prova").hidden) disegna($("prova"), v, true);
  $("campo").style.height = "auto";
  $("campo").style.height = Math.min($("campo").scrollHeight, 140) + "px";
  segnaInvio();
}

const semplice = '<path d="M9 18h6M10 21h4M8 14a6 6 0 1 1 8 0c-.7.7-1 1.3-1 2H9c0-.7-.3-1.3-1-2z"/>';
const icone = {
  "Spiegami questo pezzo": '<path d="M6 2v14a2 2 0 0 0 2 2h14M2 6h14a2 2 0 0 1 2 2v14"/>',
  "Spiegamelo semplice": semplice,
  "Da dove viene?": '<circle cx="6" cy="18" r="2.5"/><circle cx="18" cy="6" r="2.5"/><path d="M8.5 18H15a3 3 0 0 0 0-6H9a3 3 0 0 1 0-6h6.5"/>',
  "Fammi un esempio": '<path d="M4 20l1-5L16 4l4 4L9 19zM13.5 6.5l4 4"/>',
  "A cosa serve?": '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1"/>',
  "Interrogami": '<path d="M4 5h16v11H11l-5 4v-4H4zM10 9a2 2 0 1 1 2.5 1.9V12M12.5 14v.01"/>',
  "Spiega": semplice,
  "Che errore è?": '<path d="M12 4l9 16H3zM12 10v4M12 17v.01"/>',
  "Traduci": '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c5 5 5 13 0 18M12 3c-5 5-5 13 0 18"/>',
  "Copia il testo": '<path d="M9 9h11v11H9zM5 15H4V4h11v1"/>',
};

// Le domande pronte spuntano da sole. Il ritardo evita che scattino o scappino per un movimento veloce del mouse.
let attesaPronte = 0;
function pronte(su, ritardo = 0) {
  clearTimeout(attesaPronte);
  if (ritardo) { attesaPronte = setTimeout(pronte, ritardo, su); return; }
  su = (su || !$("testo").childElementCount && !$("campo").value.trim()) && !occupata && !cita && !fase;  // senza conversazione restano in vista
  $("pronte").classList.toggle("su", su);
  $("pronte").inert = !su;
}

function preparaPronte() {
  const basso = document.querySelector("footer"), campo = $("campo");
  const seVuoto = () => { if (!campo.value.trim()) pronte(true); };
  basso.onmouseenter = (e) => { if (!e.buttons) pronte(true, 150); };  // con un tasto premuto si sta selezionando del testo
  basso.onmouseleave = () => pronte(false, 350);
  // Il cursore può arrivare nel campo da solo, per esempio tornando alla finestra: conta solo se ce lo mette l'utente.
  campo.addEventListener("click", seVuoto);
  campo.addEventListener("keyup", (e) => { if (e.key === "Tab") seVuoto(); });
  campo.addEventListener("input", () => pronte(!campo.value.trim()));
  window.addEventListener("blur", () => pronte(false));
  basso.addEventListener("focusout", (e) => { if (e.relatedTarget && !basso.contains(e.relatedTarget)) pronte(false); });
  basso.addEventListener("keydown", (e) => {
    if (e.key !== "Escape") return;
    if (!$("pronte").classList.contains("su")) { if (cita) citaPezzo(null); else allega(null); return; }
    pronte(false);
    campo.focus();
  });
  pronte(false);
}

// Il pezzo di slide scelto resta sopra la barra finché la domanda parte o lo si toglie. Senza dati, lo toglie.
function allega(dati) {
  $("allegato").hidden = !dati;
  if (dati) $("allegato").firstChild.src = dati; else $("allegato").firstChild.removeAttribute("src");
  segnaposto();
  segnaInvio();
}
const domandaVuota = $("campo").placeholder;
function segnaposto() {
  if (fase) return;  // all'orale il campo ha la sua scritta
  $("campo").placeholder = cita ? "Chiedi qualcosa su questo pezzo" : $("allegato").hidden ? domandaVuota : "Aggiungi una domanda, o premi Invio";
}

// Il pezzo allegato e quello citato vanno con la domanda, scritta o di un pulsante.
async function manda(domanda, pulsante) {
  const conPezzo = !$("allegato").hidden;
  const partita = await api.chiedi(domanda, pulsante, $("meglio").checked, conPezzo, cita ? cita.testo : "", cita ? cita.voce : "");
  if (partita && conPezzo) allega(null);
  if (partita && cita) citaPezzo(null);
  return partita;
}

async function invia() {
  if (fase) { rispondiOrale(); return; }
  if (occupata) { api.ferma(); return; }
  const v = $("campo").value.trim();
  if (v) { if (await manda(v, false)) { $("campo").value = ""; anteprimaFormula(); } }
  else if (!$("allegato").hidden) manda(pezzo, true);
}

window.addEventListener("pywebviewready", async () => {
  api = window.pywebview.api;
  ganci.copia = (t) => api.copia(t);
  ganci.rimando = rimando;
  const c = await api.configura();
  document.body.classList.add(c.tipo);
  for (const [i, nome] of c.pronte.entries()) {
    const scegli = nome === c.pezzo;
    const b = nodo("button", scegli ? "principale" : "", nome);
    b.style.setProperty("--i", i);
    if (icone[nome]) b.insertAdjacentHTML("afterbegin", `<svg viewBox="0 0 24 24" aria-hidden="true">${icone[nome]}</svg>`);
    // Con un pezzo già allegato lo manda; altrimenti lo fa scegliere, e una domanda già scritta parte subito.
    b.onclick = () => !scegli ? manda(nome, true) : $("allegato").hidden ? api.ritaglia($("campo").value, $("meglio").checked) : invia();
    if (scegli) b.title = "Trascina un rettangolo sulla slide (Ctrl+Alt+P), poi scrivi che cosa vuoi sapere o premi Invio.";
    $("pronte").append(b);
  }
  pezzo = c.pezzo;
  $("togli").onclick = () => { allega(null); $("campo").focus(); };
  rispiega = c.rispiega;
  preparaPronte();
  preparaEvidenzia();
  preparaOrale();
  const ora = new Date().getHours();
  $("benvenuto").children[1].textContent = ora < 5 || ora > 17 ? "Buonasera" : ora < 13 ? "Buongiorno" : "Buon pomeriggio";
  $("benvenuto").lastChild.textContent = c.tipo === "cattura" ? "Cattura una zona dello schermo e chiedimi che cosa vuoi sapere." : "Apri una slide nel browser e chiedi.";
  $("spegni").hidden = !c.spegnibile;
  if (c.tipo === "cattura") {  // qui catturare è l'azione principale: sta fuori dal menu
    $("altro").before($("cattura"));
    $("altro").hidden = !c.spegnibile;
    $("guardo").lastChild.textContent = "Cattura";
  }
  $("menu").onclick = (e) => { if (e.target.closest("button") !== $("ricomincia")) $("menu").hidePopover(); };
  $("cattura").onclick = () => api.cattura();
  $("spegni").onclick = () => api.spegni();
  $("appunti").onclick = () => api.appunti();
  $("ripasso").onclick = apriRipasso;
  $("scopri").onclick = scopri;
  $("si").onclick = () => rispostaScheda(true);
  $("no").onclick = () => rispostaScheda(false);
  $("scarta").onclick = () => rispostaScheda(null);
  $("basta").onclick = () => $("scheda").close();
  $("albero").onbeforetoggle = (e) => { if (e.newState === "open") apriAlbero(); };
  $("cambia").onclick = () => { $("albero").hidePopover(); api.cartella(); };
  $("mostra").onclick = () => api.mostra();
  $("ricomincia").onclick = () => {
    const b = $("ricomincia"), scritta = b.lastChild;
    if (b.dataset.sicuro) { api.ricomincia(); b.hidden = true; $("menu").hidePopover(); }
    scritta.textContent = b.dataset.sicuro ? "Ricomincia" : "Cancello la chat di tutto il PDF?";
    if (b.dataset.sicuro) delete b.dataset.sicuro; else {
      b.dataset.sicuro = "1";
      setTimeout(() => { delete b.dataset.sicuro; scritta.textContent = "Ricomincia"; }, 4000);
    }
  };
  $("invio").onclick = invia;
  $("campo").oninput = anteprimaFormula;
  $("campo").onkeydown = (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); if (!occupata) invia(); } };
  $("prima").onclick = () => mostra(mostrata[0], mostrata[1] - 1, null, -1);
  $("dopo").onclick = () => mostra(mostrata[0], mostrata[1] + 1, null, 1);
  $("nel-browser").onclick = () => { api.apri(...mostrata); $("lettore").close(); };
  $("chiudi").onclick = () => $("lettore").close();
  $("lettore").onclick = (e) => { if (e.target === $("lettore")) $("lettore").close(); };
  $("lettore").onkeydown = (e) => { if (e.key === "ArrowLeft") $("prima").click(); if (e.key === "ArrowRight") $("dopo").click(); };
  api.pronta();
});
