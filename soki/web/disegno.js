// Mostra il testo del modello: titoli, elenchi, formule. Usato dal pannello e dalla pagina degli appunti.
"use strict";
const TITOLI = { "DALLA SLIDE": "slide", "DAL CORSO": "corso", "IN PIÙ": "piu",
  "FROM THE SLIDE": "slide", "FROM THE COURSE": "corso", "EXTRA": "piu" };
// Ciò che cambia tra le due pagine. I collegamenti sono attivi solo negli appunti, dove li scrive il programma.
const ganci = { copia: () => {}, rimando: null, collegamenti: false };
const PEZZI = /(!?\[[^\]\n]*\]\([^)\s]+\)|\*\*[^*\n]+\*\*|(?<![\w*])\*[^*\s](?:[^*\n]*[^*\s])?\*(?![\w*])|`[^`\n]+`|\[(?:[A-Z] )?pp?\. ?\d[^\[\]\n]{0,60}\])/;

function nodo(nome, classe, contenuto) {
  const n = document.createElement(nome);
  if (classe) n.className = classe;
  if (contenuto !== undefined) n.textContent = contenuto;
  return n;
}

function formula(valore, blocco) {
  const n = nodo(blocco ? "div" : "span", blocco ? "formula blocco" : "formula");
  katex.render(valore, n, { displayMode: blocco, throwOnError: false, strict: "ignore", trust: false, errorColor: "#ee917e" });
  n.dataset.testo = blocco ? `$$${valore}$$` : `$${valore}$`;
  n.title = "Clic per copiare il LaTeX";
  n.onclick = () => { if (getSelection().isCollapsed) ganci.copia(valore); };  // non mentre si seleziona
  return n;
}

// Grassetto e codice dentro una riga. I pezzi vengono creati come testo, mai come HTML.
function parole(dove, t) {
  for (const p of t.replaceAll("\\$", "$").split(PEZZI)) {
    const legame = ganci.collegamenti && p.match(/^(!?)\[([^\]\n]*)\]\(((?:file:\/\/\/|immagini\/)[^)\s]+)\)$/);
    if (legame) {
      const n = nodo(legame[1] ? "img" : "a", "", legame[1] ? undefined : legame[2]);
      if (legame[1]) { n.src = legame[3]; n.alt = legame[2]; } else { n.href = legame[3]; n.target = "_blank"; }
      dove.append(n);
      continue;
    }
    const pagine = ganci.rimando && RIMANDO.test(p) && !/^[*`!]/.test(p) ? rimandi(p) : null;
    if (pagine) dove.append(...pagine.map(ganci.rimando));
    else if (/^\*\*.+\*\*$/s.test(p)) dove.append(nodo("strong", "", p.slice(2, -2)));
    else if (/^\*[^*]+\*$/s.test(p)) dove.append(nodo("em", "", p.slice(1, -1)));
    else if (/^`.+`$/s.test(p)) dove.append(nodo("code", "", p.slice(1, -1)));
    else if (p) dove.append(p);
  }
}

function disegna(dove, t, inArrivo) {
  dove.replaceChildren();
  grassetti(t).split(/^```.*$/m).forEach((parte, n) => {
    if (n % 2) { dove.append(nodo("pre", "", parte.replace(/^\n|\n$/g, ""))); return; }
    let riga = null;
    const chiudi = () => { riga = null; };
    const apri = () => riga || (riga = dove.appendChild(nodo("p")));
    for (const p of dividi(parte)) {
      if (p.tipo === "formula") {
        if (p.blocco) { dove.append(formula(p.valore, true)); chiudi(); } else apri().append(formula(p.valore, false));
      } else if (p.tipo === "sospesa") {
        apri().append(inArrivo ? nodo("span", "attesa", "…") : p.valore);
      } else {
        p.valore.split("\n").forEach((r, k) => {
          if (k) chiudi();
          if (!r.trim() && !riga) return;
          if (!riga && /^-{3,}\s*$/.test(r)) { dove.append(nodo("hr")); return; }
          const titolo = TITOLI[r.replace(/[*#:]/g, "").trim().toUpperCase()];
          const elenco = !riga && r.match(/^\s*(?:[-*•]|(\d+)[.)])\s+(.*)$/s);
          if (titolo && !riga) { const t = r.replace(/[*#:]/g, "").trim(); dove.appendChild(nodo("h2", titolo)).append(nodo("span", "", t[0].toUpperCase() + t.slice(1).toLowerCase())); return; }
          if (!riga && /^#{1,6}\s/.test(r)) { riga = dove.appendChild(nodo("h3", "liv" + r.match(/^#+/)[0].length)); parole(riga, r.replace(/^#+\s*/, "")); return; }
          if (elenco) {
            riga = dove.appendChild(nodo("p", "voce"));
            riga.append(nodo("span", "segno", elenco[1] ? elenco[1] + "." : "•"));
            riga = riga.appendChild(nodo("span"));
            parole(riga, elenco[2]);
          } else parole(apri(), r);
        });
      }
    }
  });
}
