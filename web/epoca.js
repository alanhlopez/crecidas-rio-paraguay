// epoca.js — "¿Es normal este nivel para la época del año?" (sección Hoy). Datos: epoca.csv y epoca_hoy.json (pipeline/epoca.py).
// Eje de septiembre a agosto (365 fechas, sin el 29/2). Franja: percentil 10 a 90 de cada fecha ("lo habitual"); líneas finas:
// mediana y máximo de cada fecha; temporada 2026-27 gruesa; 2018-19, 2015-16 y 1982-83 finas, con el color de su crecida en
// toda la página (core.js); umbrales 4,5, 5,5 y 8 m. Cada temporada lleva su etiqueta cerca de su pico, sin tapar los umbrales
// ni otras líneas.
(function(){
  const {f2, TH, hlColor} = window.RP;
  const MES = ['enero','febrero','marzo','abril','mayo','junio','julio','agosto','septiembre','octubre','noviembre','diciembre'];
  const MES_C = ['ene','feb','mar','abr','may','jun','jul','ago','sep','oct','nov','dic'];
  const num = v => (v === null || v === undefined || v === '') ? null : +v;
  const fila0 = a => a.status === 'ok' ? ((a.json && a.json.rows) || a.data || [])[0] : null;
  const hoyPy = () => new Intl.DateTimeFormat('en-CA', {timeZone: 'America/Asuncion'}).format(new Date());
  const dmc = s => { const [, m, d] = s.split('-'); return (+d) + '/' + (+m); };
  // orden de dibujo y de la leyenda: la actual primero
  const SERIES = [
    {k: 't2026', nombre: '2026-27', color: 'var(--color-warn)', w: 3.5},
    {k: 't2018', nombre: '2018-19', color: hlColor('2019'), w: 1.4},
    {k: 't2015', nombre: '2015-16', color: hlColor('2015-16'), w: 1.4},
    {k: 't1982', nombre: '1982-83', color: hlColor('1982-83'), w: 1.4},
  ];

  for (const [n, k] of [['sw-ep18', '2019'], ['sw-ep15', '2015-16'], ['sw-ep82', '1982-83']]) dash.draw(n, el => { el.style.background = hlColor(k); });

  // Frase del día (calculada en pipeline/epoca.py y verificada en estado.py, afirmación 'epoca-hoy'). Solo se muestra si es del
  // último dato de Asunción (estado.json): si epoca.py falló y el archivo quedó viejo, no se muestra.
  dash.draw('epoca-frase', el => {
    const a = dash.data('epoca_hoy'), e = dash.data('estado'), p = el.closest('p');
    const ocultar = () => { el.textContent = ''; if (p) p.hidden = true; };
    if (a.status === 'loading' || e.status === 'loading') { el.textContent = '—'; return; }
    const h = fila0(a), est = fila0(e);
    if (!h || !h.frase || !est || h.fecha !== est.dmh_asuncion_hasta) { ocultar(); return; }
    if (p) p.hidden = false;
    const pre = h.fecha === hoyPy() ? 'Hoy, ' + dmc(h.fecha) + ', ' : 'El ' + dmc(h.fecha) + ' (último dato publicado por la DMH), ';
    el.textContent = pre + h.frase;
  });
  dash.draw('epoca-anios', el => {
    const h = fila0(dash.data('epoca_hoy'));
    el.textContent = h ? (h.anios_por_fecha_min === h.anios_por_fecha_max ? String(h.anios_por_fecha_min) : h.anios_por_fecha_min + ' y ' + h.anios_por_fecha_max) : '—';
  });

  // Dibujo del gráfico de época, compartido con la sección Otras ciudades (ciudades.js). R: filas con x (0–364), md, n, p10, p50,
  // p90, mx, amx y una columna por temporada; SERIES: [{k, nombre, color, w}], la primera es la actual; UMB: [[nivel, texto]];
  // opts: {aria, techo (mínimo del eje y), sinEtiquetaChico: [k], umbralesEnLeyendaChico (en el celular, sin texto sobre las líneas)}.
  const grafico = (el, R, SERIES, UMB, opts) => {
    const ACT = SERIES[0].k;
    const W = Math.max(300, el.clientWidth), H = Math.max(380, Math.min(440, W * 0.5)), chico = W < 500;
    const m = {t: 14, r: chico ? 12 : 16, b: 30, l: 40};
    const x = d3.scaleLinear().domain([0, 364]).range([m.l, W - m.r]);
    const ymin = Math.min(0, d3.min(R, d => d.p10)), ymax = Math.max(opts.techo || 0, d3.max(R, d => d.mx), ...UMB.map(u => u[0]));
    const y = d3.scaleLinear().domain([ymin, ymax]).nice().range([H - m.b, m.t]);
    const svg = d3.select(el).append('svg').attr('viewBox', `0 0 ${W} ${H}`).attr('height', H).attr('role', 'img')
      .attr('aria-label', opts.aria);
    // meses: marca al comienzo de cada uno, nombre en el medio
    const ini = R.filter(d => d.md.endsWith('-01'));
    svg.append('g').selectAll('line').data(ini).join('line').attr('x1', d => x(d.x)).attr('x2', d => x(d.x)).attr('y1', H - m.b).attr('y2', H - m.b + 5).attr('stroke', 'var(--cds-chart-axis)');
    svg.append('line').attr('x1', m.l).attr('x2', W - m.r).attr('y1', H - m.b).attr('y2', H - m.b).attr('stroke', 'var(--cds-chart-axis)');
    svg.append('g').selectAll('text').data(ini).join('text').attr('x', d => x(d.x + 15)).attr('y', H - m.b + 18).attr('text-anchor', 'middle')
      .text((d, i) => (chico && i % 2) ? '' : MES_C[+d.md.slice(0, 2) - 1]);
    svg.append('g').attr('transform', `translate(${m.l},0)`).call(d3.axisLeft(y).ticks(8).tickSize(-(W - m.l - m.r)).tickFormat(d => d + ' m'))
      .call(g => g.select('.domain').remove()).call(g => g.selectAll('line').attr('stroke', 'var(--cds-chart-grid)'));
    // lo habitual: percentil 10 a 90
    svg.append('path').datum(R).attr('d', d3.area().x(d => x(d.x)).y0(d => y(d.p10)).y1(d => y(d.p90)))
      .style('fill', 'var(--cds-chart-muted)').attr('opacity', 0.22);
    const linea = k => d3.line().defined(d => d[k] !== null).x(d => x(d.x)).y(d => y(d[k]));
    svg.append('path').datum(R).attr('d', linea('p50')).attr('fill', 'none').style('stroke', 'var(--cds-text-secondary)').attr('stroke-width', 1).attr('stroke-dasharray', '4 3');
    svg.append('path').datum(R).attr('d', linea('mx')).attr('fill', 'none').style('stroke', 'var(--color-fg)').attr('stroke-width', 1).attr('opacity', 0.7);
    // umbrales
    const tg = svg.append('g');
    const usadasU = [];
    [...UMB].sort((a, b) => b[0] - a[0]).forEach(([v, l]) => {
      tg.append('line').attr('x1', m.l).attr('x2', W - m.r).attr('y1', y(v)).attr('y2', y(v)).attr('stroke', 'var(--cds-chart-reference)').attr('stroke-dasharray', '4 4');
      if (chico && opts.umbralesEnLeyendaChico) return;
      // sin encimarse: si choca con el de arriba, va debajo de su línea; si igual choca, queda solo en la leyenda
      const ty = [y(v) - 4, y(v) + 13].find(t => usadasU.every(u => Math.abs(u - t) >= 14)); if (ty === undefined) return; usadasU.push(ty);
      tg.append('text').attr('class', 'halo').attr('x', W - m.r - 2).attr('y', ty).attr('text-anchor', 'end').text(l + ' ' + f2(v) + ' m'); });
    // temporadas (la actual, arriba de todo)
    for (const s of [...SERIES].reverse())
      svg.append('path').datum(R).attr('d', linea(s.k)).attr('fill', 'none').style('stroke', s.color).attr('stroke-width', s.w);
    const ult = R.filter(d => d[ACT] !== null).pop();
    if (ult) svg.append('circle').attr('cx', x(ult.x)).attr('cy', y(ult[ACT])).attr('r', 4).style('fill', 'var(--color-warn)');
    tg.selectAll('text').raise(); tg.raise();   // etiquetas de los umbrales, encima de las líneas

    // Etiqueta de cada temporada cerca de su pico. Se prueban posiciones alrededor de los puntos más altos de la línea y se elige la
    // primera cuyo recuadro no toca: los umbrales (línea y texto), las otras líneas (temporadas, máximo y mediana), las etiquetas
    // ya puestas ni el borde. Si ninguna sirve, la de menos choques.
    const ocupado = [];   // recuadros ya usados (textos de umbrales y etiquetas)
    tg.selectAll('text').each(function(){ const b = this.getBBox(); ocupado.push({x: b.x, y: b.y, w: b.width, h: b.height}); });
    // puntos de cada línea cada ~2 px (también en los tramos empinados entre un día y el siguiente)
    const puntos = k => { const out = [];
      for (let i = 0; i < R.length; i++) { const d = R[i]; if (d[k] === null) continue; const p = {px: x(d.x), py: y(d[k])}; out.push(p);
        const e = R[i + 1]; if (!e || e[k] === null) continue; const q = {px: x(e.x), py: y(e[k])};
        const n = Math.ceil(Math.hypot(q.px - p.px, q.py - p.py) / 2);
        for (let j = 1; j < n; j++) out.push({px: p.px + (q.px - p.px) * j / n, py: p.py + (q.py - p.py) * j / n}); }
      return out; };
    const lineas = Object.fromEntries([...SERIES.map(s => s.k), 'mx', 'p50'].map(k => [k, puntos(k)]));
    const yUmb = UMB.map(([v]) => y(v));
    const corta = (r, b) => !(r.x + r.w + 2 < b.x || b.x + b.w + 2 < r.x || r.y + r.h + 1 < b.y || b.y + b.h + 1 < r.y);
    const choques = (r, propia) => {
      let c = 0;
      if (r.x < m.l || r.x + r.w > W - m.r || r.y < m.t - 2 || r.y + r.h > H - m.b) c += 100;
      for (const b of ocupado) if (corta(r, b)) c += 10;
      for (const yu of yUmb) if (yu >= r.y - 1 && yu <= r.y + r.h + 1) c += 5;
      for (const [k, pts] of Object.entries(lineas)) if (k !== propia)
        for (const p of pts) if (p.px >= r.x - 1 && p.px <= r.x + r.w + 1 && p.py >= r.y - 1 && p.py <= r.y + r.h + 1) { c += 3; break; }
      for (const p of lineas[propia]) if (p.px >= r.x - 1 && p.px <= r.x + r.w + 1 && p.py >= r.y - 1 && p.py <= r.y + r.h + 1) { c += 3; break; }
      return c;
    };
    const lab = svg.append('g');
    for (const s of SERIES) {
      if (chico && (opts.sinEtiquetaChico || []).includes(s.k)) continue;   // en el celular, solo en la leyenda
      const pts = R.filter(d => d[s.k] !== null); if (!pts.length) continue;
      const t = lab.append('text').text(s.nombre).style('fill', s.color).style('font-weight', s.k === ACT ? '700' : '600')
        .attr('class', 'halo').attr('x', 0).attr('y', 0);
      const bb = t.node().getBBox(), tw = bb.width, th = bb.height;
      // candidatos: los 20 puntos más altos de la línea, separados al menos 6 días
      const altos = [...pts].sort((p, q) => q[s.k] - p[s.k]); const cand = s.k === ACT ? [pts[pts.length - 1]] : [];   // la actual, primero junto al último dato
      if (s.k !== ACT) for (const p of altos) { if (cand.every(c => Math.abs(c.x - p.x) >= 6)) cand.push(p); if (cand.length >= 20) break; }   // la actual, solo junto al último dato
      // entre todas las posiciones, la de menos choques y, a igualdad, la más cerca del pico (centro de la etiqueta a la línea)
      const ref = s.k === ACT ? pts[pts.length - 1] : altos[0], pk = {px: x(ref.x), py: y(ref[s.k])};
      let mejor = null;
      for (const p of cand) {
        const px = x(p.x), py = y(p[s.k]);
        for (const [dx, dy] of [[-tw / 2, -8], [6, -6], [-tw - 6, -6], [-tw / 2, th + 6], [6, th + 2], [-tw - 6, th + 2], [-tw / 2, -20], [-tw / 2, th + 18], [6, -18], [-tw - 6, -18], [-tw / 2, -32], [-tw / 2, th + 30]]) {
          const r = {x: px + dx, y: py + dy - th + 3, w: tw, h: th};
          const c = choques(r, s.k), dist = Math.hypot(r.x + tw / 2 - pk.px, r.y + th / 2 - pk.py) + 2 * Math.hypot(r.x + tw / 2 - px, r.y + th / 2 - py);
          if (!mejor || c < mejor.c || (c === mejor.c && dist < mejor.dist)) mejor = {c, r, dist};
        }
      }
      t.attr('x', mejor.r.x).attr('y', mejor.r.y + th - 3);
      ocupado.push(mejor.r);
    }

    // cursor / toque: fecha, nivel, mediana y máximo con su año
    const tip = d3.select(el).append('div').attr('class', 'tip').style('display', 'none');
    const regla = svg.append('line').attr('y1', m.t).attr('y2', H - m.b).attr('stroke', 'var(--cds-chart-axis)').style('display', 'none');
    const mostrar = ev => {
      const [px] = d3.pointer(ev); const i = Math.max(0, Math.min(364, Math.round(x.invert(px)))); const d = R[i]; if (!d) return;
      const [mm, dd] = d.md.split('-');
      regla.style('display', null).attr('x1', x(i)).attr('x2', x(i));
      tip.style('display', null).selectAll('*').remove();
      tip.append('b').text((+dd) + ' de ' + MES[+mm - 1]);
      for (const s of SERIES) if (d[s.k] !== null) tip.append('div').text(s.nombre + ': ' + f2(d[s.k]) + ' m');
      if (d[ACT] === null) tip.append('div').text(SERIES[0].nombre + ': todavía sin dato');
      tip.append('div').text('Mediana: ' + f2(d.p50) + ' m');
      tip.append('div').text('Máximo: ' + f2(d.mx) + ' m (' + d.amx + ')');
      tip.append('div').text('Lo habitual: ' + f2(d.p10) + ' a ' + f2(d.p90) + ' m · ' + d.n + ' años');
      const tw = tip.node().offsetWidth; let lx = x(i) + 12; if (lx + tw > W) lx = x(i) - tw - 12;
      tip.style('left', Math.max(0, lx) + 'px').style('top', m.t + 'px');
    };
    svg.append('rect').attr('x', m.l).attr('y', m.t).attr('width', W - m.l - m.r).attr('height', H - m.t - m.b).attr('fill', 'transparent')
      .style('touch-action', 'pan-y').on('pointermove', mostrar).on('pointerdown', mostrar)
      // con el dedo, el tooltip queda hasta el próximo toque (al levantar el dedo el navegador dispara pointerleave)
      .on('pointerleave', ev => { if (ev.pointerType === 'touch') return; tip.style('display', 'none'); regla.style('display', 'none'); });
  };
  window.RP_grafEpoca = grafico;

  dash.draw('epoca', el => {
    const a = dash.data('epoca');
    el.querySelectorAll('svg,.tip,.err').forEach(n => n.remove());
    if (a.status === 'loading') { el.textContent = ''; return; }
    if (a.status === 'error') { el.textContent = ''; const p = document.createElement('p'); p.className = 'err'; p.textContent = dash.ERROR_CARGA; el.append(p); return; }
    if (a.status !== 'ok') { el.textContent = '—'; return; }
    el.textContent = '';
    const R = a.data.map(d => ({x: +d.pos, md: d.mes_dia, n: +d.n_anios, p10: +d.p10_m, p50: +d.mediana_m, p90: +d.p90_m, mx: +d.max_m, amx: d.max_anio,
      ...Object.fromEntries(SERIES.map(s => [s.k, num(d[s.k])]))}));
    grafico(el, R, SERIES, [[TH.am, 'alerta amarilla'], [TH.cr, 'crítico'], [TH.ev, 'evacuación']], {techo: 9.5, sinEtiquetaChico: ['t2018'],
      aria: 'Nivel del río en Asunción por fecha del año, de septiembre a agosto: lo habitual (8 de cada 10 años), la mediana y el máximo de cada día desde 1904, la temporada 2026-27 y las de 2018-19, 2015-16 y 1982-83'});
  });
})();
