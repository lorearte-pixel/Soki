// La mappa del corso: argomenti, parti e slide, che si possono correggere. Ogni slide sta in una parte sola.
"use strict";
let mappaAperta = false, apriMappa = null, chiudiMappa = null, avanzaMappa = null;
{
  const FUORI = "fuori", LIBERE = "libere", aperti = new Set();
  const MATITA = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 20l1-5L16 4l4 4L9 19zM13.5 6.5l4 4"/></svg>';
  let conta = 0, corsi = [], corso = null, m = null, qui = null, mod = null, creo = null, pagine = 0, mute = 0, passi = [], coda = Promise.resolve(), giro = 0;
  const avvisa = (t) => { $("stato").textContent = t; };
  const parte = (id) => m.parti.find((p) => p.id === id);
  const argomentoDi = (id) => m.arg.find((a) => a.id === id);
  const file = (nome) => m.file.find((f) => f.nome === nome);
  const titoloDi = (nome) => nome.split("/").pop().replace(/\.pdf$/i, "");
  const slide = (n) => `${n} slide`;

  // `di` dice di quale parte è ogni slide; gli intervalli si ricavano da lì, così una slide non può stare in due posti.
  function leggi(d) {
    m = { arg: [], parti: [], di: {}, file: [...d.file].sort((a, b) => inOrdine(a.nome, b.nome)), esclusi: d.esclusi };
    for (const f of m.file) m.di[f.nome] = Array(f.quante + 1).fill(null);
    const metti = (arg, parti) => parti.forEach((p) => {
      const id = `p${++conta}`;
      m.parti.push({ id, nome: p.nome, mio: p.mio, arg });
      for (const [n, a, b] of p.slide) m.di[n].fill(id, a, b + 1);
    });
    for (const a of d.argomenti) { const id = `a${++conta}`; m.arg.push({ id, nome: a.nome, mio: a.mio }); metti(id, a.parti); }
    metti(FUORI, d.fuori);
    for (const f of m.file) for (let p = 1; p <= f.quante; p++) if (!m.di[f.nome][p]) m.di[f.nome][p] = libera(f.nome);
  }

  // Le slide senza argomento, una parte per ogni PDF.
  function libera(nome) {
    let p = m.parti.find((x) => x.arg === LIBERE && x.file === nome);
    if (!p) { p = { id: `p${++conta}`, nome: titoloDi(nome), arg: LIBERE, file: nome }; m.parti.push(p); aperti.add(LIBERE); }
    return p.id;
  }

  function tratti(id) {
    const r = [];
    for (const f of m.file) for (let p = 1, a = 0; p <= f.quante + 1; p++) {
      const suo = p <= f.quante && m.di[f.nome][p] === id;
      if (suo && !a) a = p;
      if (!suo && a) { r.push([f.nome, a, p - 1]); a = 0; }
    }
    return r;
  }
  const quante = (id) => tratti(id).reduce((n, [, a, b]) => n + b - a + 1, 0);
  const dove = ([nome, a, b]) => `${file(nome).sigla} p. ${a}${b > a ? `-${b}` : ""}`;

  // Si salva dopo ogni correzione, una alla volta e in ordine.
  function salva() {
    const parti = (id) => m.parti.filter((p) => p.arg === id).map((p) => ({ nome: p.nome, mio: !!p.mio, slide: tratti(p.id) }));
    const questo = corso, argomenti = m.arg.map((a) => ({ nome: a.nome, mio: !!a.mio, parti: parti(a.id) })), fuori = parti(FUORI);
    coda = coda.then(() => api.mappa_salva(questo, argomenti, fuori)).catch(() => false).then((fatto) => { if (!fatto) avvisa("Non riesco a salvare la correzione."); });
  }

  // `fai` restituisce un avviso, o false se non c'è niente da cambiare.
  function cambia(fai, fuoco) {
    const prima = JSON.stringify([m, mod]), detto = fai();
    if (detto === false) { scrivi(fuoco); return; }
    passi.push(prima);
    m.parti = m.parti.filter((p) => quante(p.id));
    if (mod?.startsWith("p") && !parte(mod)) mod = null;
    avvisa(detto || "");
    salva();
    scrivi(fuoco);
  }

  function annulla() {
    if (!passi.length) return;
    [m, mod] = JSON.parse(passi.pop());
    avvisa("Annullato.");
    salva();
    scrivi();
  }

  // --- correzioni ---

  function campo(nome, controllo, chiave) { const l = nodo("label", "", nome); controllo.dataset.k = chiave; l.append(controllo); return l; }

  function scelta(voci, valore, primo) {
    const s = nodo("select");
    for (const [v, t] of primo ? [["", primo], ...voci] : voci) { const o = nodo("option", "", t); o.value = v; s.append(o); }
    s.value = valore;
    return s;
  }

  function campoNome(x) {
    const i = nodo("input");
    i.value = x.nome;
    i.maxLength = 80;
    i.onchange = () => {
      const v = i.value.trim();
      if (v && v !== x.nome) cambia(() => { Object.assign(parte(x.id) || argomentoDi(x.id), { nome: v, mio: true }); }); else i.value = x.nome;
    };
    i.onkeydown = (e) => { if (e.key === "Enter") chiudiCorrezione(); };
    return campo("Nome", i, `n${x.id}`);
  }

  function chiudiCorrezione() {
    const id = mod;
    document.activeElement?.blur();  // un nome appena scritto si salva
    mod = null;
    scrivi(`m${id}`);
  }

  function ritaglia(id, [nome, a, b], prima, ultima, chiave) {
    cambia(() => {
      const f = file(nome), di = m.di[nome], prese = new Set();
      if (!(prima >= 1 && ultima <= f.quante && prima <= ultima)) { avvisa(`Scegli slide tra 1 e ${f.quante}, dalla prima all'ultima.`); return false; }
      let lasciate = 0;
      for (let p = a; p <= b; p++) if (p < prima || p > ultima) { di[p] = libera(nome); lasciate++; }
      for (let p = prima; p <= ultima; p++) if (di[p] !== id) { if (parte(di[p]).arg !== LIBERE) prese.add(parte(di[p]).nome); di[p] = id; }
      parte(id).mio = true;
      return [prese.size && `Slide prese da: ${[...prese].join(", ")}.`, lasciate && `${lasciate === 1 ? "Una slide è" : `${lasciate} slide sono`} in “Da assegnare”.`].filter(Boolean).join(" ");
    }, chiave);
  }

  function correggiParte(p) {
    const d = nodo("div", "correggi"), suoi = tratti(p.id);
    d.append(campoNome(p));
    const s = scelta([...m.arg.map((a) => [a.id, a.nome]), [FUORI, "Non è da studiare"]], p.arg === LIBERE ? "" : p.arg, p.arg === LIBERE ? "Scegli…" : "");
    s.onchange = () => cambia(() => {
      const x = parte(p.id);
      Object.assign(x, { arg: s.value, mio: true });
      m.parti = [...m.parti.filter((y) => y !== x), x];
      aperti.add(s.value);
      return `Spostata in “${s.selectedOptions[0].textContent}”.`;
    }, `s${p.id}`);
    d.append(campo("Argomento", s, `s${p.id}`));
    suoi.forEach((t, i) => {
      const [nome, a, b] = t, r = d.appendChild(nodo("div", "tratto"));
      const numero = (v, quale, fai) => {
        const n = nodo("input");
        Object.assign(n, { type: "number", min: 1, max: file(nome).quante, value: v });
        n.setAttribute("aria-label", `${quale} slide in ${titoloDi(nome)}`);
        n.dataset.k = `${quale}${i}${p.id}`;
        n.onchange = () => fai(Math.trunc(Number(n.value)), n.dataset.k);
        return n;
      };
      r.append(nodo("span", "", i ? "" : "Slide"), "da", numero(a, "Prima", (v, k) => ritaglia(p.id, t, v, b, k)),
        "a", numero(b, "Ultima", (v, k) => ritaglia(p.id, t, a, v, k)), nodo("small", "", titoloDi(nome)));
      r.lastChild.title = nome;
    });
    const slideSue = suoi.flatMap(([nome, a, b]) => Array.from({ length: b - a + 1 }, (_, i) => [nome, a + i]));
    if (slideSue.length > 1) {
      const x = scelta(slideSue.slice(1).map(([nome, n], i) => [i + 1, `${file(nome).sigla} p. ${n}`]), "", "Scegli da quale slide comincia la seconda…");
      x.onchange = () => {
        const id = `p${++conta}`;
        cambia(() => {
          const prima = parte(p.id);
          for (const [nome, n] of slideSue.slice(Number(x.value))) m.di[nome][n] = id;
          prima.mio = true;
          m.parti.splice(m.parti.indexOf(prima) + 1, 0, { ...prima, id, nome: `${prima.nome.slice(0, 75)} (2)` });
          mod = id;
          return "Divisa: dai un nome alla seconda parte.";
        }, `n${id}`);
      };
      d.append(campo("Dividi", x, `d${p.id}`));
    }
    const sorelle = m.parti.filter((y) => y.arg === p.arg && y !== p);
    if (sorelle.length && p.arg !== LIBERE) {
      const u = scelta(sorelle.map((y) => [y.id, y.nome]), "", "Scegli con quale parte…");
      u.onchange = () => cambia(() => {
        for (const [nome, n] of slideSue) m.di[nome][n] = u.value;
        parte(u.value).mio = true;
        mod = null;
        return `Unita a “${parte(u.value).nome}”.`;
      }, `m${u.value}`);
      d.append(campo("Unisci", u, `u${p.id}`));
    }
    d.appendChild(nodo("div", "fine")).append(bottone("fatto", "Fatto", chiudiCorrezione));
    return d;
  }

  function correggiArgomento(a) {
    const d = nodo("div", "correggi"), i = m.arg.indexOf(a);
    const muovi = (di, chiave) => cambia(() => {
      const x = m.arg.findIndex((y) => y.id === a.id), [y] = m.arg.splice(x, 1);
      y.mio = true;
      m.arg.splice(x + di, 0, y);
    }, chiave);
    d.append(campoNome(a));
    const fine = d.appendChild(nodo("div", "fine")), su = bottone("", "Più su", () => muovi(-1, `su${a.id}`)), giu = bottone("", "Più giù", () => muovi(1, `giu${a.id}`));
    su.dataset.k = `su${a.id}`;
    giu.dataset.k = `giu${a.id}`;
    su.disabled = !i;
    giu.disabled = i === m.arg.length - 1;
    fine.append(su, giu);
    if (!m.parti.some((p) => p.arg === a.id)) fine.append(bottone("", "Togli", () => cambia(() => { m.arg = m.arg.filter((y) => y.id !== a.id); mod = null; return "Argomento tolto."; })));
    fine.append(bottone("fatto", "Fatto", chiudiCorrezione));
    return d;
  }

  // --- elenco ---

  function matita(id, nome) {
    const b = bottone("matita", "", () => { mod = mod === id ? null : id; scrivi(mod ? `n${id}` : `m${id}`); });
    b.innerHTML = MATITA;
    b.dataset.k = `m${id}`;
    b.title = "Correggi";
    b.setAttribute("aria-label", `Correggi ${nome}`);
    b.setAttribute("aria-expanded", mod === id);
    return b;
  }

  const davanti = () => qui && m.di[qui[0]]?.[qui[1]];

  function gruppo(id, nome, numero, classe) {
    const parti = m.parti.filter((p) => p.arg === id), a = argomentoDi(id), g = nodo("section", classe), testa = g.appendChild(nodo("div", "testa"));
    const scorre = nodo("div", "dentro"), lista = scorre.appendChild(nodo("div")).appendChild(nodo("div", "parti"));
    const mostraAperto = () => { g.classList.toggle("aperto", aperti.has(id)); apre.setAttribute("aria-expanded", aperti.has(id)); scorre.inert = !aperti.has(id); };
    const apre = bottone("apre", "", () => { if (!aperti.delete(id)) aperti.add(id); if (g.isConnected) mostraAperto(); else scrivi(); });
    apre.append(nodo("i", "", numero), nodo("span", a?.mio ? "mio" : "", nome), nodo("small", "", slide(parti.reduce((n, p) => n + quante(p.id), 0))));
    apre.dataset.k = `t${id}`;
    testa.classList.toggle("qui", parti.some((p) => p.id === davanti()));
    testa.append(apre);
    if (a) testa.append(matita(id, nome));
    if (a && mod === id) g.append(correggiArgomento(a));
    for (const p of parti) {
      const r = lista.appendChild(nodo("div", "parte")), suoi = tratti(p.id), dove_ = nodo("div", "dove");
      r.classList.toggle("qui", p.id === davanti());
      const n = bottone(p.mio ? "nomina mio" : "nomina", p.nome, () => mostra(suoi[0][0], suoi[0][1], n));
      n.title = "Vedi la prima slide";
      for (const t of suoi) {
        const b = dove_.appendChild(bottone("", dove(t), () => mostra(t[0], t[1], b)));
        b.title = file(t[0]).manca ? `Non trovo più ${t[0]}` : t[0];
        b.disabled = file(t[0]).manca;
      }
      n.disabled = file(suoi[0][0]).manca;
      r.append(n, dove_, matita(p.id, p.nome));
      if (mod === p.id) lista.append(correggiParte(p));
    }
    if (!parti.length) lista.append(nodo("p", "sotto", "Ancora vuoto: sposta qui una parte con la matita."));
    mostraAperto();
    g.append(scorre);
    return g;
  }

  function intestazione() {
    const pezzi = [nodo("h1", "", "Mappa del corso")];
    if (corsi.length > 1) {
      const c = nodo("div", "corsi");
      for (const nome of corsi) { const b = c.appendChild(bottone(nome === corso ? "scelto" : "", nome, () => carica(nome))); b.setAttribute("aria-pressed", nome === corso); }
      pezzi.push(c);
    }
    return pezzi;
  }

  // Un corso senza mappa: la crea Soki, in pochi minuti e senza fermare il resto.
  function daCreare() {
    if (creo && !creo.errore && creo.corso !== corso) return [nodo("p", "sotto", `Sto creando la mappa di ${creo.corso}: questa si può creare dopo.`)];
    if (creo && !creo.errore) {
      const barra = nodo("div", "quanto creo");
      barra.append(nodo("i"));
      barra.firstChild.style.width = `${Math.round(100 * creo.fatto)}%`;
      return [nodo("p", "passo", creo.testo), barra, nodo("p", "sotto", "Puoi chiudere la mappa e usare Soki: le tue domande passano davanti."), bottone("nuovo", "Annulla", () => api.mappa_annulla())];
    }
    if (!pagine) return [nodo("p", "sotto", "In questo corso non ci sono slide.")];
    const minuti = Math.max(1, Math.round(pagine / 85 + mute / 9)), pezzi = [];
    if (creo && creo.corso === corso) pezzi.push(nodo("div", "guaio", creo.errore));
    pezzi.push(nodo("p", "sotto", `Questo corso non ha ancora una mappa. Soki può leggere le ${pagine} slide e dividerle in argomenti: ci mette circa ${minuti === 1 ? "un minuto" : `${minuti} minuti`}. Poi la correggi tu.`),
      bottone("via", creo && creo.corso === corso ? "Riprova" : "Crea la mappa", async (e) => { e.target.disabled = true; if (!await api.mappa_crea(corso)) carica(corso); }));
    return pezzi;
  }

  avanzaMappa = (d) => {
    creo = d.pronta || d.annullata ? null : d;
    if (d.pronta) avvisa(`La mappa di ${d.corso} è pronta${mappaAperta ? "" : ": la trovi nel menu ⋯"}.`);
    if (!mappaAperta || m || !corso) return;
    if (d.pronta && d.corso === corso) carica(corso);
    else scrivi();
  };

  function scrivi(fuoco) {
    const dove = $("mappa"), alto = dove.scrollTop, pezzi = intestazione();
    $("annulla").disabled = !passi.length;
    if (!m) {
      pezzi.push(...(corso ? daCreare() : [nodo("p", "sotto", "Nella cartella non ci sono ancora PDF.")]));
      dove.replaceChildren(...pezzi);
      return;
    }
    const riga = nodo("div", "sotto riassunto"), studiate = m.parti.filter((p) => argomentoDi(p.arg)).reduce((n, p) => n + quante(p.id), 0);
    riga.append(nodo("span", "", `${m.arg.length} argomenti · ${slide(studiate)}`));
    if (davanti()) riga.append(bottone("", `Sei a ${file(qui[0]).sigla} p. ${qui[1]}`, () => {
      aperti.add(parte(davanti()).arg);
      scrivi();
      dove.querySelector(".parte.qui").scrollIntoView({ block: "center", behavior: "smooth" });
    }));
    pezzi.push(riga);
    for (const f of m.file.filter((f) => f.manca)) {
      const n = nodo("div", "guaio");
      n.append(nodo("p", "", `Non trovo più ${f.nome}. Se lo rimetti nella cartella, le sue parti restano com'erano.`), bottone("", "Toglilo dalla mappa", () => rifa(api.mappa_dimentica, f.nome)));
      pezzi.push(n);
    }
    if (m.parti.some((p) => p.arg === LIBERE)) pezzi.push(gruppo(LIBERE, "Da assegnare", "", "libere"));
    m.arg.forEach((a, i) => pezzi.push(gruppo(a.id, a.nome, i + 1, "")));
    const id = `a${conta + 1}`;
    pezzi.push(bottone("nuovo", "Nuovo argomento", () => cambia(() => { conta++; m.arg.push({ id, nome: "Nuovo argomento", mio: true }); aperti.add(id); mod = id; }, `n${id}`)));
    const fuori = gruppo(FUORI, "Non è da studiare", "", "fuori");
    if (m.esclusi.length) {
      const e = nodo("div", "esclusi", "PDF lasciati fuori dalla mappa. Premine uno per aggiungerlo: ");
      for (const nome of m.esclusi) { const b = e.appendChild(bottone("", titoloDi(nome), () => rifa(api.mappa_includi, nome))); b.title = nome; }
      fuori.querySelector(".parti").append(e);
    }
    pezzi.push(fuori);
    dove.replaceChildren(...pezzi);
    dove.scrollTop = alto;
    const f = fuoco && dove.querySelector(`[data-k="${fuoco}"]`);
    if (!f) return;
    f.focus({ preventScroll: true });
    f.scrollIntoView({ block: "nearest" });
    if (fuoco[0] === "n") f.select();
  }

  function ricevuta(d) {
    corsi = d ? d.corsi : [];
    corso = d && d.corso;
    qui = d && d.qui;
    creo = d && d.creo;
    pagine = d ? d.pagine : 0;
    mute = d ? d.mute : 0;
    m = null;
    mod = null;
    passi = [];
    aperti.clear();
    if (d && d.mappa) leggi(d.mappa);
    if (m && davanti()) aperti.add(parte(davanti()).arg);
    scrivi();
  }

  // La prima volta si leggono i PDF: può volerci qualche secondo. Vale solo l'ultima richiesta.
  async function chiedi(richiesta) {
    const questo = ++giro;
    await coda;
    const d = await richiesta().catch(() => undefined);
    if (questo !== giro || !mappaAperta) return;
    if (d === undefined) avvisa("Non riesco a leggere la mappa. Chiudi e riprova.");
    else if (d === null) { ricevuta(null); $("mappa").lastChild.textContent = "Scegli prima la cartella dei corsi con “Cartella”."; }
    else ricevuta(d);
  }
  function carica(nome) {
    const attesa = nodo("div", "punti");
    attesa.append(nodo("i"), nodo("i"), nodo("i"));
    $("mappa").replaceChildren(...intestazione(), attesa);
    $("mappa").scrollTop = 0;
    return chiedi(() => api.mappa(nome));
  }
  function rifa(cosa, nome) { const questo = corso; return chiedi(() => cosa(questo, nome)); }

  apriMappa = () => {
    if (fase) return;
    mappaAperta = true;
    document.body.classList.add("mappa");
    pronte(false);
    nascondiBarretta();
    avvisa("");
    corsi = [];
    carica(null);
  };
  chiudiMappa = () => {
    if (!mappaAperta) return;
    if (mod) chiudiCorrezione();
    mappaAperta = false;
    document.body.classList.remove("mappa");
    $("mappa").replaceChildren();
  };

  $("apri-mappa").onclick = () => apriMappa();
  $("chiudi-mappa").onclick = () => chiudiMappa();
  $("annulla").onclick = annulla;
  // Un campo appena corretto si salva prima che agisca il pulsante premuto: altrimenti il ridisegno si mangia il clic.
  const scrive = () => document.activeElement?.closest?.(".correggi input");
  document.addEventListener("mousedown", (e) => { if (scrive() && e.target.closest("button")) e.preventDefault(); }, true);
  document.addEventListener("click", (e) => { if (e.target.closest("button")) scrive()?.blur(); }, true);
  document.addEventListener("keydown", (e) => {
    if (!mappaAperta || document.querySelector("dialog[open], :popover-open")) return;
    if (e.key === "Escape") { if (mod) chiudiCorrezione(); else chiudiMappa(); }
    if (e.ctrlKey && e.key === "z" && !e.target.matches("input")) { e.preventDefault(); annulla(); }
  });
  // Tornando dal browser può essere cambiata la slide davanti.
  window.addEventListener("focus", async () => {
    if (!mappaAperta || !m || mod) return;
    const ora = await api.mappa_qui();
    if (m && !mod && String(ora) !== String(qui)) { qui = ora; scrivi(); }
  });
}
