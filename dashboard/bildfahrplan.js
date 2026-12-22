// Bildfahrplan (Marey-Diagramm) als SVG: Stationen untereinander, Zeit nach rechts.
// linien: [{ plan: [[stationsIndex, minute], …], ist: [[…]], farbe, text }]
"use strict";
function bildfahrplanSvg({ stationen, linien, x0, x1, ticks, titel }) {
  const B = 900, H = (stationen.length > 15 ? 16 : 22) * stationen.length + 40, L = 118, R = 64, O = 10;
  const X = (m) => L + (m - x0) / (x1 - x0) * (B - L - R);
  const Y = (i) => O + i * (H - O - 30) / (stationen.length - 1);
  const esc = (t) => String(t).replace(/[<>&"]/g, "");
  let s = `<svg viewBox="0 0 ${B} ${H}" width="100%" role="img" aria-label="${esc(titel)}" style="display:block">`;
  stationen.forEach((n, i) => {
    s += `<line x1="${L}" y1="${Y(i)}" x2="${B - R}" y2="${Y(i)}" stroke="var(--linie)" />`;
    s += `<text x="${L - 8}" y="${Y(i) + 4}" font-size="11" text-anchor="end" fill="var(--gedaempft)">${esc(n)}</text>`;
  });
  (ticks || []).forEach(([m, t], k, a) => {
    s += `<text x="${X(m)}" y="${H - 8}" font-size="11" text-anchor="${k === a.length - 1 ? "end" : k ? "middle" : "start"}" fill="var(--gedaempft)">${esc(t)}</text>`;
  });
  const pts = (p) => p.map(([i, m]) => `${X(m).toFixed(1)},${Y(i).toFixed(1)}`).join(" ");
  linien.forEach((l) => {
    if (l.plan) s += `<polyline points="${pts(l.plan)}" fill="none" stroke="var(--gedaempft)" stroke-opacity="0.55" stroke-width="1" stroke-dasharray="3 3" />`;
    s += `<polyline points="${pts(l.ist)}" fill="none" stroke="${l.farbe}" stroke-width="2.2" stroke-linejoin="round"><title>${esc(l.text || "")}</title></polyline>`;
    if (l.label) {
      const [i, m] = l.ist[l.ist.length - 1];
      s += `<text x="${X(m) + 6}" y="${Y(i) + 4}" font-size="11" font-weight="600" fill="${l.farbe}">${esc(l.label)}</text>`;
    }
  });
  return s + "</svg>";
}
const BF_FARBE = (v) => v < 3 ? "var(--punkt-ok)" : v < 6 ? "var(--punkt-mittel)" : "var(--punkt-schlecht)";
