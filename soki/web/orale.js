// Simula l'orale: la scelta dell'argomento, le domande e com'è andata. Che cosa chiedere lo decide il programma.
"use strict";
let fase = null, attesa = false, argomento = null, guardato = null;  // guardato: il titolo da rimettere all'uscita

function insegna(titolo, sotto) { $("guardo").firstChild.textContent = titolo; $("guardo").lastChild.textContent = sotto; $("guardo").title = `${titolo}\n${sotto}`; }

function entraFase(f) {
  if (!fase && f) { guardato = [...$("guardo").children].map((n) => n.textContent); pronte(false); nascondiBarretta(); allega(null); citaPezzo(null); }
  fase = f;
  document.body.classList.toggle("orale", !!f);
  document.body.dataset.fase = f || "";
  if (!f) { insegna(...guardato); $("orale").replaceChildren(); aspettaOrale(false); $("campo").placeholder = domandaVuota; pronte(false); }
}

// Mentre si aspetta il modello non si può rispondere, ma si può già scrivere.
function aspettaOrale(v) {
  attesa = v;
  $("orale").querySelector(".punti")?.remove();
  if (v) mettiOrale(nodo("div", "punti")).append(nodo("i"), nodo("i"), nodo("i"));
  const aiuti = fase === "domande" && !v;
  $("aiuti").classList.toggle("su", aiuti);
  $("aiuti").inert = !aiuti;
  if (aiuti) $("campo").focus();
}

function mettiOrale(n) { $("orale").append(n); $("orale").scrollTop = $("orale").scrollHeight; return n; }

function detto(classe, t) { const n = nodo("div", classe); disegna(n, t, false); return mettiOrale(n); }

function bottone(classe, t, fa) { const b = nodo("button", classe, t); b.onclick = fa; return b; }

function vista(titolo, sotto) {
  aspettaOrale(false);
  $("orale").replaceChildren(nodo("h1", "", titolo), nodo("p", "sotto", sotto));
  $("orale").scrollTop = 0;
}

async function apriOrale() {
  if (!occupata) { entraFase("scelta"); insegna("Simula l'orale", ""); vista("Simula l'orale", ""); aspettaOrale(true); }
  if (!await api.orale(null) && fase) entraFase(null);
}

function preparaVia(t, fa) { mettiOrale(bottone("via", t, fa)); $("orale").scrollTop = 0; }

const orale = {
  scelta: (d) => {
    entraFase("scelta");
    insegna("Simula l'orale", d.corso || "");
    vista("Simula l'orale", "Domande vere dalle tue raccolte. Soki incalza, poi ti dice com'è andata.");
    if (!d.corsi.length) {
      mettiOrale(nodo("p", "", "Non trovo raccolte di domande. Metti nella cartella del corso un PDF con “domande” nel nome, poi riprova."));
      preparaVia("Riprova", () => api.orale(null));
      return;
    }
    if (d.corsi.length > 1) {
      const c = mettiOrale(nodo("div", "corsi"));
      for (const nome of d.corsi) c.append(bottone(nome === d.corso ? "scelto" : "", nome, () => api.orale(nome)));
    }
    if (!d.corso) return;
    if (d.da_leggere) {
      mettiOrale(nodo("p", "", `La prima volta devo leggere le tue raccolte (${d.da_leggere.join(", ")}) e dividere le domande per argomento. Ci vogliono alcuni minuti, poi resta tutto pronto.`));
      preparaVia("Leggi le domande", () => { $("orale").lastChild.remove(); aspettaOrale(true); api.orale_leggi(); });
      return;
    }
    const lista = [{ nome: null, a_voce: 1 }, ...d.argomenti], piu = Math.max(1, ...d.argomenti.map((a) => a.quante));
    if (!lista.some((a) => a.nome === argomento && a.a_voce)) argomento = null;
    for (const a of lista) {
      const b = mettiOrale(bottone("argomento", "", () => {
        argomento = a.nome;
        $("orale").querySelectorAll(".argomento").forEach((x) => x.setAttribute("aria-pressed", x === b));
      }));
      b.setAttribute("aria-pressed", a.nome === argomento);
      b.disabled = !a.a_voce;
      b.append(nodo("span", "", a.nome || "Misto"));
      const q = b.appendChild(nodo("span", a.nome ? "quanto" : ""));
      if (a.nome) { q.title = `Nella raccolta: ${a.quante} ${a.quante === 1 ? "volta" : "volte"}`; q.append(nodo("i")); q.firstChild.style.width = `${100 * a.quante / piu}%`; }
      b.append(nodo("small", a.esito || "", !a.nome ? "consigliato" : !a.a_voce ? "solo disegni" : a.esito === "bene" ? "andato bene" : a.esito ? "da rivedere" : "mai provato"));
    }
    preparaVia("Comincia: 3 domande", () => { $("orale").replaceChildren(); entraFase("domande"); $("campo").placeholder = "Rispondi come faresti a voce"; aspettaOrale(true); api.orale_comincia(argomento); });
  },
  preparo: (d) => { aspettaOrale(true); $("orale").lastChild.before($("orale").querySelector(".passo") || nodo("p", "passo")); $("orale").querySelector(".passo").textContent = d.testo; },
  domanda: (d) => {
    aspettaOrale(false);
    insegna("Simula l'orale", `Domanda ${d.n} di ${d.di}`);
    mettiOrale(nodo("div", "divisorio", `Domanda ${d.n}`));
    detto("prof", d.testo).title = `Nella raccolta: ${d.raccolta}`;
    $("indizio").hidden = false;
  },
  rincalzo: (d) => { aspettaOrale(false); detto("prof", d.testo); $("indizio").hidden = false; },
  indizio: (d) => { aspettaOrale(false); detto("indizio", d.testo); },
  errore: (d) => {
    aspettaOrale(true);
    aspettaOrale(false);
    attesa = true;
    $("aiuti").classList.remove("su");
    const n = mettiOrale(nodo("div", "guaio"));
    n.append(nodo("p", "", d.testo), bottone("", d.indietro ? "Scegli un altro argomento" : "Riprova", () => { n.remove(); if (d.indietro) api.orale(null); else { aspettaOrale(true); api.orale_riprova(); } }));
    $("orale").scrollTop = $("orale").scrollHeight;
  },
  resoconto: (d) => {
    entraFase("esito");
    insegna("Com'è andata", d.corso);
    vista("", "");
    for (const v of d.voci) mettiOrale(nodo("div", "voto")).dataset.id = v.id;
    preparaVia("Un altro giro", () => api.orale(d.corso));
    d.voci.forEach(scriviVoto);
  },
  giudizio: (d) => scriviVoto(d.voce),
  fuori: () => entraFase(null),
};

function scriviVoto(v) {
  const n = $("orale").querySelector(`[data-id="${v.id}"]`);
  if (!n) return;
  const adesso = fonti, g = v.giudizio, stato = v.stato === "valuto" ? "valuto" : v.bene ? "bene" : v.bene === false ? "rivedere" : "";
  fonti = v.fonti;  // i rimandi valgono per le slide di questa domanda
  n.dataset.stato = stato;
  const t = nodo("h2", "", v.testo[0].toUpperCase() + v.testo.slice(1));
  t.append(nodo("small", stato, v.stato === "valuto" ? "Sto valutando…" : stato === "bene" ? "Bene" : stato ? "Da rivedere" : "Decidi tu"));
  n.replaceChildren(t);
  const riga = (classe, segno, testo) => { const r = n.appendChild(nodo("div", `riga ${classe}`)); r.append(nodo("b", "", segno)); disegna(r.appendChild(nodo("div")), testo, false); };
  if (v.muto) riga("male", "→", "Non hai risposto: riparti dalla slide.");
  if (v.stato === "incerta") riga("", "?", "Non sono riuscito a valutarla: confronta la tua risposta con la slide.");
  if (g) {
    if (g.esito === "bene") riga("bene", "✓", "Corretta e completa nell'essenziale.");
    for (const e of g.errori) riga("male", "✗", `Hai detto: “${e.detto}”\n${e.correzione} [${e.pagina}]`);
    for (const m of g.manca) riga("", "→", `Mancava: ${m}`);
    const d = n.appendChild(nodo("details"));
    d.open = v.muto;
    d.append(nodo("summary", "", "Che cosa dicono le slide"));
    for (const s of g.slide) disegna(d.appendChild(nodo("div")), `${s.dice} [${s.pagina}]`, false);
  }
  fonti = adesso;
  if (v.stato !== "valuto") {
    if (stato !== "bene") {
      const f = n.appendChild(nodo("img"));
      f.alt = "La slide della risposta";
      f.title = "Ingrandisci";
      f.onclick = () => mostra(v.slide.nome, v.slide.numero, f);
      api.pagina(v.slide.nome, v.slide.numero).then((p) => { if (p) f.src = p.immagine; else f.remove(); });
    }
    const s = n.appendChild(nodo("div", "sotto-risposta"));
    for (const [testo, classe, bene] of [["La sapevo", "si", true], ["Da rivedere", "no", false]]) s.append(bottone(v.bene === bene ? `${classe} scelto` : classe, testo, () => api.orale_decide(v.id, bene)));
  }
  const stati = [...$("orale").querySelectorAll(".voto")].map((x) => x.dataset.stato), bene = stati.filter((x) => x === "bene").length, no = stati.filter((x) => x === "rivedere").length;
  const manca = stati.length - bene - no, valuto = stati.includes("valuto");
  $("orale").querySelector("h1").textContent = manca ? "Vediamo com'è andata" : `${bene} su ${stati.length} ${stati.length === 1 ? "andata" : "andate"} bene`;
  $("orale").querySelector(".sotto").textContent = no ? `${no === 1 ? "Una domanda è finita" : `${no} domande sono finite`} nel ripasso. Se non sei d'accordo, cambia tu.`
    : valuto ? "Confronto le tue risposte con le slide: può volerci un minuto." : manca ? "Dove non sono riuscito a valutare, decidi tu." : "Niente da ripassare.";
}

async function rispondiOrale() {
  const v = $("campo").value.trim();
  if (fase !== "domande" || attesa || !v) return;
  attesa = true;
  if (!await api.orale_rispondi(v)) { attesa = false; return; }
  $("campo").value = "";
  anteprimaFormula();
  dettoDaMe(v);
}

function dettoDaMe(t) { detto("domanda", t); if (fase === "domande") aspettaOrale(true); }

function preparaOrale() {
  $("simula").onclick = apriOrale;
  $("termina").onclick = () => api.orale_termina();
  $("indizio").onclick = () => { $("indizio").hidden = true; aspettaOrale(true); api.orale_indizio(); };
  $("nonso").onclick = async () => { if (!attesa) { attesa = true; dettoDaMe("Non lo so."); await api.orale_non_so(); } };
}
