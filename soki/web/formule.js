// Dal testo del modello a pezzi da mostrare. Nessun HTML: il testo del modello resta sempre testo.
"use strict";

// Divide una stringa in {tipo: "testo" | "formula" | "sospesa", valore, blocco}. "sospesa": formula ancora in arrivo.
function dividi(testo) {
  const pezzi = [];
  const aggiungi = (tipo, valore, blocco) => { if (valore) pezzi.push({ tipo, valore, blocco: !!blocco }); };
  const aperture = [["$$", "$$", true], ["\\[", "\\]", true], ["\\(", "\\)", false], ["$", "$", false]];
  let inizio = 0, i = 0;
  while (i < testo.length) {
    if (testo[i] === "\\" && testo[i + 1] === "$") { i += 2; continue; }
    const a = aperture.find(([apre]) => testo.startsWith(apre, i));
    // Un dollaro seguito da uno spazio è un prezzo o un prompt, non una formula.
    if (!a || (a[0] === "$" && /\s/.test(testo[i + 1] || ""))) { i++; continue; }
    const [apre, chiude, blocco] = a;
    let fine = i + apre.length;
    for (; ; fine++) {
      fine = testo.indexOf(chiude, fine);
      if (fine < 0) break;
      if (testo[fine - 1] === "\\" && chiude[0] === "$") continue;
      if (chiude === "$" && (/\s/.test(testo[fine - 1]) || /\d/.test(testo[fine + 1] || ""))) continue;
      break;
    }
    // Una formula in riga sta su una riga sola: altrimenti il dollaro era un dollaro.
    const contenuto = testo.slice(i + apre.length, fine < 0 ? undefined : fine);
    if (!blocco && contenuto.includes("\n")) { i++; continue; }
    aggiungi("testo", testo.slice(inizio, i));
    if (fine < 0) { aggiungi("sospesa", testo.slice(i)); return pezzi; }
    aggiungi("formula", contenuto.trim(), blocco);
    i = inizio = fine + chiude.length;
  }
  aggiungi("testo", testo.slice(inizio));
  return pezzi;
}

// Le pagine citate in "[p. 12]", "[B p. 3, 4]", "[p. 7; C p. 2]": [{sigla, documento, numero}], o null se non è un rimando.
const RIMANDO = /\[(?:[A-Z] )?pp?\. ?\d[^\[\]\n]{0,60}\]/;
function rimandi(t) {
  if (!/^\[(?:(?:[A-Z] )?(?:pp?\. ?)?\d+(?:\s*(?:,|;|e)\s*|(?=\])))+\]$/.test(t)) return null;
  let lettera = "";
  return [...t.matchAll(/([A-Z] )?(pp?\. ?)?(\d+)/g)].map((m) => {
    if (m[1]) lettera = m[1]; else if (m[2]) lettera = "";
    return { sigla: `${lettera}p. ${m[3]}`, documento: lettera ? lettera.charCodeAt(0) - 65 : 0, numero: Number(m[3]) };
  });
}

// "**Il guadagno $K$ statico**" diventa "**Il guadagno** $K$ **statico**": le formule si disegnano a parte e spezzerebbero il grassetto.
function grassetti(t) {
  return t.replace(/\*\*([^*\n]+)\*\*/g, (tutto, dentro) => !/\$[^$]+\$/.test(dentro) ? tutto
    : dentro.split(/(\$\$?[^$]+\$\$?)/).map((p, i) => i % 2 ? p : p.replace(/^(\s*)(.*\S)(\s*)$/, "$1**$2**$3")).join(""));
}

if (typeof module !== "undefined") module.exports = { dividi, rimandi, grassetti };
