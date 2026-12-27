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
  const nome = fonti.documenti[r.documento];
  b.onclick = () => mostra(nome, r.numero);
  return b;
}

async function mostra(nome, numero) {
  const p = await api.pagina(nome, numero);
  if (!p) { if (!mostrata || !$("lettore").open) $("stato").textContent = `Non trovo più ${nome}, p. ${numero}.`; return; }
  mostrata = [nome, numero];
  $("foglio").src = p.immagine;
  $("titolo").textContent = p.titolo;
  if (!$("lettore").open) $("lettore").showModal();
}

// La domanda dell'utente, a destra, con l'eventuale ritaglio.
function fumetto(t, ritaglio) {
  const d = $("testo").appendChild(nodo("div", "domanda"));
  disegna(d, t, false);
  if (ritaglio) { const i = nodo("img"); i.src = ritaglio; i.alt = "Pezzo di slide"; d.prepend(i); }
  return d;
}

function segna(b) { b.textContent = "Negli appunti ✓"; b.disabled = true; }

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
  for (const c of [...conti].sort((x, y) => x.torna - y.torna)) {
    disegna(d.appendChild(nodo("div", c.torna ? "torna" : "")), c.torna ? `✓ ${c.cosa}: $${c.giusto}$`
      : `✗ ${c.cosa}: qui sopra c'è $${c.scritto}$, rifacendo il conto viene $${c.giusto}$`, false);
  }
  d.append(nodo("div", "tenue", "Rifatti da un programma di matematica. Il ragionamento e i conti non elencati non sono controllati."));
  d.open = no > 0;
  b.after(d);
}

function barra(id, salvata, ripasso, giudizio) {
  if (!document.body.classList.contains("studio")) return;
  const b = $("testo").appendChild(nodo("div", "sotto-risposta")).appendChild(nodo("button", "", "Salva negli appunti"));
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
let schede = [], fatte = 0;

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

function mostraScheda() {
  const s = schede[fatte];
  $("retro").hidden = true;
  $("scopri").hidden = $("scarta").hidden = !s;
  $("quale").textContent = s ? `Ripasso · ${fatte + 1} di ${schede.length}` + (s.file ? ` · ${s.file}, p. ${s.pagina}` : "") : "Ripasso";
  if (!s) { $("chiesta").textContent = "Finito per oggi."; $("basta").focus(); return; }
  disegnaScheda("chiesta", s.domanda, s);
  $("scheda").scrollTop = 0;
  $("scopri").focus();
}

async function scopri() {
  const s = schede[fatte];
  $("scopri").hidden = true;
  disegnaScheda("tua", s.tua, s);
  disegnaScheda("commento", s.commento, s);
  $("slide").hidden = true;
  $("retro").hidden = false;
  const foto = await api.slide_ripasso(s.id);
  if (foto && s === schede[fatte]) { $("slide").src = foto; $("slide").hidden = false; }
}

async function rispostaScheda(sapevo) {
  const s = schede[fatte];
  fatte += 1;
  mostraScheda();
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
    b.title = percorso + nome === aperto ? "È quello che stai guardando" : "Apri in Chrome";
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
    $("guardo").firstChild.textContent = g.titolo;
    $("guardo").lastChild.textContent = g.sotto;
    $("guardo").title = `${g.titolo}\n${g.sotto}`;
  },
  pulisci: () => { $("testo").replaceChildren(); $("altrove").hidden = true; },
  riprendi: (voci) => {
    const adesso = fonti;
    for (const v of voci) {
      fumetto(v.domanda, v.ritaglio);
      fonti = v.fonti;
      disegna($("testo").appendChild(nodo("div", "risposta")), v.risposta, false);
      barra(v.id, v.salvata, v.ripasso, v.giudizio);
      if (v.conti) mostraConti(v.id, v.conti);
    }
    fonti = adesso;
    $("ricomincia").hidden = !voci.length;
    $("testo").scrollTop = $("testo").scrollHeight;
  },
  voce: (v) => { barra(v.id, false, v.ripasso); $("ricomincia").hidden = false; },
  giudicata: (g) => segnaGiudizio(g.id, g.giudizio),
  ripasso: (n) => { $("ripasso").hidden = !n; $("ripasso").lastChild.textContent = n; },
  conti: (c) => mostraConti(c.id, c.conti),
  salvata: (id) => { const b = document.querySelector(`[data-voce="${id}"]`); if (b) segna(b); },
  altrove: (a) => {
    $("altrove").hidden = !a;
    if (a) $("dove").textContent = `A p. ${a.pagina} hai già ${a.domande === 1 ? "una domanda" : a.domande + " domande"}.`;
  },
  nota: (t) => { if ($("testo").childElementCount) $("testo").append(nodo("div", "nota", t)); },
  anteprima: (dati) => { $("anteprima").src = dati; $("anteprima").hidden = false; },
  domanda: (q) => {
    const d = fumetto(q.testo, q.ritaglio);
    if ($("campo").value.trim() === q.testo) { $("campo").value = ""; anteprimaFormula(); }
    risposta = $("testo").appendChild(nodo("div", "risposta"));
    risposta.append(nodo("span", "attesa", "…"));
    testo = "";
    d.scrollIntoView({ block: "start" });
  },
  pezzo: (t) => { testo += t; disegna(risposta, testo, true); },
  occupata: (v) => {
    occupata = v;
    document.body.classList.toggle("occupata", v);
    $("invio").setAttribute("aria-label", $("invio").title = v ? "Ferma" : "Chiedi");
    document.querySelectorAll("#pronte button").forEach((b) => { b.disabled = v; });
    if (!v && risposta) { if (testo) disegna(risposta, testo, false); else risposta.remove(); risposta = null; }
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
  allega: (dati) => { allega(dati); $("campo").focus(); },
  fuoco: () => $("campo").focus(),
};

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

// I pulsanti in basso si possono nascondere; chi era in fondo alla conversazione ci resta.
function tendina(chiusa) {
  const t = $("testo"), inFondo = t.scrollHeight - t.scrollTop - t.clientHeight < 40;
  $("pronte").hidden = chiusa;
  $("tendina").textContent = chiusa ? "▲" : "▼";
  $("tendina").title = chiusa ? "Mostra i pulsanti" : "Nascondi i pulsanti";
  $("tendina").setAttribute("aria-expanded", String(!chiusa));
  if (inFondo) t.scrollTop = t.scrollHeight;
}

// Il pezzo di slide scelto resta sopra la barra finché la domanda parte o lo si toglie. Senza dati, lo toglie.
function allega(dati) {
  $("allegato").hidden = !dati;
  if (dati) $("allegato").firstChild.src = dati; else $("allegato").firstChild.removeAttribute("src");
  $("campo").placeholder = dati ? "Aggiungi una domanda, o premi Invio" : domandaVuota;
  segnaInvio();
}
const domandaVuota = $("campo").placeholder;

// Se c'è un pezzo allegato va con la domanda, scritta o di un pulsante.
async function manda(domanda, pulsante) {
  const conPezzo = !$("allegato").hidden;
  const partita = await api.chiedi(domanda, pulsante, $("meglio").checked, conPezzo);
  if (partita && conPezzo) allega(null);
  return partita;
}

async function invia() {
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
  for (const nome of c.pronte) {
    const scegli = nome === c.pezzo;
    const b = nodo("button", scegli ? "principale" : "", nome);
    // Con un pezzo già allegato lo manda; altrimenti lo fa scegliere, e una domanda già scritta parte subito.
    b.onclick = () => !scegli ? manda(nome, true) : $("allegato").hidden ? api.ritaglia($("campo").value, $("meglio").checked) : invia();
    if (scegli) b.title = "Trascina un rettangolo sulla slide (Ctrl+Alt+P), poi scrivi che cosa vuoi sapere o premi Invio.";
    $("pronte").append(b);
  }
  pezzo = c.pezzo;
  $("togli").onclick = () => { allega(null); $("campo").focus(); };
  tendina(c.chiusa);
  $("tendina").onclick = () => { const chiusa = !$("pronte").hidden; tendina(chiusa); api.tendina(chiusa); };
  $("spegni").hidden = !c.spegnibile;
  if (c.tipo === "cattura") {  // qui catturare è l'azione principale: sta fuori dal menu
    $("altro").before($("cattura"));
    $("altro").hidden = !c.spegnibile;
    azioni.guardo({ titolo: "Soki", sotto: "Cattura" });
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
    scritta.textContent = b.dataset.sicuro ? "Ricomincia" : "Cancello questa conversazione?";
    if (b.dataset.sicuro) delete b.dataset.sicuro; else {
      b.dataset.sicuro = "1";
      setTimeout(() => { delete b.dataset.sicuro; scritta.textContent = "Ricomincia"; }, 4000);
    }
  };
  $("invio").onclick = invia;
  $("campo").oninput = anteprimaFormula;
  $("campo").onkeydown = (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); if (!occupata) invia(); } else if (e.key === "Escape") allega(null); };
  $("prima").onclick = () => mostra(mostrata[0], mostrata[1] - 1);
  $("dopo").onclick = () => mostra(mostrata[0], mostrata[1] + 1);
  $("chiudi").onclick = () => $("lettore").close();
  $("lettore").onclick = (e) => { if (e.target === $("lettore")) $("lettore").close(); };
  $("lettore").onkeydown = (e) => { if (e.key === "ArrowLeft") $("prima").click(); if (e.key === "ArrowRight") $("dopo").click(); };
  api.pronta();
});
