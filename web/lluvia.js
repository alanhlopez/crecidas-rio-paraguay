// lluvia.js — "Lluvia en la cuenca" (MAQUETA): lluvia observada (MERGE) y pronosticada (CHIRPS3-GEFS) por subcuenca, desde
// data/lluvia_cuenca.json (pipeline/lluvia.py). Dato de lluvia, no pronóstico del nivel: el modelo publicado no usa lluvia.
(function(){
  const f0 = v => v == null ? '—' : Math.round(v).toLocaleString('es-PY');
  const dmy = s => { const [y,m,d] = s.split('-'); return (+d)+'/'+(+m)+'/'+y; };
  const dm = s => { const [, m, d] = s.split('-'); return (+d)+'/'+(+m); };
  const menos = (s, n) => { const t = new Date(s + 'T12:00:00Z'); t.setUTCDate(t.getUTCDate() - n); return t.toISOString().slice(0, 10); };
  const ORDEN = ['incremental_este', 'incremental_oeste', 'alta'];
  const RIOPY = 'https://bpereirapy.github.io/riopy-asuncion/';
  // días entre una fecha AAAA-MM-DD y hoy en Asunción: si la cadena dejó de actualizar la lluvia, no se presenta como actual
  const hoyPy = () => new Intl.DateTimeFormat('en-CA', {timeZone: 'America/Asuncion'}).format(new Date());
  const diasAtras = s => Math.round((Date.parse(hoyPy() + 'T12:00:00Z') - Date.parse(s + 'T12:00:00Z')) / 864e5);
  const VIEJO = 2;

  const tarjeta = (titulo, mm, detalle, fuente) => {
    const c = document.createElement('div'); c.className = 'card lluvia-dato';
    const h = document.createElement('div'); h.className = 'lluvia-tit'; h.textContent = titulo;
    const v = document.createElement('div'); v.className = 'lluvia-mm'; v.textContent = f0(mm) + ' mm';
    const d = document.createElement('div'); d.className = 'lluvia-det'; d.textContent = detalle;
    const f = document.createElement('div'); f.className = 'lluvia-fte'; f.textContent = fuente;
    c.append(h, v, d, f); return c;
  };
  // percentil 100 = más lluvia que en todos los años de la base: se dice con palabras y con cuántos años son
  const pct = (p, n) => p == null ? 'sin percentil' : (p === 100 && n ? `más que en las mismas fechas de cualquiera de los ${n} años de 1998–2020`
    : `percentil ${p} frente a 1998–2020 (MERGE empieza en 1998)`);
  const pctTarj = (p, n) => p == null ? 'sin percentil' : (p === 100 && n ? `más que los ${n} años` : `percentil ${p}`);
  const pctCorto = (p, n) => p == null ? '—' : (p === 100 && n ? `más que los ${n} años` : String(p));

  dash.draw('lluvia', el => {
    const a = dash.data('lluvia'); el.replaceChildren();
    if (a.status === 'loading') return;
    if (a.status !== 'ok') { const p = document.createElement('p'); p.className = 'err'; p.textContent = 'No se pudo cargar la lluvia.'; el.append(p); return; }
    const L = a.data, ob = L.observada, pr = L.pronosticada;
    const f7 = `${ob.fuente}, ${dm(menos(ob.hasta, 6))} al ${dmy(ob.hasta)}`, f14 = `${ob.fuente}, ${dm(menos(ob.hasta, 13))} al ${dmy(ob.hasta)}`;
    const fp = `${pr.fuente}, emitido el ${dmy(pr.emision)}, para ${dm(pr.desde)} al ${dmy(pr.hasta)}`;
    const k = 'incremental_este', o = ob.subcuencas[k], p = pr.subcuencas[k];
    const tit = document.createElement('p'); tit.className = 'sub'; tit.style.margin = '0 0 var(--cds-gap-xs)';
    tit.textContent = `Cuenca incremental Porto Murtinho → Asunción, margen izquierda: Paraguay oriental y el lado brasileño del Apa (${f0(L.areas_km2[k])} km²). El Chaco y la cuenca alta, más abajo.`;
    const g = document.createElement('div'); g.className = 'lluvia-grid';
    g.append(
      tarjeta('Últimos 7 días', o.mm_7d, `${pct(o.percentil_7d, o.anios_base_7d)} · lo normal: ${f0(o.normal_7d)} mm`, f7),
      tarjeta('Últimos 14 días', o.mm_14d, `${pct(o.percentil_14d, o.anios_base_14d)} · lo normal: ${f0(o.normal_14d)} mm`, f14),
      tarjeta('Próximos 10 días (pronóstico de lluvia)', p.mm_10d, `lo normal: ${f0(p.normal_10d)} mm`, fp));
    // tabla por subcuenca
    const w = document.createElement('div'); w.className = 'twrap lluvia-tabla'; w.style.marginTop = 'var(--cds-gap-md)'; w.style.maxHeight = 'none';
    const t = document.createElement('table'); const th = document.createElement('thead'); const tb = document.createElement('tbody');
    th.innerHTML = '<tr><th>Subcuenca</th><th>7 días (mm)</th><th>Percentil</th><th>14 días (mm)</th><th>Percentil</th><th>Próximos 10 días (mm)</th><th>Normal 10 días (mm)</th></tr>';
    for (const s of ORDEN) { const r = ob.subcuencas[s], q = pr.subcuencas[s], tr = document.createElement('tr');
      for (const v of [L.nombres[s], f0(r.mm_7d), pctCorto(r.percentil_7d, r.anios_base_7d), f0(r.mm_14d), pctCorto(r.percentil_14d, r.anios_base_14d), f0(q.mm_10d), f0(q.normal_10d)]) {
        const td = document.createElement('td'); td.textContent = v; tr.append(td); }
      tb.append(tr); }
    t.append(th, tb); w.append(t);
    // en celular, una tarjeta por subcuenca en lugar de la tabla (que obligaba a desplazar para ver los números)
    const cs = document.createElement('div'); cs.className = 'lluvia-subs';
    for (const s of ORDEN) { const r = ob.subcuencas[s], q = pr.subcuencas[s], c = document.createElement('div'); c.className = 'card lluvia-sub';
      const h = document.createElement('div'); h.className = 'lluvia-tit'; h.style.fontWeight = '600'; h.textContent = L.nombres[s];
      const dl = document.createElement('dl');
      for (const [k, v] of [['7 días', `${f0(r.mm_7d)} mm · ${pctTarj(r.percentil_7d, r.anios_base_7d)}`],
                            ['14 días', `${f0(r.mm_14d)} mm · ${pctTarj(r.percentil_14d, r.anios_base_14d)}`],
                            ['Próximos 10 días', `${f0(q.mm_10d)} mm (normal ${f0(q.normal_10d)})`]]) {
        const dt = document.createElement('dt'); dt.textContent = k; const dd = document.createElement('dd'); dd.textContent = v; dl.append(dt, dd); }
      c.append(h, dl); cs.append(c); }
    const n = document.createElement('p'); n.className = 'sub'; n.style.marginTop = 'var(--cds-gap-sm)';
    n.textContent = `Los milímetros observados son una estimación de MERGE, que combina satélite (GPM) y pluviómetros; no son una medición directa. Cada día de MERGE va de las 13 UTC del día anterior a las 12 UTC del día (de 10 a 9 de la mañana en Asunción). El pronóstico arranca el día de su emisión, así que lo observado y lo pronosticado pueden solaparse ese primer día: no se suman. Percentil: % de los años 1998–2020 con menos lluvia en las mismas fechas (MERGE empieza en 1998); lo normal es la mediana de esos años. Lo normal del pronóstico es la climatología del propio CHC, que no documenta qué período usa. Promedio de cada subcuenca ponderado por superficie (HydroBASINS, sin el Pilcomayo).`;
    const lic = document.createElement('p'); lic.className = 'sub';
    lic.innerHTML = 'MERGE: CPTEC/INPE, licencia <a href="https://creativecommons.org/licenses/by-sa/4.0/deed.es" target="_blank" rel="noopener">CC BY-SA 4.0</a>; Rozante, J. R., Moreira, D. S., Gonçalves, L. G. G. y Vila, D. A. (2010), <i>Weather and Forecasting</i> 25(3): 885–894, doi:10.1175/2010WAF2222325.1. CHIRPS3-GEFS: Climate Hazards Center (UCSB), <a href="https://creativecommons.org/licenses/by/4.0/deed.es" target="_blank" rel="noopener">CC BY 4.0</a>; doi:10.15780/G2PH2M; Harrison et al. (2022), <i>Scientific Data</i> 9: 375.';
    const atr = Math.max(diasAtras(ob.hasta) - 1, diasAtras(pr.emision));   // MERGE de ayer y pronóstico de hoy son lo esperable
    if (atr > VIEJO) { const v = document.createElement('p'); v.className = 'err'; v.textContent = `Dato atrasado: la lluvia observada llega hasta el ${dmy(ob.hasta)} y el pronóstico es del ${dmy(pr.emision)}.`; el.prepend(v); }
    el.append(tit, g, w, cs, n, lic);
  });

  // Frase en la sección de proyección: X mm pronosticados (margen izquierda) y cuántas veces lo normal
  dash.draw('proy-lluvia', el => {
    const a = dash.data('lluvia'); el.replaceChildren(); if (a.status !== 'ok') return;
    const pr = a.data.pronosticada, q = pr.subcuencas.incremental_este;
    if (diasAtras(pr.emision) > VIEJO) { el.hidden = true; return; }   // pronóstico viejo: no se muestra como "próximos 10 días"
    el.hidden = false;
    const veces = q.normal_10d > 0 ? (q.mm_10d / q.normal_10d) : null;
    el.append(`El modelo no usa lluvia pronosticada. Para los próximos 10 días (${dm(pr.desde)} al ${dmy(pr.hasta)}), CHIRPS3-GEFS (emisión del ${dmy(pr.emision)}) pronostica ${f0(q.mm_10d)} mm en la cuenca incremental (margen izquierda), `
      + (veces == null ? 'sin dato de lo normal' : `${veces.toLocaleString('es-PY', {maximumFractionDigits: 1, minimumFractionDigits: 1})} veces lo normal`) + '. Ver también el ');
    const l = document.createElement('a'); l.href = RIOPY; l.target = '_blank'; l.rel = 'noopener'; l.textContent = 'pronóstico hidrológico de Pereira y Wehrle';
    el.append(l, ', que sí la incluye.');
  });
})();
