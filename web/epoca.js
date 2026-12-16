// epoca.js — "¿Es normal este nivel para la época del año?" (sección Hoy). Datos: epoca.csv y epoca_hoy.json (pipeline/epoca.py).
// Eje de septiembre a agosto (365 fechas, sin el 29/2). Franja: percentil 10 a 90 de cada fecha ("lo habitual"); líneas finas:
// mediana y máximo de cada fecha; temporada 2026-27 gruesa, 1982-83 y 2015-16 finas; umbrales 4,5, 5,5 y 8 m.
(function(){
  const {f2, TH, hlColor} = window.RP;
  const MES = ['enero','febrero','marzo','abril','mayo','junio','julio','agosto','septiembre','octubre','noviembre','diciembre'];
  const MES_C = ['ene','feb','mar','abr','may','jun','jul','ago','sep','oct','nov','dic'];
  const num = v => (v === null || v === undefined || v === '') ? null : +v;
  const fila0 = a => a.status === 'ok' ? ((a.data && a.data.rows) || (a.json && a.json.rows) || a.data || [])[0] : null;
  const hoyPy = () => new Intl.DateTimeFormat('en-CA', {timeZone: 'America/Asuncion'}).format(new Date());
  const dmc = s => { const [, m, d] = s.split('-'); return (+d) + '/' + (+m); };
  const SERIES = [
    {k: 't2026', nombre: '2026-27', color: 'var(--color-warn)', w: 3.5},
    {k: 't1982', nombre: '1982-83', color: hlColor('1982-83'), w: 1.4},
    {k: 't2015', nombre: '2015-16', color: hlColor('2015-16'), w: 1.4},
  ];

  for (const [n, k] of [['sw-ep82', '1982-83'], ['sw-ep15', '2015-16']]) dash.draw(n, el => { el.style.background = hlColor(k); });

  // Frase del día (calculada en pipeline/epoca.py y verificada en estado.py, afirmación 'epoca-hoy')
  dash.draw('epoca-frase', el => {
    const a = dash.data('epoca_hoy');
    if (a.status === 'loading') { el.textContent = '—'; return; }
    if (a.status !== 'ok') { el.textContent = dash.ERROR_CARGA; return; }
    const h = fila0(a);
    if (!h || !h.frase) { el.textContent = 'No hay con qué comparar el último dato (fecha sin base histórica).'; return; }
    const pre = h.fecha === hoyPy() ? 'Hoy, ' + dmc(h.fecha) + ', ' : 'El ' + dmc(h.fecha) + ' (último dato publicado por la DMH), ';
    el.textContent = pre + h.frase;
  });
  dash.draw('epoca-anios', el => {
    const h = fila0(dash.data('epoca_hoy'));
    el.textContent = h ? (h.anios_por_fecha_min === h.anios_por_fecha_max ? String(h.anios_por_fecha_min) : h.anios_por_fecha_min + ' y ' + h.anios_por_fecha_max) : '—';
  });

  dash.draw('epoca', el => {
    const a = dash.data('epoca');
    el.querySelectorAll('svg,.tip,.err').forEach(n => n.remove());
    if (a.status === 'loading') { el.textContent = ''; return; }
    if (a.status === 'error') { el.textContent = ''; const p = document.createElement('p'); p.className = 'err'; p.textContent = dash.ERROR_CARGA; el.append(p); return; }
    if (a.status !== 'ok') { el.textContent = '—'; return; }
    el.textContent = '';
    const R = a.data.map(d => ({x: +d.pos, md: d.mes_dia, n: +d.n_anios, p10: +d.p10_m, p50: +d.mediana_m, p90: +d.p90_m, mx: +d.max_m, amx: d.max_anio,
      t2026: num(d.t2026), t1982: num(d.t1982), t2015: num(d.t2015)}));
    const W = Math.max(300, el.clientWidth), H = Math.max(380, Math.min(440, W * 0.5)), chico = W < 500;
    const m = {t: 14, r: chico ? 12 : 16, b: 30, l: 40};
    const x = d3.scaleLinear().domain([0, 364]).range([m.l, W - m.r]);
    const ymin = Math.min(0, d3.min(R, d => d.p10)), ymax = Math.max(9.5, d3.max(R, d => d.mx));
    const y = d3.scaleLinear().domain([ymin, ymax]).nice().range([H - m.b, m.t]);
    const svg = d3.select(el).append('svg').attr('viewBox', `0 0 ${W} ${H}`).attr('height', H).attr('role', 'img')
      .attr('aria-label', 'Nivel del río en Asunción por fecha del año, de septiembre a agosto: lo habitual (8 de cada 10 años), la mediana y el máximo de cada día desde 1904, la temporada 2026-27 y las de 1982-83 y 2015-16');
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
    [[TH.am, 'alerta amarilla'], [TH.cr, 'crítico'], [TH.ev, 'evacuación']].forEach(([v, l]) => {
      tg.append('line').attr('x1', m.l).attr('x2', W - m.r).attr('y1', y(v)).attr('y2', y(v)).attr('stroke', 'var(--cds-chart-reference)').attr('stroke-dasharray', '4 4');
      tg.append('text').attr('class', 'halo').attr('x', W - m.r - 2).attr('y', y(v) - 4).attr('text-anchor', 'end').text(l + ' ' + f2(v) + ' m'); });
    // temporadas (la actual, arriba de todo)
    for (const s of [...SERIES].reverse())
      svg.append('path').datum(R).attr('d', linea(s.k)).attr('fill', 'none').style('stroke', s.color).attr('stroke-width', s.w);
    const ult = R.filter(d => d.t2026 !== null).pop();
    if (ult) svg.append('circle').attr('cx', x(ult.x)).attr('cy', y(ult.t2026)).attr('r', 4).style('fill', 'var(--color-warn)');
    tg.selectAll('text').raise(); tg.raise();   // etiquetas de los umbrales, encima de las líneas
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
      if (d.t2026 === null) tip.append('div').text('2026-27: todavía sin dato');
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
  });
})();
