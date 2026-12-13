// delta.js — "¿Cuánto sube por día?": cambio diario del nivel (cm) de la crecida actual, promedio de 7 días y comparación
// con una crecida anterior (delta_diario.csv, armado en pipeline/prep.py sin interpolar: los días sin dato quedan en blanco).
(function(){
  const {f1, f2, NOW, HL, hlColor, dm} = window.RP;
  const COMP = ['2015-16', '1911-12', '1982-83', '1919'];
  const colorDe = k => HL.includes(k) ? hlColor(k) : dash.colors[3];
  const num = v => (v === '' || v === null || v === undefined) ? null : +v;
  const fd = s => { const [y,m,d] = s.split('-'); return (+d)+'/'+(+m)+'/'+y; };
  const cm = v => f1(Math.abs(v));
  let comp = '';

  const filas = () => {
    const a = dash.data('delta'); if (a.status !== 'ok') return null;
    const g = d3.group(a.data.map(d => ({c:d.crecida, cruce:d.cruce, x:+d.dia, f:d.fecha, n:num(d.nivel_m), d:num(d.delta_cm), m:num(d.media7_cm)})), d => d.c);
    for (const v of g.values()) v.sort((p,q) => p.x - q.x);
    return g;
  };

  // Selector "Comparar con"
  dash.draw('delta-sel', el => {
    if (el.options.length) return;
    for (const [v, t] of [['', 'ninguna'], ...COMP.map(k => [k, k])]) { const o = document.createElement('option'); o.value = v; o.textContent = t; el.append(o); }
    el.value = comp;
    el.onchange = () => { comp = el.value; dash.draw('delta'); dash.draw('delta-pico'); };
  });

  // Texto de arriba: últimos 7 días contra la semana anterior
  dash.draw('delta-resumen', el => {
    const g = filas(); if (!g) { el.textContent = '—'; return; }
    const v = g.get(NOW); if (!v || !v.length) { el.textContent = 'No hay una crecida en curso.'; return; }
    const ult = v[v.length-1], ant = v.find(d => d.x === ult.x - 7);
    const verbo = x => x >= 0 ? 'subió' : 'bajó';
    if (ult.m === null) { el.textContent = 'Faltan datos de la DMH en los últimos 7 días: no se puede calcular cuánto subió por día.'; return; }
    let t = `En los últimos 7 días (al ${dm(ult.f)}) ${verbo(ult.m)} en promedio ${cm(ult.m)} cm por día`;
    if (!ant || ant.m === null) t += '; de la semana anterior faltan datos.';
    else if ((ant.m >= 0) === (ult.m >= 0)) t += `; la semana anterior, ${cm(ant.m)}.`;
    else t += `; la semana anterior había ${ant.m >= 0 ? 'subido' : 'bajado'} ${cm(ant.m)}.`;
    el.textContent = t;
  });

  // Nota del pico de la crecida elegida (si queda fuera del eje, se dice)
  dash.draw('delta-pico', el => {
    const g = filas(), c = dash.data('crecidas');
    if (!comp || !g || c.status !== 'ok') { el.textContent = ''; return; }
    const v = g.get(comp); const e = v && c.data.find(d => d.fecha_cruce_4_5m === v[0].cruce);
    if (!e) { el.textContent = ''; return; }
    const dia = +e.dias_hasta_pico, fuera = !v.some(d => d.x === dia);
    el.textContent = `${comp}: pico de ${f2(+e.pico_m)} m el ${fd(e.fecha_pico)}, día ${dia} desde el cruce` + (fuera ? ' (fuera del gráfico, que llega hasta el día ' + v[v.length-1].x + ').' : '.');
  });

  dash.draw('delta', el => {
    const a = dash.data('delta'), c = dash.data('crecidas');
    el.querySelectorAll('svg,.tip,.err').forEach(n => n.remove());
    if (a.status === 'loading') { el.textContent = ''; return; }
    if (a.status === 'error') { el.textContent = ''; const p = document.createElement('p'); p.className = 'err'; p.textContent = 'No se pudo cargar el cambio diario.'; el.append(p); return; }
    const g = filas(); const act = g && g.get(NOW);
    if (!act || !act.length) { el.textContent = '—'; return; }
    el.textContent = '';
    const cmp = comp ? g.get(comp) : null;
    let pico = null;
    if (cmp && c.status === 'ok') { const e = c.data.find(d => d.fecha_cruce_4_5m === cmp[0].cruce);
      if (e) pico = cmp.find(d => d.x === +e.dias_hasta_pico && d.m !== null) || null; }
    const hoy = act[act.length-1].x;
    const xmax = cmp ? Math.max(hoy, Math.min(cmp[cmp.length-1].x, pico ? pico.x + 10 : cmp[cmp.length-1].x)) : hoy;
    const vis = cmp ? cmp.filter(d => d.x <= xmax) : [];
    const W = Math.max(300, el.clientWidth), H = W < 500 ? 380 : Math.max(320, Math.min(420, W*0.5));
    const m = {t:30, r:14, b:40, l:46};
    const x = d3.scaleBand().domain(d3.range(-30, xmax + 1)).range([m.l, W-m.r]).paddingInner(0.2);
    const xc = d => x(d) + x.bandwidth()/2;
    const vals = [0, ...act.map(d => d.d), ...act.map(d => d.m), ...vis.map(d => d.m)].filter(v => v !== null);
    const y = d3.scaleLinear().domain([Math.min(-5, d3.min(vals)), Math.max(10, d3.max(vals))]).nice().range([H-m.b, m.t]);
    const svg = d3.select(el).append('svg').attr('viewBox', `0 0 ${W} ${H}`).attr('height', H).attr('role', 'img')
      .attr('aria-label', 'Cambio diario del nivel en centímetros de la crecida actual, desde 30 días antes del cruce de 4,5 m, con el promedio de 7 días' + (comp ? ' y el promedio de 7 días de la crecida ' + comp : ''));
    const step = W < 500 ? 15 : 10;
    const ticks = d3.range(-30, xmax + 1).filter(d => d % step === 0);
    svg.append('g').attr('transform', `translate(0,${H-m.b})`).call(d3.axisBottom(x).tickValues(ticks).tickSize(4).tickFormat(d => d === 0 ? 'día 0' : d))
      .call(g => g.select('.domain').remove()).call(g => g.selectAll('line').attr('stroke', 'var(--cds-chart-axis)'));
    svg.append('g').attr('transform', `translate(${m.l},0)`).call(d3.axisLeft(y).ticks(6).tickSize(-(W-m.l-m.r)).tickFormat(d => d + ' cm'))
      .call(g => g.select('.domain').remove()).call(g => g.selectAll('line').attr('stroke', 'var(--cds-chart-grid)'));
    svg.append('text').attr('x', W-m.r).attr('y', H-4).attr('text-anchor', 'end').text('días desde que el río pasó los 4,5 m');
    // barras: azul si sube, gris si baja (los días sin dato quedan vacíos)
    svg.append('g').selectAll('rect').data(act.filter(d => d.d !== null)).join('rect')
      .attr('x', d => x(d.x)).attr('width', x.bandwidth())
      .attr('y', d => y(Math.max(0, d.d))).attr('height', d => Math.abs(y(d.d) - y(0)))
      .style('fill', d => d.d > 0 ? dash.colors[0] : 'var(--cds-chart-muted)');
    // línea del 0
    svg.append('line').attr('x1', m.l).attr('x2', W-m.r).attr('y1', y(0)).attr('y2', y(0)).attr('stroke', 'var(--color-fg)').attr('stroke-width', 1.2);
    svg.append('text').attr('x', m.l).attr('y', 14).style('fill', 'var(--color-fg-muted)').text(W < 500 ? 'Sobre el 0 sube; debajo, baja' : 'Sobre la línea del 0, el río sube; debajo, baja');
    const ln = d3.line().defined(d => d.m !== null).x(d => xc(d.x)).y(d => y(d.m));
    if (cmp) {
      const col = colorDe(comp);
      svg.append('path').attr('d', ln(vis)).attr('fill', 'none').style('stroke', col).attr('stroke-width', 1.8);
      const u = [...vis].reverse().find(d => d.m !== null);
      if (pico && pico.x <= xmax) {
        svg.append('circle').attr('cx', xc(pico.x)).attr('cy', y(pico.m)).attr('r', 5).style('fill', col).style('stroke', 'var(--color-bg)').attr('stroke-width', 2);
        svg.append('text').attr('x', xc(pico.x)).attr('y', y(pico.m) - 12).attr('text-anchor', xc(pico.x) > W - 70 ? 'end' : 'middle').style('fill', col).style('font-weight', 600).text('pico ' + comp);
      } else if (u) svg.append('text').attr('x', xc(u.x) - 4).attr('y', y(u.m) - 6).attr('text-anchor', 'end').style('fill', col).style('font-weight', 600).text(comp);
    }
    svg.append('path').attr('d', ln(act)).attr('fill', 'none').style('stroke', 'var(--color-fg)').attr('stroke-width', 2.5);
    // tooltip (mouse y toque)
    const tip = d3.select(el).append('div').attr('class', 'tip').style('display', 'none');
    const guia = svg.append('line').attr('y1', m.t).attr('y2', H-m.b).attr('stroke', 'var(--cds-chart-axis)').style('display', 'none');
    const mostrar = ev => {
      const [px] = d3.pointer(ev);
      const dx = Math.max(-30, Math.min(xmax, Math.round(-30 + (px - m.l) / x.step() - 0.5)));
      const p = act.find(d => d.x === dx), q = cmp && cmp.find(d => d.x === dx);
      if (!p && !q) return;
      guia.style('display', null).attr('x1', xc(dx)).attr('x2', xc(dx));
      tip.style('display', null).selectAll('*').remove();
      if (p) {
        tip.append('b').text(fd(p.f) + ' · día ' + dx);
        tip.append('div').text(p.d === null ? 'Cambio del día: sin dato' : `Cambio del día: ${p.d > 0 ? '+' : ''}${p.d} cm`);
        tip.append('div').text(p.m === null ? 'Promedio 7 días: sin dato' : `Promedio 7 días: ${p.m > 0 ? '+' : ''}${f1(p.m)} cm`);
        if (p.n !== null) tip.append('div').text('Nivel: ' + f2(p.n) + ' m');
      } else tip.append('b').text('Día ' + dx);
      if (q) tip.append('div').style('color', colorDe(comp)).text(`${comp} (${fd(q.f)}): ` + (q.m === null ? 'sin dato' : `${q.m > 0 ? '+' : ''}${f1(q.m)} cm/día`) + (pico && pico.x === dx ? ' · pico' : ''));
      const tw = tip.node().offsetWidth; let lx = xc(dx) + 12; if (lx + tw > W) lx = xc(dx) - tw - 12;
      tip.style('left', Math.max(0, lx) + 'px').style('top', m.t + 'px');
    };
    svg.append('rect').attr('x', m.l).attr('y', m.t).attr('width', W-m.l-m.r).attr('height', H-m.t-m.b).attr('fill', 'transparent')
      .style('touch-action', 'pan-y')
      .on('pointermove', mostrar).on('pointerdown', mostrar)
      // con el dedo, al levantarlo llega pointerleave: el dato queda a la vista hasta el próximo toque
      .on('pointerleave', ev => { if (ev.pointerType === 'touch') return; tip.style('display', 'none'); guia.style('display', 'none'); });
  });
})();
