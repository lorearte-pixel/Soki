// Lo spiego io: si sceglie un pezzo del corso, lo si spiega con parole proprie e si vede che cosa manca. Il confronto lo fa il modello in sottofondo.
"use strict";
let apriSpiego = null, chiudiSpiego = null, avanzaSpiego = null;
{
  const CLASSE = { "sbagliato": "sbagliato", "a metà": "meta", "non detto": "non", "detto": "detto" }, SEGNO = { "sbagliato": "✗", "a metà": "◐", "non detto": "○", "detto": "✓" };
  let aperta = false, giro = 0, elenco = null, p = null, scrivo = false, lavoro = null;  // p: il pezzo aperto; scrivo: si sta scrivendo la spiegazione, non leggendo com'è andata
  const bozze = {};  // le spiegazioni non ancora confrontate, per pezzo
  const dove = $("spiego"), avvisa = (t) => { $("stato").textContent = t; };
  const punti = () => { const n = nodo("div", "punti"); n.append(nodo("i"), nodo("i"), nodo("i")); return n; };
  const quanti = (esito) => p.esiti.filter((e) => e.esito === esito).length;
  const lavora = () => lavoro && !lavoro.errore && lavoro.pezzo === p.id;

  function pagine(slide) {
    const numeri = slide.map((s) => s[1]), a = Math.min(...numeri), b = Math.max(...numeri);
    return a === b ? `p. ${a}` : `p. ${a}-${b}`;
  }

  // I rimandi valgono per le slide di questo pezzo, non per la conversazione rimasta sotto.
  function testo(t, classe) {
    const n = nodo("div", classe), adesso = fonti;
    if (p.fonti) fonti = p.fonti;
    disegna(n, t, false);
    fonti = adesso;
    return n;
  }

  // --- scelta ---
  function scelta() {
    const pezzi = [nodo("h1", "", "Lo spiego io")];
    if (!elenco) return [...pezzi, nodo("p", "sotto", "Scegli prima la cartella dei corsi con “Cartella”.")];
    pezzi.push(nodo("p", "sotto", "Scegli un pezzo del corso e spiegalo con parole tue. Soki lo confronta con le slide e ti dice che cosa manca."));
    if (elenco.corsi.length > 1) {
      const c = nodo("div", "corsi");
      for (const nome of elenco.corsi) { const b = c.appendChild(bottone(nome === elenco.corso ? "scelto" : "", nome, () => elenca(nome))); b.setAttribute("aria-pressed", nome === elenco.corso); }
      pezzi.push(c);
    }
    if (!elenco.capitoli) {
      pezzi.push(nodo("p", "sotto", "I pezzi vengono dalla mappa del corso, che qui non c'è ancora."), bottone("via", "Vai alla mappa", () => { chiudiSpiego(); apriMappa(); }));
      return pezzi;
    }
    if (!elenco.capitoli.length) pezzi.push(nodo("p", "sotto", "Nella mappa di questo corso non ci sono slide da spiegare."));
    const qui = elenco.capitoli.flatMap((c) => c.pezzi).find((x) => x.id === elenco.qui);
    if (qui) {
      const b = bottone("adesso", "", () => apri(qui.id));
      b.append(nodo("small", "", `La slide che hai aperta parla di questo (${pagine(qui.slide)})`), nodo("b", "", qui.nome));
      pezzi.push(b);
    }
    for (const c of elenco.capitoli) {
      const d = nodo("details", "capitolo");
      d.name = "capitolo";
      d.open = c.pezzi.includes(qui);
      d.append(nodo("summary", "", c.nome));
      for (const x of c.pezzi) {
        const b = d.appendChild(bottone("pezzo", "", () => apri(x.id))), suo = lavoro?.pezzo === x.id && !lavoro.errore;
        b.append(nodo("span", "", x.nome), nodo("small", x.detti === null ? "" : "fatto", suo ? "confronto…" : x.detti === null ? pagine(x.slide) : `${x.detti} su ${x.tutti}`));
      }
      pezzi.push(d);
    }
    return pezzi;
  }

  // --- spiegazione ---
  function spiegazione() {
    const pezzi = [bottone("indietro", "Tutti i pezzi", () => elenca(p.corso)), nodo("h1", "", p.nome),
      nodo("p", "sotto", p.esiti ? "Correggi e aggiungi, poi riconfronta." : "Spiegalo come a un compagno che non c'era a lezione. Le slide restano nascoste: guardale solo se ti blocchi.")];
    if (lavoro?.errore && lavoro.pezzo === p.id) pezzi.push(nodo("div", "guaio", lavoro.errore));
    if (p.esiti && quanti("detto") < p.esiti.length) {
      const m = nodo("details", "memo");
      m.append(nodo("summary", "", "Che cosa mancava (prova prima a ricordarlo)"));
      p.esiti.forEach((e, i) => { if (e.esito !== "detto") m.append(testo(`${SEGNO[e.esito]} ${p.punti[i].testo}`)); });
      pezzi.push(m);
    }
    const t = nodo("textarea"), via = bottone("via", "Confronta con le slide", confronta), fila = nodo("div", "fila");
    t.id = "mia";
    t.maxLength = 8000;
    t.placeholder = "Scrivi qui, senza preoccuparti della forma. Puoi usare anche $formule$.";
    t.setAttribute("aria-label", "La tua spiegazione");
    t.value = bozze[p.id] ?? p.testo;
    t.oninput = () => { bozze[p.id] = t.value; via.disabled = !t.value.trim(); };
    via.disabled = !t.value.trim();
    t.onkeydown = (e) => { if (e.key === "Enter" && e.ctrlKey) confronta(); };
    const guarda = fila.appendChild(bottone("", "Guarda le slide", () => mostra(...p.slide[0], guarda)));
    if (p.esiti) fila.append(bottone("", "Rivedi com'è andata", () => { scrivo = false; scrivi(true); }));
    pezzi.push(t, fila, via);
    return pezzi;
  }

  async function confronta() {
    const t = $("mia").value.trim();
    if (!t) return;
    bozze[p.id] = t;
    dove.querySelector(".via").disabled = true;
    if (await api.spiego_confronta(p.corso, p.id, t)) return;
    avvisa("Sto già confrontando un'altra spiegazione: aspetta che finisca.");
    dove.querySelector(".via").disabled = false;
  }

  const attesa = () => [nodo("h1", "", p.nome), punti(), nodo("p", "passo", lavoro.testo),
    nodo("p", "sotto", `${p.punti.length ? "Ci vuole circa mezzo minuto." : "La prima volta su un pezzo ci vogliono uno o due minuti, poi circa mezzo."} Se chiudi, lo ritrovi qui.`), bottone("nuovo", "Ferma", () => api.spiego_annulla())];

  // --- com'è andata ---

  // Dove stanno, nella spiegazione, le parole che il modello ha copiato. Può averne unite due con "[...]".
  function trova(t, parole) {
    return parole.split(/\s*\[?(?:\.{3}|…)\]?\s*/).map((x) => x.trim().replace(/\$/g, "")).filter(Boolean)
      .map((x) => { const i = t.toLowerCase().indexOf(x.toLowerCase()); return i < 0 ? null : [i, i + x.length]; }).filter(Boolean);
  }

  function sottolineata() {
    const voci = [...p.esiti, ...p.altri.map((a) => ({ esito: "sbagliato", parole: a.parole }))], di = Array(p.testo.length).fill(-1), n = nodo("div", "detta");
    for (const quale of ["detto", "a metà", "sbagliato"]) voci.forEach((e, i) => { if (e.esito === quale) for (const [a, b] of trova(p.testo, e.parole)) di.fill(i, a, b); });
    for (let a = 0, b; a < di.length; a = b) {
      for (b = a; b < di.length && di[b] === di[a]; b++);
      const t = p.testo.slice(a, b), i = di[a];
      if (i < 0) { n.append(t); continue; }
      const m = n.appendChild(nodo("mark", CLASSE[voci[i].esito], t));
      m.title = "Vai al punto";
      m.onclick = () => vai(i);
    }
    return n;
  }

  function vai(i) {
    const n = dove.querySelector(`[data-punto="${i}"]`);
    if (!n) return;
    if (n.closest("details")) n.closest("details").open = true;
    dove.querySelectorAll(".acceso").forEach((x) => x.classList.remove("acceso"));
    n.classList.add("acceso");
    n.scrollIntoView({ block: "center", behavior: "smooth" });
    setTimeout(() => n.classList.remove("acceso"), 1800);
  }

  async function decidi(richiesta) {
    const d = await richiesta.catch(() => undefined);
    if (!d) { avvisa("Non riesco a salvare la tua scelta."); return; }
    if (aperta && p?.id === d.id) { p = d; scrivi(false, true); }
  }

  function scheda(e, i) {
    const n = nodo("div", "punto"), punto = p.punti[i], dice = punto ? testo(`${punto.testo} [${punto.pagina}]`) : testo(e.slide);
    n.dataset.punto = i;
    if (e.parole) n.appendChild(nodo("p", "hai", "Hai detto: ")).append(nodo("b", "", `“${e.parole}”`));
    if (e.esito === "a metà" && e.consiglio) {  // il consiglio basta; la frase intera delle slide si apre a richiesta
      const d = nodo("details", "dice");
      d.append(nodo("summary", "", "Il punto intero"), dice);
      n.append(testo(`${e.consiglio} [${punto.pagina}]`), d);
    } else {
      if (e.consiglio) n.append(testo(e.consiglio));
      const s = n.appendChild(nodo("div", "dice"));
      if (e.esito !== "non detto") s.append(nodo("small", "", "Nelle slide"));
      s.append(dice);
    }
    n.append(bottone("decido", e.esito === "sbagliato" ? "Era giusto" : "L'avevo detto", () => decidi(api.spiego_decide(p.corso, p.id, i, true))));
    return n;
  }

  function esito() {
    const detti = quanti("detto"), meta = quanti("a metà"), tutti = p.esiti.length, sbagliati = quanti("sbagliato") + p.altri.length, bene = detti === tutti && !p.altri.length;
    const pezzi = [bottone("indietro", "Tutti i pezzi", () => elenca(p.corso)),
      nodo("h1", "", bene ? "Hai detto tutto" : `${detti} ${detti === 1 ? "punto" : "punti"} su ${tutti}${meta ? `, ${meta} a metà` : ""}`), nodo("p", "sotto", `${p.nome}, ${pagine(p.slide)}`)];
    const barra = nodo("div", "barrapunti"), conta = nodo("div", "conta");
    barra.setAttribute("aria-hidden", "true");
    p.esiti.forEach((e, i) => { barra.appendChild(nodo("i", CLASSE[e.esito])).style.animationDelay = `${i * 60}ms`; });
    for (const [n, uno, piu, segno] of [[detti, "detto", "detti", "✓"], [meta, "a metà", "a metà", "◐"], [sbagliati, "sbagliato", "sbagliati", "✗"], [quanti("non detto"), "non detto", "non detti", "○"]])
      if (n) conta.append(nodo("span", "", `${segno} ${n} ${n === 1 ? uno : piu}`));
    pezzi.push(barra, conta, sottolineata());
    for (const [q, titolo] of [["sbagliato", "Da correggere"], ["a metà", "Da completare"], ["non detto", "Non ne hai parlato"]]) {
      const suoi = p.esiti.map((e, i) => e.esito === q ? scheda(e, i) : null).filter(Boolean);
      if (q === "sbagliato") p.altri.forEach((a, i) => suoi.push(scheda({ ...a, esito: "sbagliato" }, p.esiti.length + i)));
      if (suoi.length) pezzi.push(nodo("h2", CLASSE[q], titolo), ...suoi);
    }
    if (detti) {
      const d = nodo("details", "gia");
      d.append(nodo("summary", "", `✓ ${detti === 1 ? "Il punto che hai detto" : `I ${detti} punti che hai detto`}`));
      p.esiti.forEach((e, i) => {
        if (e.esito !== "detto") return;
        const r = d.appendChild(testo(`${p.punti[i].testo} [${p.punti[i].pagina}]`));
        r.dataset.punto = i;
        if (e.prima) r.append(bottone("tuo", "Deciso da te: annulla", () => decidi(api.spiego_decide(p.corso, p.id, i, false))));
      });
      d.open = p.esiti.some((e) => e.prima);
      pezzi.push(d);
    }
    if (bene) pezzi.push(bottone("via", "Scegli un altro pezzo", () => elenca(p.corso)));
    else {
      const fila = nodo("div", "fila centro");
      fila.append(bottone(p.ripasso ? "scelto" : "", p.ripasso ? "✓ Nel ripasso" : "Metti nel ripasso ciò che manca", () => decidi(api.spiego_ripassa(p.corso, p.id, !p.ripasso))));
      pezzi.push(bottone("via", "Completa la spiegazione", () => { scrivo = true; scrivi(true); }), fila);
    }
    pezzi.push(nodo("p", "sotto nota", "Il confronto lo fa il modello: può essere pignolo o sbagliare. Se non sei d'accordo, decidi tu."));
    return pezzi;
  }

  // --- finestra ---
  function scrivi(dallAlto, fermo) {
    const alto = dove.scrollTop;
    dove.classList.toggle("fermo", !!fermo);  // dopo una scelta dello studente le schede non rientrano da capo
    dove.replaceChildren(...(!p ? scelta() : lavora() ? attesa() : scrivo || !p.esiti ? spiegazione() : esito()));
    dove.scrollTop = dallAlto ? 0 : alto;
    if (dallAlto) $("mia")?.focus();
  }

  // Vale solo l'ultima richiesta: la prima volta si leggono i PDF e può volerci qualche secondo.
  async function chiedi(richiesta) {
    const questo = ++giro, d = await richiesta.catch(() => undefined);
    if (questo !== giro || !aperta) return undefined;
    if (d === undefined) avvisa("Non riesco a leggere i pezzi del corso. Chiudi e riprova.");
    else if (d) lavoro = d.lavoro;
    return d;
  }

  async function elenca(corso) {
    p = null;
    dove.replaceChildren(nodo("h1", "", "Lo spiego io"), punti());
    dove.scrollTop = 0;
    const d = await chiedi(api.spiego(corso));
    if (d === undefined) return;
    elenco = d;
    scrivi(true);
  }

  async function apri(id, corso = elenco.corso) {
    const d = await chiedi(api.spiego_apri(corso, id));
    if (d === null) { avvisa("La mappa è cambiata: scegli di nuovo il pezzo."); elenca(corso); }
    if (!d) return;
    p = d;
    scrivo = !!lavoro?.errore && lavoro.pezzo === id;
    scrivi(true);
  }

  avanzaSpiego = (d) => {
    const finito = d.pronta || d.annullata;
    lavoro = finito ? null : d;
    if (d.pronta) { delete bozze[d.pezzo]; if (!aperta) avvisa("Ho confrontato la tua spiegazione: la trovi nel menu ⋯, “Lo spiego io”."); }
    if (!aperta) return;
    if (p?.id !== d.pezzo) { if (!p && elenco) finito ? elenca(elenco.corso) : scrivi(); }
    else if (d.pronta) apri(p.id, p.corso);
    else if (d.annullata || d.errore) { scrivo = true; scrivi(true); }
    else scrivi();
  };

  apriSpiego = async () => {
    if (fase || aperta) return;
    aperta = true;
    document.body.classList.add("spiego");
    pronte(false);
    nascondiBarretta();
    avvisa("");
    elenco = null;
    await elenca(null);
    if (aperta && !p && lavoro && !lavoro.errore) apri(lavoro.pezzo, lavoro.corso);  // si torna dove si aspettava
  };
  chiudiSpiego = () => {
    aperta = false;
    p = null;
    document.body.classList.remove("spiego");
    dove.replaceChildren();
  };

  $("apri-spiego").onclick = apriSpiego;
  $("chiudi-spiego").onclick = chiudiSpiego;
  document.addEventListener("keydown", (e) => {
    if (!aperta || e.key !== "Escape" || document.querySelector("dialog[open], :popover-open")) return;
    if (p) elenca(p.corso); else chiudiSpiego();
  });
}
