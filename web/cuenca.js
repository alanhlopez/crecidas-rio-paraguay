(function(){
  const {f2, f0} = window.RP;
  const fdc = (s)=>{const [y,m,d]=s.split('-');return d+'/'+m;};
  const pctColor = p => p >= 75 ? '#d9580f' : (p <= 25 ? '#4a7fb5' : 'var(--cds-chart-muted)');
  const one = (el, code, field, fmt) => {
    const a = dash.data('cuenca'); if (a.status === 'loading') { el.textContent = '—'; return; }
    el.classList.remove('dash-skeleton'); const r = a.status === 'ok' ? a.data.find(d => String(d.codigo) === code) : null;
    el.textContent = r && r[field] !== '' && r[field] != null ? fmt(r[field]) : '—';
  };
  dash.draw('cu-mir', el => one(el, '66910000', 'nivel_hoy_m', v => f2(+v)));
  dash.draw('cu-mir-p', el => one(el, '66910000', 'percentil', v => f0(+v)));
  dash.draw('cu-pm-p', el => one(el, '67100000', 'percentil', v => f0(+v)));
  dash.draw('cu-cac-p', el => one(el, '66070004', 'percentil', v => f0(+v)));
  dash.draw('cu-con', el => one(el, '67400000', 'nivel_hoy_m', v => f2(+v)));
  dash.draw('cu-cor', el => one(el, '68100000', 'nivel_hoy_m', v => f2(+v)));
  dash.draw('cu-cor-p', el => one(el, '68100000', 'percentil', v => f0(+v)));

  dash.draw('cuenca-pct', el => {
    const a = dash.data('cuenca');
    el.querySelectorAll('svg,.tip,.err').forEach(n=>n.remove());
    if (a.status === 'loading') { el.textContent=''; return; }
    if (a.status !== 'ok' || !a.data.length) { el.textContent='—'; return; }
    el.textContent='';
    const rows = a.data.map(d => ({...d, orden:+d.orden, p: d.escala_nota ? null : +d.percentil})).sort((x,y)=>x.orden-y.orden);
    const W = Math.max(300, el.clientWidth), narrow = W < 560;
    const zones = [...new Set(rows.map(r=>r.zona))];
    const rowH = narrow ? 46 : 30, zoneH = 22, m = {t:24, r:16, b:28, l: narrow ? 118 : 160};
    let y = m.t; const pos = [];
    for (const z of zones) { pos.push({zona:z, y}); y += zoneH; for (const r of rows.filter(r=>r.zona===z)) { r.y = y + rowH/2; y += rowH; } }
    const H = y + m.b;
    const x = d3.scaleLinear().domain([0,100]).range([m.l, W-m.r]);
    const svg = d3.select(el).append('svg').attr('viewBox',`0 0 ${W} ${H}`).attr('height',H).attr('role','img')
      .attr('aria-label','Percentil del nivel de las últimas dos semanas en cada estación de la cuenca, de la cabecera a Asunción');
    svg.append('rect').attr('x',x(25)).attr('width',x(75)-x(25)).attr('y',m.t).attr('height',H-m.t-m.b).style('fill','var(--cds-chart-grid)').attr('opacity',0.7);
    svg.append('line').attr('x1',x(50)).attr('x2',x(50)).attr('y1',m.t).attr('y2',H-m.b).style('stroke','var(--cds-chart-reference)').attr('stroke-dasharray','3 3');
    svg.append('g').attr('transform',`translate(0,${H-m.b})`).call(d3.axisBottom(x).tickValues([0,25,50,75,100]).tickFormat(d => d===0?'más bajo':d===100?'más alto':d===50?'típico':'')).call(g=>g.select('.domain').attr('stroke','var(--cds-chart-axis)'));
    svg.append('text').attr('x', narrow ? 4 : m.l).attr('y',14).text(narrow ? 'comparado con las mismas fechas de otros años' : 'comparado con el mismo período de cada año');
    for (const z of pos) svg.append('text').attr('x',4).attr('y',z.y+15).style('font-weight','600').style('fill','var(--color-fg)').text(z.zona);
    const g = svg.append('g').selectAll('g').data(rows).join('g');
    g.append('text').attr('x',12).attr('y',d=>d.y+4).text(d=>d.estacion);
    g.append('line').attr('x1',x(0)).attr('x2',x(100)).attr('y1',d=>d.y).attr('y2',d=>d.y).style('stroke','var(--cds-chart-grid)');
    // series con cambio de escala: sin punto, con el aviso en su fila
    const nc = g.filter(d => d.p === null);
    nc.append('text').attr('x', x(0)+4).attr('y', d=>d.y+4).style('fill','var(--color-fg-muted)').style('font-style','italic')
      .text(narrow ? 'cambio de escala: sin percentil' : 'cambio de escala en la serie: percentil no comparable');
    const g2 = g.filter(d => d.p !== null);
    g2.append('circle').attr('cx',d=>x(d.p)).attr('cy',d=>d.y).attr('r',7).style('fill',d=>pctColor(d.p)).style('stroke','#fff').attr('stroke-width',1.5);
    // El punto se ubica con el promedio de 14 días; la etiqueta dice también el último dato, para que no se confundan
    const ultimo = d3.max(rows, r => String(r.ultimo_dato));
    const cuando = d => String(d.ultimo_dato) === ultimo ? 'hoy' : 'al ' + fdc(String(d.ultimo_dato));   // las de la ANA llegan con 1 día de atraso
    const halo = t => t.style('paint-order','stroke').style('stroke','var(--color-panel)').style('stroke-width',4).style('stroke-linejoin','round');
    if (!narrow) g2.append('text').attr('x',d => d.p > 70 ? x(d.p)-12 : x(d.p)+12).attr('y',d=>d.y+4).attr('text-anchor',d => d.p > 70 ? 'end' : 'start').call(halo)
      .text(d => f2(+d.nivel_hoy_m)+' m '+cuando(d)+' · promedio 14 días '+f2(+d.promedio_14d_m)+' m (típico '+f2(+d.mediana_historica_m)+' m)');
    // en el celular no entra al lado del punto: va en una línea chica debajo de cada estación
    if (narrow) g.append('text').attr('x',12).attr('y',d=>d.y+20).style('font-size','11px').style('fill','var(--color-fg-muted)').call(halo)
      .text(d => (cuando(d) === 'hoy' ? 'hoy ' : cuando(d) + ': ')+f2(+d.nivel_hoy_m)+' m' + (d.p === null ? '' : ' · prom. 14 días '+f2(+d.promedio_14d_m)+' m · típico '+f2(+d.mediana_historica_m)+' m'));
    if (!narrow) nc.append('text').attr('x', x(100)).attr('y', d=>d.y+4).attr('text-anchor','end').style('fill','var(--color-fg-muted)').call(halo)
      .text(d => f2(+d.nivel_hoy_m)+' m '+cuando(d));
    const tip = d3.select(el).append('div').attr('class','tip').style('display','none');
    g.on('pointerenter', (ev, d) => { tip.style('display',null).selectAll('*').remove(); tip.append('b').text(d.estacion + ' · río ' + d.rio);
        tip.append('div').text('Últimas 2 semanas: '+f2(+d.promedio_14d_m)+' m (hoy '+f2(+d.nivel_hoy_m)+' m)');
        if (d.p === null) { tip.append('div').text('Cambio de escala en la serie: ' + d.escala_nota + '. Hasta resolverlo no se compara con otros años.');
          const tw = tip.node().offsetWidth; tip.style('left', Math.max(0, Math.min(W-tw, x(0)))+'px').style('top', Math.max(0,d.y-40)+'px'); return; }
        tip.append('div').text('Típico para esta época: '+f2(+d.mediana_historica_m)+' m');
        tip.append('div').text('Más alto que el '+f0(d.p)+'% de '+d.anios+' años'); if (d.cambio_14d_m !== '' && d.cambio_14d_m != null) tip.append('div').text('Cambio en 14 días: '+(+d.cambio_14d_m>0?'+':'')+f2(+d.cambio_14d_m)+' m');
        const tw = tip.node().offsetWidth; let lx = x(d.p)+14; if (lx+tw > W) lx = x(d.p)-tw-14; tip.style('left', Math.max(0,lx)+'px').style('top', Math.max(0,d.y-40)+'px'); })
     .on('pointerleave', () => tip.style('display','none'));
  });

  dash.draw('cuenca-sm', el => {
    const a = dash.data('cuenca_series'), e = dash.data('cuenca');
    if (a.status === 'loading' || e.status === 'loading') { el.replaceChildren(); return; }
    if (a.status !== 'ok' || e.status !== 'ok') { el.textContent = '—'; return; }
    const meta = new Map(e.data.map(d => [String(d.codigo), d]));
    const byCode = d3.group(a.data, d => String(d.codigo));
    const order = [...meta.values()].sort((p,q)=>+p.orden - +q.orden).map(d=>String(d.codigo));
    el.replaceChildren();
    for (const code of order) {
      const rows = (byCode.get(code)||[]).map(d => ({t:new Date(d.fecha+'T00:00:00Z'), f:d.fecha, v: d.nivel_m===''||d.nivel_m==null?null:+d.nivel_m, rec: String(d.reconstruido)==='1', lo:+d.p10_m, md: d.mediana_m===''||d.mediana_m==null?null:+d.mediana_m, hi:+d.p90_m}));
      if (!rows.length) continue; const info = meta.get(code);
      const card = document.createElement('div'); card.className = 'cuenca-card';
      const h = document.createElement('h4'); h.textContent = info.estacion; const z = document.createElement('div'); z.className = 'cz';
      const ult = String(info.ultimo_dato), hoyPy = new Date(Date.now() - 3*3600e3).toISOString().slice(0,10);
      z.textContent = 'río ' + info.rio + ' · ' + (ult >= hoyPy ? 'hoy ' : 'al ' + ult.slice(8,10) + '/' + ult.slice(5,7) + ': ') + f2(+info.nivel_hoy_m) + ' m'; card.append(h, z); el.append(card);
      const W = Math.max(180, card.clientWidth - 20), H = 110, m = {t:6, r:4, b:16, l:28};
      const x = d3.scaleUtc().domain(d3.extent(rows, d=>d.t)).range([m.l, W-m.r]);
      const vals = rows.flatMap(d => (info.escala_nota ? [d.v] : [d.lo, d.hi, d.v]).filter(v => v!=null && !isNaN(v)));
      const y = d3.scaleLinear().domain(d3.extent(vals)).nice(4).range([H-m.b, m.t]);
      const svg = d3.select(card).append('svg').attr('viewBox',`0 0 ${W} ${H}`).attr('height',H).attr('role','img').attr('aria-label','Nivel de '+info.estacion+' en los últimos 150 días frente a la franja normal');
      svg.append('g').attr('transform',`translate(${m.l},0)`).call(d3.axisLeft(y).ticks(3).tickSize(-(W-m.l-m.r)).tickFormat(d=>d)).call(g=>g.select('.domain').remove()).call(g=>g.selectAll('line').attr('stroke','var(--cds-chart-grid)')).call(g=>g.selectAll('text').style('font-size','10px'));
      svg.append('g').attr('transform',`translate(0,${H-m.b})`).call(d3.axisBottom(x).ticks(3).tickFormat(d3.utcFormat('%b'))).call(g=>g.select('.domain').attr('stroke','var(--cds-chart-axis)')).call(g=>g.selectAll('text').style('font-size','10px'));
      const sinFranja = !!info.escala_nota;   // cambio de escala: la franja mezclaría escalas distintas
      if (!sinFranja) {
        svg.append('path').attr('d', d3.area().x(d=>x(d.t)).y0(d=>y(d.lo)).y1(d=>y(d.hi))(rows)).style('fill','var(--cds-chart-muted)').attr('opacity',0.25);
        svg.append('path').attr('d', d3.line().x(d=>x(d.t)).y(d=>y(d.md))(rows)).attr('fill','none').style('stroke','var(--cds-chart-reference)').attr('stroke-dasharray','3 3');
      } else { const n = document.createElement('div'); n.className = 'cz'; n.style.fontStyle = 'italic'; n.textContent = 'Cambio de escala en la serie: sin franja de otros años'; card.insertBefore(n, card.querySelector('svg')); }
      // días reconstruidos (Corrientes sin dato oficial): punteados; el tramo une con los días vecinos
      const recCerca = (d,i) => d.rec || (rows[i-1] && rows[i-1].rec) || (rows[i+1] && rows[i+1].rec);
      svg.append('path').attr('d', d3.line().defined(d=>d.v!=null && !d.rec).x(d=>x(d.t)).y(d=>y(d.v))(rows)).attr('fill','none').style('stroke', (info.escala_nota ? 'var(--cds-chart-muted)' : pctColor(+info.percentil))).attr('stroke-width',2);
      if (rows.some(d=>d.rec)) svg.append('path').attr('d', d3.line().defined((d,i)=>d.v!=null && recCerca(d,i)).x(d=>x(d.t)).y(d=>y(d.v))(rows)).attr('fill','none').style('stroke', (info.escala_nota ? 'var(--cds-chart-muted)' : pctColor(+info.percentil))).attr('stroke-width',1.5).attr('stroke-dasharray','2 3').attr('opacity',0.7);
      const tip = d3.select(card).append('div').attr('class','tip').style('display','none'); const bis = d3.bisector(d=>d.t).center;
      svg.append('rect').attr('x',m.l).attr('y',m.t).attr('width',W-m.l-m.r).attr('height',H-m.t-m.b).attr('fill','transparent')
        .on('pointermove', ev => { const [px] = d3.pointer(ev); const r = rows[bis(rows, x.invert(px))]; if (!r) return;
          tip.style('display',null).selectAll('*').remove(); tip.append('b').text(fdc(r.f)); tip.append('div').text('Este año: '+(r.v==null?'sin dato':f2(r.v)+' m'+(r.rec?' (reconstruido)':''))); if (r.md !== null) tip.append('div').text('Típico: '+f2(r.md)+' m');
          const tw = tip.node().offsetWidth; let lx = x(r.t)+18; if (lx+tw > W) lx = x(r.t)-tw; tip.style('left', Math.max(0,lx)+'px').style('top','20px'); })
        .on('pointerleave', () => tip.style('display','none'));
    }
  });
})();
