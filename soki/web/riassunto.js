// Il riassunto di una lezione, breve o completo, con i rimandi alle slide. Lo scrive il modello in sottofondo; qui si sceglie e si legge.
"use strict";
let apriRiassunti = null, chiudiRiassunti = null, avanzaRiassunto = null;
{
  const SECONDI = 4;  // per slide, circa
  let aperta = false, giro = 0, elenco = null, r = null, scrivo = null, corto = true;  // r: il riassunto aperto; senza, si vede l'elenco
  const dove = $("riassunti"), avvisa = (t) => { $("stato").textContent = t; };
  const titoloDi = (nome) => nome.split("/").pop().replace(/\.pdf$/i, "");
  const slide = (n) => n === 1 ? "una slide" : `${n} slide`;
  const punti = () => { const n = nodo("div", "punti"); n.append(nodo("i"), nodo("i"), nodo("i")); return n; };

  // I rimandi valgono per questa lezione, non per la conversazione rimasta sotto.
  function testo(t) {
    const n = nodo("div", "risposta"), adesso = fonti;
    fonti = { documenti: [r.nome], sigle: r.sigle };
    disegna(n, t, false);
    fonti = adesso;
    return n;
  }

  function avanzamento() {
    const barra = nodo("div", "quanto creo");
    barra.append(nodo("i"));
    barra.firstChild.style.width = `${Math.round(100 * scrivo.fatto)}%`;
    return [nodo("p", "passo", scrivo.testo), barra, nodo("p", "sotto", "Puoi chiudere e usare Soki: le tue domande passano davanti."), bottone("nuovo", "Ferma", () => api.riassunto_annulla())];
  }

  function comincia(scritta, classe) {
    const altro = scrivo && !scrivo.errore, b = bottone(classe, scritta, async () => {
      b.disabled = true;
      if (await api.riassunto_scrivi(r.nome)) return;
      avvisa("Sto già scrivendo un altro riassunto: questo si può fare dopo.");
      b.disabled = false;
    });
    b.disabled = altro;
    return b;
  }

  function lezione() {
    const mio = scrivo?.lezione === r.nome, lavora = mio && !scrivo.errore, finito = !!r.breve;
    const pezzi = [bottone("indietro", "Tutte le lezioni", () => elenca(r.corso)), nodo("h1", "", titoloDi(r.nome))];
    if (mio && scrivo.errore) pezzi.push(nodo("div", "guaio", scrivo.errore));
    if (lavora) pezzi.push(...avanzamento());
    else if (scrivo && !scrivo.errore && !finito) pezzi.push(nodo("p", "sotto", `Sto scrivendo il riassunto di ${titoloDi(scrivo.lezione)}: questo si può fare dopo.`));
    if (!r.sezioni.length) {
      if (lavora) return pezzi;
      const minuti = Math.max(1, Math.round(r.slide * SECONDI / 60));
      pezzi.push(nodo("p", "sotto", `Soki può leggere ${slide(r.slide)} e scriverne il riassunto, breve e completo. Ci mette circa ${minuti === 1 ? "un minuto" : `${minuti} minuti`}, e il completo si può leggere man mano.`),
        comincia(mio ? "Riprova" : "Scrivi il riassunto", "via"));
      return pezzi;
    }
    if (!finito && !lavora) pezzi.push(nodo("p", "sotto", "È rimasto a metà."), comincia("Riprendi", "via"));
    if (r.cambiato && !lavora) pezzi.push(nodo("div", "guaio", "Il PDF è cambiato dopo questo riassunto: i numeri delle slide possono non tornare. Conviene rifarlo."));
    if (finito) {
      const scelta = nodo("div", "corsi");
      for (const [t, c] of [["Breve", true], ["Completo", false]]) {
        const b = scelta.appendChild(bottone(c === corto ? "scelto" : "", t, () => { corto = c; scrivi(); dove.scrollTop = 0; }));
        b.setAttribute("aria-pressed", c === corto);
      }
      pezzi.push(scelta);
    }
    if (finito && corto) pezzi.push(testo(r.breve));
    else for (const s of r.sezioni) { const n = nodo("section"); n.append(nodo("h2", "", s.nome), testo(s.testo)); pezzi.push(n); }
    if (finito) {
      const fine = nodo("div", "fine");
      fine.append(bottone("", "Apri nel browser", () => api.riassunto_browser(r.nome, corto)));
      if (!lavora) fine.append(comincia("Rifallo", ""));
      pezzi.push(nodo("p", "sotto", "Lo ha scritto il modello guardando le slide: può sbagliare o saltare qualcosa. Se un punto non ti torna, apri la slide."), fine);
    }
    return pezzi;
  }

  function lezioni() {
    const pezzi = [nodo("h1", "", "Riassunti")];
    if (!elenco) return [...pezzi, nodo("p", "sotto", "Scegli prima la cartella dei corsi con “Cartella”.")];
    if (elenco.corsi.length > 1) {
      const c = nodo("div", "corsi");
      for (const nome of elenco.corsi) { const b = c.appendChild(bottone(nome === elenco.corso ? "scelto" : "", nome, () => elenca(nome))); b.setAttribute("aria-pressed", nome === elenco.corso); }
      pezzi.push(c);
    }
    if (!elenco.lezioni.length) pezzi.push(nodo("p", "sotto", "In questo corso non ci sono slide."));
    for (const l of elenco.lezioni) {
      const suo = scrivo?.lezione === l.nome && !scrivo.errore, b = bottone("lezione", "", () => apri(l.nome));
      b.append(nodo("span", "", titoloDi(l.nome)), nodo("small", l.fatto ? "bene" : "", suo ? `lo scrivo: ${Math.round(100 * scrivo.fatto)}%` : l.fatto ? "✓ fatto" : l.iniziato ? "a metà" : slide(l.slide)));
      b.classList.toggle("qui", l.nome === elenco.qui);
      if (l.nome === elenco.qui) b.title = "È quella che stai guardando";
      pezzi.push(b);
    }
    return pezzi;
  }

  function scrivi() {
    const alto = dove.scrollTop;
    dove.replaceChildren(...(r ? lezione() : lezioni()));
    dove.scrollTop = alto;
  }

  // Vale solo l'ultima richiesta: la prima volta si leggono i PDF e può volerci qualche secondo.
  async function chiedi(richiesta) {
    const questo = ++giro, d = await richiesta.catch(() => undefined);
    if (questo !== giro || !aperta) return undefined;
    if (d === undefined) avvisa("Non riesco a leggere i riassunti. Chiudi e riprova.");
    else if (d) scrivo = d.scrivo;
    return d;
  }

  async function elenca(corso) {
    dove.replaceChildren(nodo("h1", "", "Riassunti"), punti());
    dove.scrollTop = 0;
    const d = await chiedi(api.riassunti(corso));
    if (d === undefined) return;
    elenco = d;
    r = null;
    scrivi();
  }

  async function apri(nome) {
    const d = await chiedi(api.riassunto(nome));
    if (d === null) avvisa(`Non trovo più ${titoloDi(nome)}.`);
    if (!d) return;
    if (r?.nome !== nome) dove.scrollTop = 0;
    r = d;
    scrivi();
  }

  avanzaRiassunto = (d) => {
    const finito = d.pronta || d.annullata;
    scrivo = finito ? null : d;
    if (d.pronta) avvisa(`Il riassunto di ${titoloDi(d.lezione)} è pronto${aperta ? "" : ": lo trovi nel menu ⋯"}.`);
    if (!aperta) return;
    if (r?.nome === d.lezione) apri(r.nome);  // può esserci una parte nuova da leggere
    else if (!r && finito) elenca(elenco?.corso);
    else if (r || elenco) scrivi();
  };

  apriRiassunti = async () => {
    if (fase || aperta) return;
    aperta = true;
    document.body.classList.add("riassunti");
    pronte(false);
    nascondiBarretta();
    avvisa("");
    r = elenco = null;
    await elenca(null);
    if (aperta && !r && elenco?.qui && elenco.lezioni.some((l) => l.nome === elenco.qui)) apri(elenco.qui);  // si parte da quella che si sta guardando
  };
  chiudiRiassunti = () => {
    aperta = false;
    document.body.classList.remove("riassunti");
    dove.replaceChildren();
  };

  $("apri-riassunti").onclick = apriRiassunti;
  $("chiudi-riassunti").onclick = chiudiRiassunti;
  document.addEventListener("keydown", (e) => {
    if (!aperta || e.key !== "Escape" || document.querySelector("dialog[open], :popover-open")) return;
    if (r) elenca(r.corso); else chiudiRiassunti();
  });
}
