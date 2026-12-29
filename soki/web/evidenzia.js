// Evidenziare un pezzo di una risposta: "Rispiega" lo fa rispiegare subito, "Rispondi" lo cita nella prossima domanda.
"use strict";
let scelta = null, cita = null, rispiega = "";  // il pezzo evidenziato e quello citato: {testo, zona, voce}

// Il testo di una risposta come lo legge il modello, con il LaTeX delle formule, e il posto nella pagina di ogni pezzo.
function mappa(dove) {
  const parti = [];
  let t = "", blocco = null;
  const giro = document.createTreeWalker(dove, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT, (n) => n.nodeType === 3 || n.dataset.testo ? NodeFilter.FILTER_ACCEPT
    : n.matches(".segno, .punti") ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_SKIP);
  while (giro.nextNode()) {
    const n = giro.currentNode, intero = n.nodeType !== 3;  // formule e rimandi si prendono per intero
    if (!intero && n.parentElement.closest("[data-testo]")) continue;
    const suo = n.parentElement.closest("p, h2, h3, pre, .risposta"), v = intero ? n.dataset.testo : n.data;
    if (t && (suo !== blocco || v.startsWith("$$"))) t += "\n";
    blocco = suo;
    parti.push({ n, intero, inizio: t.length, fine: t.length + v.length });
    t += v;
  }
  return { t, parti };
}

function zona(parti, da, a) {
  const r = document.createRange(), p = parti.find((x) => x.fine > da), u = parti.findLast((x) => x.inizio < a);
  if (p.intero) r.setStartBefore(p.n); else r.setStart(p.n, Math.max(0, da - p.inizio));
  if (u.intero) r.setEndAfter(u.n); else r.setEnd(u.n, Math.min(a, u.fine) - u.inizio);
  return r;
}

// La selezione allargata a parole e formule intere. null se non c'è niente da citare.
function pezzoScelto(dove, r) {
  const { t, parti } = mappa(dove), lettera = /[\p{L}\p{N}]/u;
  let da = Infinity, a = 0;
  for (const p of parti) {
    if (!r.intersectsNode(p.n)) continue;
    const i = p.intero || p.n !== r.startContainer ? p.inizio : p.inizio + r.startOffset;
    const f = p.intero || p.n !== r.endContainer ? p.fine : p.inizio + r.endOffset;
    if (i < f) { da = Math.min(da, i); a = Math.max(a, f); }
  }
  while (da < a && /\s/.test(t[da])) da++;
  while (a > da && /[\s;:,]/.test(t[a - 1])) a--;
  if (da >= a) return null;
  while (da > 0 && lettera.test(t[da]) && lettera.test(t[da - 1])) da--;
  while (a < t.length && lettera.test(t[a - 1]) && lettera.test(t[a])) a++;
  return { testo: t.slice(da, a), zona: zona(parti, da, a) };
}

function illumina(nome, r) { if (r) CSS.highlights.set(nome, new Highlight(r)); else CSS.highlights.delete(nome); }

function nascondiBarretta() { $("barretta").classList.remove("su"); $("barretta").inert = true; }

function guardaSelezione() {
  const s = getSelection();
  if (occupata || !s.rangeCount || s.isCollapsed) { nascondiBarretta(); return; }
  const r = s.getRangeAt(0), c = r.commonAncestorContainer, dove = (c.nodeType === 3 ? c.parentElement : c).closest("#testo .risposta");
  scelta = dove && pezzoScelto(dove, r);
  if (!scelta) { nascondiBarretta(); return; }
  scelta.voce = dove.nextElementSibling?.querySelector("[data-voce]")?.dataset.voce || "";
  s.removeAllRanges();
  s.addRange(scelta.zona.cloneRange());
  const b = $("barretta"), q = scelta.zona.getBoundingClientRect(), t = $("testo").getBoundingClientRect(), sopra = q.top - b.offsetHeight - 8;
  b.style.left = `${Math.max(10, Math.min(innerWidth - b.offsetWidth - 10, q.left + (q.width - b.offsetWidth) / 2))}px`;
  b.style.top = `${sopra > t.top ? sopra : Math.max(t.top + 8, Math.min(q.bottom + 8, t.bottom - b.offsetHeight - 8))}px`;
  b.classList.add("su");
  b.inert = false;
}

// Il pezzo citato in piccolo, su una riga sola, con le formule disegnate.
function scriviCitazione(dove, t) {
  dove.replaceChildren(...dividi(t.replace(/\s+/g, " ")).map((p) => p.tipo === "formula" ? formula(p.valore, false) : p.valore));
}

function citaPezzo(c) {
  cita = c;
  $("cita").hidden = !c;
  illumina("cita", c && c.zona);
  if (c) scriviCitazione($("cita").firstChild, c.testo);
  segnaposto();
  pronte(false);
}

// Nella domanda il pezzo citato è un pulsante che riporta al punto. Si ritrova dal testo: così vale anche riaprendo la conversazione.
function citato(d, t) {
  const b = nodo("button", "citato");
  scriviCitazione(b, t);
  b.title = "Torna al punto";
  b.onclick = () => {
    for (let r = d.previousElementSibling; r; r = r.previousElementSibling) {
      if (!r.matches(".risposta")) continue;
      const m = mappa(r), da = m.t.indexOf(t);
      if (da < 0) continue;
      const z = zona(m.parti, da, da + t.length), q = z.getBoundingClientRect(), dove = $("testo"), s = dove.getBoundingClientRect();
      dove.scrollBy({ top: q.top - s.top - Math.max(20, (s.height - q.height) / 2), behavior: "smooth" });
      illumina("lampo", z);
      setTimeout(illumina, 1600, "lampo");
      return;
    }
  };
  d.prepend(b);
}

function preparaEvidenzia() {
  const b = $("barretta");
  document.addEventListener("pointerup", (e) => { if (!b.contains(e.target)) setTimeout(guardaSelezione); });
  document.addEventListener("keyup", (e) => { if (e.key === "Shift") guardaSelezione(); });
  document.addEventListener("selectionchange", () => { if (getSelection().isCollapsed) nascondiBarretta(); });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") nascondiBarretta(); });
  $("testo").addEventListener("scroll", nascondiBarretta);
  window.addEventListener("resize", nascondiBarretta);
  b.onpointerdown = b.onmousedown = (e) => e.preventDefault();  // premendola la selezione resta
  $("rispondi").onclick = () => { citaPezzo(scelta); getSelection().removeAllRanges(); $("campo").focus(); };
  $("rispiega").onclick = () => { getSelection().removeAllRanges(); api.chiedi(rispiega, false, $("meglio").checked, false, scelta.testo, scelta.voce); };
  $("lascia").onclick = () => { citaPezzo(null); $("campo").focus(); };
}
