// La schermata vuota: i nastri si aprono e chiudono con le punte ferme, la stella pulsa.
"use strict";
(() => {
const svg = document.getElementById("anima"), C = 966;
svg.innerHTML = `<defs>
<linearGradient id="oro" gradientUnits="userSpaceOnUse" x1="200" y1="900" x2="1550" y2="350"><stop offset="0" stop-color="#d9952f"/><stop offset=".5" stop-color="#fbe795"/><stop offset="1" stop-color="#d7922e"/></linearGradient>
<linearGradient id="bronzo" gradientUnits="userSpaceOnUse" x1="300" y1="200" x2="900" y2="900"><stop offset="0" stop-color="#c48e38"/><stop offset="1" stop-color="#87501b"/></linearGradient>
<filter id="alone" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="36"/></filter></defs>
<g class="back"><g><path d="M97,964C300,920 385,810 455,645C525,480 575,350 690,240C770,165 860,126 965,126C1125,126 1230,215 1335,355C1490,570 1650,880 1836,968C1700,945 1590,840 1500,700C1400,540 1340,420 1250,300C1175,205 1080,152 985,152C870,152 775,240 690,390C620,520 585,640 515,735C415,865 270,940 97,964Z" fill="url(#bronzo)" class=""/></g>
<g transform="rotate(180 966 966)"><path d="M97,964C300,920 385,810 455,645C525,480 575,350 690,240C770,165 860,126 965,126C1125,126 1230,215 1335,355C1490,570 1650,880 1836,968C1700,945 1590,840 1500,700C1400,540 1340,420 1250,300C1175,205 1080,152 985,152C870,152 775,240 690,390C620,520 585,640 515,735C415,865 270,940 97,964Z" fill="url(#bronzo)" class=""/></g></g>
<g class="extra"><g><path d="M442,533C260,615 97,780 97,965C97,1060 130,1140 185,1215L215,1150C170,1085 143,1000 143,910C143,745 270,625 442,533Z" fill="url(#bronzo)" class=""/></g>
<g transform="rotate(180 966 966)"><path d="M442,533C260,615 97,780 97,965C97,1060 130,1140 185,1215L215,1150C170,1085 143,1000 143,910C143,745 270,625 442,533Z" fill="url(#bronzo)" class=""/></g></g>
<g class="front"><g><path d="M1285,795C1260,640 1120,497 935,497C770,497 640,585 520,690C660,610 800,540 965,540C1125,540 1230,650 1285,795Z" fill="url(#bronzo)" class=""/><path d="M475,1645C290,1560 172,1390 172,1230C172,990 300,830 500,660C740,460 910,325 1110,325C1340,325 1478,500 1478,710C1478,890 1380,1040 1233,1145C1350,1030 1430,880 1430,730C1430,550 1300,435 1120,435C920,435 760,545 560,710C370,870 255,1075 255,1305C255,1470 340,1570 475,1645Z" fill="url(#oro)" class=""/><path d="M330,1500C230,1380 205,1250 225,1130C265,900 420,780 580,650C780,480 930,381 1115,381C1260,381 1360,450 1410,530" class="shine" fill="none" stroke="#fdf0b8" stroke-width="9" stroke-linecap="round" opacity="1" pathLength="100"/></g>
<g transform="rotate(180 966 966)"><path d="M1285,795C1260,640 1120,497 935,497C770,497 640,585 520,690C660,610 800,540 965,540C1125,540 1230,650 1285,795Z" fill="url(#bronzo)" class=""/><path d="M475,1645C290,1560 172,1390 172,1230C172,990 300,830 500,660C740,460 910,325 1110,325C1340,325 1478,500 1478,710C1478,890 1380,1040 1233,1145C1350,1030 1430,880 1430,730C1430,550 1300,435 1120,435C920,435 760,545 560,710C370,870 255,1075 255,1305C255,1470 340,1570 475,1645Z" fill="url(#oro)" class=""/><path d="M330,1500C230,1380 205,1250 225,1130C265,900 420,780 580,650C780,480 930,381 1115,381C1260,381 1360,450 1410,530" class="shine" fill="none" stroke="#fdf0b8" stroke-width="9" stroke-linecap="round" opacity="1" pathLength="100"/></g></g>
<g class="star"><path d="M966,643C992,830 1018,898 1075,927C1122,948 1185,956 1289,966C1185,978 1112,990 1065,1017C1012,1052 990,1128 966,1289C942,1128 920,1050 867,1017C820,990 747,978 643,966C747,956 810,948 857,927C914,898 940,830 966,643Z" fill="#fffbe0" opacity=".55" filter="url(#alone)" class="halo"/><path d="M966,643C992,830 1018,898 1075,927C1122,948 1185,956 1289,966C1185,978 1112,990 1065,1017C1012,1052 990,1128 966,1289C942,1128 920,1050 867,1017C820,990 747,978 643,966C747,956 810,948 857,927C914,898 940,830 966,643Z" fill="#fffce6"/></g>`;
const stella = svg.querySelector(".star"), alone = svg.querySelector(".halo");
const tratti = [...svg.querySelectorAll("path")].filter((e) => !stella.contains(e)).map((e) => ({ e, d: e.getAttribute("d"), dietro: !!e.closest(".back, .extra"), luce: e.classList.contains("shine") }));
for (const t of tratti) if (t.luce) { t.e.style.strokeDasharray = "35 65"; t.e.style.strokeWidth = 13; }
const scintille = [...Array(9)].map((_, i) => {
  const c = svg.appendChild(document.createElementNS("http://www.w3.org/2000/svg", "circle"));
  c.setAttribute("fill", "#fff3c4");
  c.setAttribute("r", 5 + (i % 3) * 3);
  return { c, x: 380 + ((i * 547) % 1180), sfasa: i / 9 };
});

function disegna(T) {
  for (const t of tratti) {
    const o = 34 * Math.sin(T * 1.2 - (t.dietro ? 0.9 : 0));
    t.e.setAttribute("d", t.d.replace(/(-?[\d.]+),(-?[\d.]+)/g, (_, x, y) => {
      const peso = Math.sin(Math.PI * Math.min(1, Math.max(0, (x - 97) / 1739)));
      return `${x},${(+y + o * peso * Math.tanh((y - C) / 220)).toFixed(1)}`;
    }));
    if (t.luce) t.e.style.strokeDashoffset = -T * 9;
  }
  const q = Math.sin(T * 1.6), s = 1 + 0.09 * q;
  stella.setAttribute("transform", `translate(${C} ${C}) scale(${s}) translate(${-C} ${-C})`);
  alone.style.opacity = 0.6 + 0.4 * q;
  for (const p of scintille) {
    const u = (T * 0.07 + p.sfasa) % 1;
    p.c.setAttribute("cx", p.x + 40 * Math.sin(u * 6.3));
    p.c.setAttribute("cy", 1600 - 1300 * u);
    p.c.setAttribute("opacity", (0.7 * Math.sin(Math.PI * u)).toFixed(2));
  }
}

// Si muove solo quando si vede, a 30 fotogrammi: la scheda video serve al modello.
const fermo = matchMedia("(prefers-reduced-motion: reduce)");
let giro = 0, prima = 0, T = 0;
function passo(ora) {
  giro = requestAnimationFrame(passo);
  if (ora - prima < 32) return;
  T += Math.min(ora - prima, 50) / 1000;
  prima = ora;
  disegna(T);
}
new IntersectionObserver(([v]) => {
  cancelAnimationFrame(giro);
  if (v.isIntersecting && !fermo.matches) giro = requestAnimationFrame(passo);
}).observe(svg);
disegna(0);
})();
