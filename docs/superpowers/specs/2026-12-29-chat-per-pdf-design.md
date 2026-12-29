# Una conversazione per PDF

**Perché.** Con una conversazione per pagina, cambiando slide la chat sparisce e per ripassare bisogna riaprire le pagine una a una.
Lo studente vuole un ambiente più ampio, da riguardare tutto insieme.

**Che cosa fa**

- Ogni PDF ha un'unica conversazione in ordine di tempo. Ogni domanda porta l'etichetta della sua pagina ("p. 8"); un clic la mostra.
- Cambiando slide nello stesso PDF la chat resta com'è. La domanda successiva riguarda la slide che si ha davanti.
- Citando una risposta vale la pagina di quella risposta.
- Le conversazioni per pagina già salvate si uniscono da sole quando si apre il loro PDF, ordinate per data. Gli originali restano in
  `memoria/per-pagina/`.
- "Ricomincia" cancella la conversazione di tutto il PDF, dopo una conferma che lo dice.
- L'avviso in alto compare solo se si passa a un altro PDF che ha già una conversazione.

**Che cosa vede il modello.** La slide davanti con le pagine collegate, poi al massimo gli ultimi 6 scambi e gli ultimi 4 su quella pagina,
ognuno con la pagina a cui si riferisce. Le lettere dei documenti citati (`B p. 3`) si riscrivono secondo l'elenco del momento.

**Approcci considerati**

1. *Un file per PDF, in ordine di tempo* — scelto dallo studente. Semplice da rileggere; le domande sulla stessa slide possono essere lontane.
2. *Un file per PDF, raggruppato per pagina* — scartato: una domanda nuova finirebbe in mezzo alla chat.
3. *Lasciare i file per pagina e unirli solo a schermo* — scartato: ogni salvataggio dovrebbe ricomporre l'ordine da molti file.

**Non fa.** Niente ricerca nella chat. Se si rinomina un PDF la sua conversazione non si ritrova, come prima.
