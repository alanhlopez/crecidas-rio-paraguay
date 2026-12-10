dash.calc('corto_prob', {
  title: 'Probabilidad mostrada de estar sobre 5,5 m',
  description: 'Probabilidad del modelo experimental de estar sobre el nivel crítico al final de cada horizonte, acotada entre 5% y 95%.',
  inputs: ['corto_ind'],
  fn: (corto_ind) => corto_ind.map(r => { const p = +r.prob_sobre_5_5_pct;
    return {horizonte_dias: +r.horizonte_dias, prob_mostrada: Math.min(95, Math.max(5, p)), acotada: p >= 95 ? 'más de' : (p <= 5 ? 'menos de' : '')}; })
});
(function(){
  const {f2, TH} = window.RP;
  const fd = (s)=>{const [y,m,d]=s.split('-');return d+'/'+m+'/'+y;};
  const fdc = (s)=>{const [y,m,d]=s.split('-');return d+'/'+m;};
  window.__hz = window.__hz || 7;
  const NAMES = ['corto','corto-hoy','corto-bt','ct-ult','ct-fecha','ct-proy','ct-dif','ct-tend','ct-err','ct-errp','ct-prob','ct-probw'];
  document.querySelectorAll('#corto-hz .mmodo').forEach(b => b.addEventListener('click', () => {
    window.__hz = +b.dataset.h;
    document.querySelectorAll('#corto-hz .mmodo').forEach(o => { const on = +o.dataset.h === window.__hz; o.classList.toggle('on', on); o.setAttribute('aria-pressed', on ? 'true' : 'false'); });
    for (const n of NAMES) dash.draw(n);
  }));
  for (const n of ['sw-c1','sw-c4']) dash.draw(n, el => { el.style.color = dash.colors[0]; el.style.backgroundColor = n === 'sw-c4' ? dash.colors[0] : ''; });
  for (const n of ['sw-c2','sw-c3']) dash.draw(n, el => { el.style.background = dash.colors[0]; });

  const indRow = (id) => { const a = dash.data(id); if (a.status !== 'ok' || !Array.isArray(a.data)) return {a, r:null};
    return {a, r: a.data.find(d => +d.horizonte_dias === window.__hz) || null}; };
  const tile = (name, id, field, fmt) => dash.draw(name, el => {
    const {a, r} = indRow(id); el.dataset.where = 'horizonte_dias=' + window.__hz;
    if (a.status === 'loading') { el.textContent = '—'; return; }
    el.textContent = r && r[field] != null && r[field] !== '' ? fmt(r[field]) : '—';
  });
  tile('ct-ult', 'corto_ind', 'ultimo_nivel_m', v => f2(+v));
  tile('ct-proy', 'corto_ind', 'nivel_proyectado_m', v => f2(+v));
  tile('ct-dif', 'corto_ind', 'diferencia_m', v => (+v > 0 ? '+' : '') + f2(+v));
  tile('ct-tend', 'corto_ind', 'tendencia', v => String(v).charAt(0).toUpperCase() + String(v).slice(1));
  tile('ct-err', 'corto_ind', 'error_medio_m', v => f2(+v));
  tile('ct-errp', 'corto_ind', 'error_persistencia_m', v => f2(+v));
  tile('ct-prob', 'corto_prob', 'prob_mostrada', v => window.RP.f0(+v));
  dash.draw('ct-probw', el => { const {r} = indRow('corto_prob'); el.textContent = r && r.acotada ? r.acotada : ''; });
  dash.draw('ct-fecha', el => { const {r} = indRow('corto_ind'); el.textContent = r ? fdc(r.fecha_final) : '—'; });

  // Mismo gráfico para la proyección publicada (congelada, dataset 'corto') y la del registro diario ('corto_hoy').
  const dibujarProy = (el, id) => {
    const a = dash.data(id);
    el.querySelectorAll('svg,.tip,.err').forEach(n=>n.remove());
    if (a.status === 'loading') { el.textContent=''; return; }
    if (a.status === 'error') { el.textContent=''; const p=document.createElement('p'); p.className='err'; p.textContent='No se pudo cargar la proyección experimental.'; el.append(p); return; }
    const R = Array.isArray(a.data) ? a.data : (a.data && a.data.rows) || [];
    if (a.status !== 'ok' || !R.length) { el.textContent='—'; return; }
    el.textContent='';
    const hz = window.__hz, num = v => (v===null || v===undefined || v==='') ? null : +v;
    const rows = R.map(d=>({t:new Date(d.fecha+'T00:00:00Z'), f:d.fecha, dia:+d.dia, o:num(d.observado), p:num(d.prediccion), p05:num(d.p05), p20:num(d.p20), p80:num(d.p80), p95:num(d.p95)}))
      .filter(d => d.dia >= -60 && d.dia <= hz);
    const obs = rows.filter(d=>d.o!==null), fut = rows.filter(d=>d.dia>=0 && d.p!==null);
    const W = Math.max(300, el.clientWidth), H = Math.max(320, Math.min(440, W*0.52));
    const m = {t:16, r:70, b:30, l:40};
    const x = d3.scaleUtc().domain(d3.extent(rows, d=>d.t)).range([m.l, W-m.r]);
    const lo = Math.min(d3.min(obs,d=>d.o), d3.min(fut,d=>d.p05)), hi = Math.max(TH.cr+0.3, d3.max(fut,d=>d.p95), d3.max(obs,d=>d.o));
    const y = d3.scaleLinear().domain([Math.floor(lo), Math.ceil(hi+0.2)]).range([H-m.b, m.t]);
    const svg = d3.select(el).append('svg').attr('viewBox',`0 0 ${W} ${H}`).attr('height',H).attr('role','img')
      .attr('aria-label','Nivel del río registrado en los últimos 60 días y proyección experimental del modelo con su franja de error hasta '+hz+' días');
    svg.append('g').attr('transform',`translate(0,${H-m.b})`).call(d3.axisBottom(x).ticks(W<500?4:7).tickFormat(d3.utcFormat('%d/%m'))).call(g=>g.select('.domain').attr('stroke','var(--cds-chart-axis)'));
    svg.append('g').attr('transform',`translate(${m.l},0)`).call(d3.axisLeft(y).ticks(7).tickSize(-(W-m.l-m.r)).tickFormat(d=>d+' m')).call(g=>g.select('.domain').remove()).call(g=>g.selectAll('line').attr('stroke','var(--cds-chart-grid)'));
    [[TH.am,'alerta amarilla'],[TH.cr,'crítico'],[TH.ev,'evacuación']].filter(([v])=>v>=y.domain()[0] && v<=y.domain()[1]).forEach(([v,l])=>{
      svg.append('line').attr('x1',m.l).attr('x2',W-m.r).attr('y1',y(v)).attr('y2',y(v)).attr('stroke','var(--cds-chart-reference)').attr('stroke-dasharray','4 4');
      svg.append('text').attr('x',m.l+4).attr('y',y(v)-4).text(l+' '+f2(v)+' m'); });
    const c0 = dash.colors[0];
    svg.append('path').attr('d', d3.area().x(d=>x(d.t)).y0(d=>y(d.p05)).y1(d=>y(d.p95))(fut)).style('fill',c0).attr('opacity',0.18);
    svg.append('path').attr('d', d3.area().x(d=>x(d.t)).y0(d=>y(d.p20)).y1(d=>y(d.p80))(fut)).style('fill',c0).attr('opacity',0.4);
    svg.append('path').attr('d', d3.line().x(d=>x(d.t)).y(d=>y(d.p))(fut)).attr('fill','none').style('stroke',c0).attr('stroke-width',2.5).attr('stroke-dasharray','7 5');
    svg.append('path').attr('d', d3.line().defined(d=>d.o!==null).x(d=>x(d.t)).y(d=>y(d.o))(rows)).attr('fill','none').style('stroke','var(--color-warn)').attr('stroke-width',3);
    const em = rows.find(d=>d.dia===0) || obs[obs.length-1], hoy = obs[obs.length-1];
    svg.append('line').attr('x1',x(em.t)).attr('x2',x(em.t)).attr('y1',m.t).attr('y2',H-m.b).style('stroke','var(--color-fg-muted)').attr('stroke-dasharray','2 3');
    svg.append('text').attr('x',x(em.t)-4).attr('y',m.t+10).attr('text-anchor','end').text('proyección emitida el '+fdc(em.f)+' ('+f2(em.o)+' m)');
    svg.append('circle').attr('cx',x(hoy.t)).attr('cy',y(hoy.o)).attr('r',4).style('fill','var(--color-warn)');
    if (hoy.dia > 0) { const pr = rows.find(d=>d.dia===hoy.dia);
      svg.append('text').attr('x',x(hoy.t)-8).attr('y',y(hoy.o)-10).attr('text-anchor','end').style('fill','var(--color-warn)').style('font-weight','600')
        .text('real '+fdc(hoy.f)+': '+f2(hoy.o)+' m'+(pr && pr.p!=null ? ' · proyectado '+f2(pr.p)+' m' : '')); }
    const fin = fut[fut.length-1];
    svg.append('circle').attr('cx',x(fin.t)).attr('cy',y(fin.p)).attr('r',4).style('fill',c0);
    svg.append('text').attr('x',x(fin.t)+6).attr('y',y(fin.p)+4).style('fill','var(--color-fg)').style('font-weight','600').text(f2(fin.p)+' m');
    svg.append('text').attr('x',x(fin.t)+6).attr('y',y(fin.p)+18).text(fdc(fin.f));
    const tip = d3.select(el).append('div').attr('class','tip').style('display','none');
    const rule = svg.append('line').attr('y1',m.t).attr('y2',H-m.b).style('stroke','var(--color-fg-muted)').style('display','none');
    const bis = d3.bisector(d=>d.t).center;
    svg.append('rect').attr('x',m.l).attr('y',m.t).attr('width',W-m.l-m.r).attr('height',H-m.t-m.b).attr('fill','transparent')
      .on('pointermove', ev => {
        const [px] = d3.pointer(ev); const r = rows[bis(rows, x.invert(px))]; if (!r) return;
        rule.style('display',null).attr('x1',x(r.t)).attr('x2',x(r.t));
        tip.style('display',null).selectAll('*').remove();
        tip.append('b').text(fd(r.f));
        if (r.o!==null) tip.append('div').text('Registrado: '+f2(r.o)+' m');
        if (r.dia>0) { tip.append('div').text('Proyección: '+f2(r.p)+' m'); tip.append('div').text('Rango central: '+f2(r.p20)+' a '+f2(r.p80)+' m'); tip.append('div').text('Rango amplio: '+f2(r.p05)+' a '+f2(r.p95)+' m');
          if (r.o!==null) tip.append('div').text('Real menos proyectado: '+(r.o-r.p>0?'+':'')+f2(r.o-r.p)+' m'); }
        const tw = tip.node().offsetWidth; let lx = x(r.t)+12; if (lx+tw > W) lx = x(r.t)-tw-12;
        tip.style('left', Math.max(0,lx)+'px').style('top', m.t+'px');
      })
      .on('pointerleave', () => { tip.style('display','none'); rule.style('display','none'); });
  };
  dash.draw('corto', el => dibujarProy(el, 'corto'));
  dash.draw('corto-hoy', el => dibujarProy(el, 'corto_hoy'));

  dash.draw('corto-bt', el => {
    const a = dash.data('corto_bt');
    el.querySelectorAll('svg,.tip,.err').forEach(n=>n.remove());
    if (a.status === 'loading') { el.textContent=''; return; }
    if (a.status !== 'ok' || !a.data.length) { el.textContent='—'; return; }
    el.textContent='';
    const hz = window.__hz;
    const rows = a.data.filter(d=>+d.horizonte_dias===hz).map(d=>({t:new Date(d.fecha_objetivo+'T00:00:00Z'), f:d.fecha_objetivo, r:+d.nivel_real_m, p:+d.prediccion_m})).sort((p,q)=>p.t-q.t);
    const W = Math.max(300, el.clientWidth), H = 280, m = {t:12, r:14, b:28, l:40};
    const x = d3.scaleUtc().domain(d3.extent(rows,d=>d.t)).range([m.l, W-m.r]);
    const y = d3.scaleLinear().domain([Math.floor(d3.min(rows,d=>Math.min(d.r,d.p))), Math.ceil(d3.max(rows,d=>Math.max(d.r,d.p)))]).range([H-m.b, m.t]);
    const svg = d3.select(el).append('svg').attr('viewBox',`0 0 ${W} ${H}`).attr('height',H).attr('role','img')
      .attr('aria-label','Nivel real del río desde 2019 y lo que el modelo experimental predijo con '+hz+' días de anticipación');
    svg.append('g').attr('transform',`translate(0,${H-m.b})`).call(d3.axisBottom(x).ticks(W<500?4:8)).call(g=>g.select('.domain').attr('stroke','var(--cds-chart-axis)'));
    svg.append('g').attr('transform',`translate(${m.l},0)`).call(d3.axisLeft(y).ticks(6).tickSize(-(W-m.l-m.r)).tickFormat(d=>d+' m')).call(g=>g.select('.domain').remove()).call(g=>g.selectAll('line').attr('stroke','var(--cds-chart-grid)'));
    [[TH.am,'alerta amarilla'],[TH.cr,'crítico']].filter(([v])=>v<=y.domain()[1]).forEach(([v,l])=>{
      svg.append('line').attr('x1',m.l).attr('x2',W-m.r).attr('y1',y(v)).attr('y2',y(v)).attr('stroke','var(--cds-chart-reference)').attr('stroke-dasharray','4 4');
      svg.append('text').attr('x',W-m.r).attr('y',y(v)-4).attr('text-anchor','end').text(l+' '+f2(v)+' m'); });
    const gap = (p,q) => (q.t-p.t) > 2*864e5;
    const mk = (k) => { const ln = d3.line().defined((d,i,arr)=> i===0 || !gap(arr[i-1],d)).x(d=>x(d.t)).y(d=>y(d[k])); return ln(rows); };
    svg.append('path').attr('d', mk('p')).attr('fill','none').style('stroke',dash.colors[0]).attr('stroke-width',1.6).attr('opacity',0.9);
    svg.append('path').attr('d', mk('r')).attr('fill','none').style('stroke','var(--color-fg)').attr('stroke-width',1.6);
    const tip = d3.select(el).append('div').attr('class','tip').style('display','none');
    const rule = svg.append('line').attr('y1',m.t).attr('y2',H-m.b).style('stroke','var(--color-fg-muted)').style('display','none');
    const bis = d3.bisector(d=>d.t).center;
    svg.append('rect').attr('x',m.l).attr('y',m.t).attr('width',W-m.l-m.r).attr('height',H-m.t-m.b).attr('fill','transparent')
      .on('pointermove', ev => {
        const [px] = d3.pointer(ev); const r = rows[bis(rows, x.invert(px))]; if (!r) return;
        rule.style('display',null).attr('x1',x(r.t)).attr('x2',x(r.t));
        tip.style('display',null).selectAll('*').remove();
        tip.append('b').text(fd(r.f)); tip.append('div').text('Real: '+f2(r.r)+' m'); tip.append('div').text('Predicho '+hz+' días antes: '+f2(r.p)+' m'); tip.append('div').text('Diferencia: '+(r.p-r.r>0?'+':'')+f2(r.p-r.r)+' m');
        const tw = tip.node().offsetWidth; let lx = x(r.t)+12; if (lx+tw > W) lx = x(r.t)-tw-12;
        tip.style('left', Math.max(0,lx)+'px').style('top', m.t+'px');
      })
      .on('pointerleave', () => { tip.style('display','none'); rule.style('display','none'); });
  });

  dash.draw('corto-met-tb', tb => {
    const a = dash.data('corto_met');
    if (a.status !== 'ok') { tb.replaceChildren(); return; }
    const nom = {persistencia:'Se queda igual', climatologia:'Climatología', ridge:'Regresión lineal (ridge)', lightgbm:'LightGBM', lgbm_asuncion:'LightGBM solo Asunción (versión 1)', lgbm_aguas_arriba:'LightGBM + aguas arriba (elegido)', lgbm_aguas_arriba_oni:'LightGBM + aguas arriba + El Niño'};
    tb.replaceChildren(...a.data.map(r => {
      const tr = document.createElement('tr'); if (r.modelo === 'lgbm_aguas_arriba') tr.style.fontWeight = '600';
      for (const c of [r.regimen, r.horizonte_dias, nom[r.modelo] || r.modelo, f2(+r.mae_m), f2(+r.rmse_m), f2(+r.bias_m), window.RP.f0(+r.n)]) { const td = document.createElement('td'); td.textContent = c; tr.append(td); }
      return tr; }));
  });
})();
