(function(){
  const {f2,TH,NOW} = window.RP;
  const fd = (s)=>{const [y,m,d]=s.split('-');return d+'/'+m+'/'+y;};

  dash.draw('sel-crecida', sel => {
    const a = dash.data('tray');
    const names = a.status==='ok' ? Array.from(new Set(a.data.map(d=>d.crecida))).filter(n=>n!==NOW) : [];
    sel.replaceChildren(new Option('Ninguna', ''), ...names.map(n => new Option(n, n)));
    sel.value = window.__rpSel || '';
    sel.onchange = () => { window.__rpSel = sel.value; dash.draw('tray'); };
  });

  const legItems = (el, flag) => {
    const a = dash.data('tray');
    if (a.status !== 'ok') { el.replaceChildren(); return; }
    const names = Array.from(new Set(a.data.filter(d=>d.el_nino===flag && d.crecida!==NOW).map(d=>d.crecida)));
    el.replaceChildren(...names.map(k => {
      const s = document.createElement('span'); const i = document.createElement('i'); i.className='sw';
      if (window.RP.HL.includes(k)) { i.style.background = window.RP.hlColor(k); i.style.opacity = '0.5'; }
      else if (flag==='no') { i.style.background = 'repeating-linear-gradient(90deg,var(--cds-chart-muted) 0 4px,transparent 4px 7px)'; i.style.opacity = '0.3'; }
      else { i.style.background = 'var(--cds-chart-muted)'; i.style.opacity = '0.35'; }
      s.append(i, document.createTextNode(k)); return s; }));
  };
  document.querySelectorAll('#btn-otras').forEach(b => b.addEventListener('click', () => {
    window.__rpHideOthers = !(window.__rpHideOthers === true);
    const on = !window.__rpHideOthers; b.classList.toggle('on', on); b.setAttribute('aria-pressed', on ? 'true' : 'false');
    dash.draw('tray');
  }));
  dash.draw('leg-nino', el => legItems(el, 'sí'));
  dash.draw('leg-sin', el => legItems(el, 'no'));

  dash.draw('tray', el => {
    const a = dash.data('tray');
    el.querySelectorAll('svg,.tip,.err').forEach(n=>n.remove());
    if (a.status === 'loading') { el.textContent = ''; return; }
    if (a.status === 'error') { el.textContent=''; const p=document.createElement('p'); p.className='err'; p.textContent='No se pudieron cargar las trayectorias.'; el.append(p); return; }
    if (a.status !== 'ok') { el.textContent = '—'; return; }
    el.textContent = '';
    const rows = a.data.map(d => ({c:d.crecida, x:+d.dia, y:+d.nivel_m, f:d.fecha, n:d.el_nino}));
    const groups = d3.group(rows, d=>d.c);
    const noNino = new Set(rows.filter(d=>d.n==='no').map(d=>d.c));
    const W = Math.max(300, el.clientWidth), H = Math.max(340, Math.min(460, W*0.55));
    const m = {t:14, r:16, b:34, l:40};
    const x = d3.scaleLinear().domain([-30,460]).range([m.l, W-m.r]);
    const y = d3.scaleLinear().domain([Math.min(0,d3.min(rows,d=>d.y)), 9.5]).nice().range([H-m.b, m.t]);
    const svg = d3.select(el).append('svg').attr('viewBox',`0 0 ${W} ${H}`).attr('height',H).attr('role','img')
      .attr('aria-label','Nivel del río en cada crecida desde 30 días antes hasta 460 días después de cruzar 4,5 m, con la crecida actual y las de 1905, 1919, 1982-83, 1988, 1992, 2015-16 y 2019 resaltadas');
    svg.append('g').attr('transform',`translate(0,${H-m.b})`).call(d3.axisBottom(x).ticks(W<500?5:9).tickFormat(d=>d===0?'día 0':d)).call(g=>g.select('.domain').attr('stroke','var(--cds-chart-axis)')).call(g=>g.selectAll('line').attr('stroke','var(--cds-chart-axis)'));
    svg.append('g').attr('transform',`translate(${m.l},0)`).call(d3.axisLeft(y).ticks(8).tickSize(-(W-m.l-m.r)).tickFormat(d=>d+' m'))
      .call(g=>g.select('.domain').remove()).call(g=>g.selectAll('line').attr('stroke','var(--cds-chart-grid)'));
    svg.append('text').attr('x',W-m.r).attr('y',H-4).attr('text-anchor','end').text('días desde el cruce de 4,5 m');
    const ths = [[TH.am,'alerta amarilla'],[TH.cr,'crítico'],[TH.ev,'evacuación']];
    const tg = svg.append('g');
    ths.forEach(([v,l])=>{ tg.append('line').attr('x1',m.l).attr('x2',W-m.r).attr('y1',y(v)).attr('y2',y(v)).attr('stroke','var(--cds-chart-reference)').attr('stroke-dasharray','4 4');
      tg.append('text').attr('x',m.l+4).attr('y',y(v)-4).text(l+' '+f2(v)+' m'); });
    const sel = window.__rpSel || '';
    const line = d3.line().x(d=>x(d.x)).y(d=>y(d.y));
    const HL = window.RP.HL, hc = window.RP.hlColor, isHL = k => HL.includes(k);
    const rank = k => k===NOW ? 3 : k===sel ? 2 : isHL(k) ? 1 : 0;
    const strokeOf = k => k===NOW ? 'var(--color-warn)' : k===sel ? 'var(--cds-chart-status-critical)' : isHL(k) ? hc(k) : 'var(--cds-chart-muted)';
    const widthOf = k => k===NOW ? 3.5 : k===sel ? 2.5 : isHL(k) ? 2.2 : noNino.has(k) ? 1 : 1.4;
    const opOf = k => k===NOW||k===sel ? 1 : isHL(k) ? 0.4 : noNino.has(k) ? 0.07 : 0.18;
    const hideO = window.__rpHideOthers === true;
    const shown = k => !hideO || k===NOW || k===sel || isHL(k);
    const order = Array.from(groups.keys()).filter(shown).sort((p,q)=> rank(p)-rank(q));
    const paths = svg.append('g').selectAll('path').data(order).join('path')
      .attr('d', k=>line(groups.get(k))).attr('fill','none')
      .style('stroke', strokeOf).attr('stroke-width', widthOf).attr('opacity', opOf)
      .attr('stroke-dasharray', k => noNino.has(k) && k!==sel ? '4 3' : null);
    const labelKeys = new Set([NOW, sel, ...HL].filter(Boolean));
    const lab = svg.append('g'); const kept = [];
    const hit = (a,b) => !(a.x+a.width+3 < b.x || b.x+b.width+3 < a.x || a.y+a.height < b.y || b.y+b.height < a.y);
    tg.selectAll('text').each(function(){ kept.push(this.getBBox()); });
    for (const k of labelKeys) { const v = groups.get(k); if(!v) continue; const pk = v.reduce((a,b)=>b.y>a.y?b:a);
      const t = lab.append('text').attr('x',x(pk.x)).attr('y',y(pk.y)-6).attr('text-anchor', x(pk.x)>W-60?'end':(x(pk.x)<m.l+40?'start':'middle'))
        .style('fill', k===NOW?'var(--color-warn)': isHL(k) ? hc(k) : 'var(--cds-text-secondary)').style('font-weight', k===NOW||isHL(k)?'600':'400').text(k);
      let bb = t.node().getBBox();
      if (kept.some(o=>hit(o,bb))) { t.attr('y', y(pk.y)+14); bb = t.node().getBBox(); }
      if (kept.some(o=>hit(o,bb))) { t.remove(); continue; }
      kept.push(bb); }
    const tip = d3.select(el).append('div').attr('class','tip').style('display','none');
    const dot = svg.append('circle').attr('r',4).style('fill','var(--color-fg)').style('display','none');
    svg.append('rect').attr('x',m.l).attr('y',m.t).attr('width',W-m.l-m.r).attr('height',H-m.t-m.b).attr('fill','transparent')
      .on('pointermove', ev => {
        const [px,py] = d3.pointer(ev); const dx = Math.round(x.invert(px));
        let best=null, bd=1e9;
        for (const [k,v] of groups){ if (!shown(k)) continue; const p=v.find(d=>d.x===dx); if(p){const dd=Math.abs(y(p.y)-py); if(dd<bd){bd=dd;best=p;}} }
        if(!best) return;
        paths.attr('opacity', k=> k===best.c||k===NOW||k===sel?1: isHL(k)?0.25:0.06).attr('stroke-width', k=> k===best.c? 3 : widthOf(k));
        dot.style('display',null).attr('cx',x(best.x)).attr('cy',y(best.y));
        tip.style('display',null).selectAll('*').remove();
        tip.append('b').text(best.c); tip.append('div').text(fd(best.f)+' · día '+best.x); tip.append('div').text('Nivel: '+f2(best.y)+' m'); tip.append('div').text(best.n==='sí' ? 'Con El Niño' : 'Sin El Niño');
        const tw = tip.node().offsetWidth; let lx = x(best.x)+12; if (lx+tw > W) lx = x(best.x)-tw-12;
        tip.style('left', lx+'px').style('top', Math.max(0,y(best.y)-50)+'px');
      })
      .on('pointerleave', () => { tip.style('display','none'); dot.style('display','none');
        paths.attr('opacity', opOf).attr('stroke-width', widthOf); });
  });

  dash.draw('sw-nino', el => { el.style.background = dash.colors[0]; });

  dash.draw('bandas', el => {
    const a = dash.data('bandas'), t = dash.data('tray');
    el.querySelectorAll('svg,.tip,.err').forEach(n=>n.remove());
    if (a.status === 'loading' || t.status === 'loading') { el.textContent=''; return; }
    if (a.status === 'error' || t.status === 'error') { el.textContent=''; const p=document.createElement('p'); p.className='err'; p.textContent='No se pudieron calcular las franjas.'; el.append(p); return; }
    if (a.status !== 'ok' || !a.data || !a.data.length) { el.textContent='—'; return; }
    el.textContent='';
    const rows = a.data.map(d=>({g:d.grupo==='Con El Niño'?'sí':'no', x:+d.dia, max:+d.p90, min:+d.p10, avg:+d.mediana, n:+d.n}));
    const now = t.data.filter(d=>d.crecida===NOW).map(d=>({x:+d.dia, y:+d.nivel_m})).sort((p,q)=>p.x-q.x);
    const W = Math.max(300, el.clientWidth), H = Math.max(340, Math.min(460, W*0.55));
    const m = {t:14, r:16, b:34, l:40};
    const x = d3.scaleLinear().domain([-30,460]).range([m.l, W-m.r]);
    m.b = 44;
    const y = d3.scaleLinear().domain([Math.min(0,d3.min(rows,d=>d.min)), 10]).range([H-m.b, m.t]);
    const svg = d3.select(el).append('svg').attr('viewBox',`0 0 ${W} ${H}`).attr('height',H).attr('role','img')
      .attr('aria-label','Nivel típico y rango del 80% central en crecidas con El Niño y sin El Niño, por días desde el cruce de 4,5 m, con la crecida actual');
    svg.append('g').attr('transform',`translate(0,${H-m.b})`).call(d3.axisBottom(x).ticks(W<500?5:9).tickFormat(d=>d===0?'día 0':d)).call(g=>g.select('.domain').attr('stroke','var(--cds-chart-axis)')).call(g=>g.selectAll('line').attr('stroke','var(--cds-chart-axis)'));
    svg.append('g').attr('transform',`translate(${m.l},0)`).call(d3.axisLeft(y).ticks(8).tickSize(-(W-m.l-m.r)).tickFormat(d=>d+' m'))
      .call(g=>g.select('.domain').remove()).call(g=>g.selectAll('line').attr('stroke','var(--cds-chart-grid)'));
    svg.append('g').call(g=>g.selectAll('line').data(x.ticks(W<500?5:9)).join('line').attr('x1',d=>x(d)).attr('x2',d=>x(d)).attr('y1',m.t).attr('y2',H-m.b).attr('stroke','var(--cds-chart-grid)').attr('stroke-dasharray','3 3'));
    svg.append('text').attr('x',W-m.r).attr('y',H-4).attr('text-anchor','end').text('días desde el cruce de 4,5 m');
    const ths = [[TH.am,'alerta amarilla'],[TH.cr,'crítico'],[TH.ev,'evacuación']];
    ths.forEach(([v,l])=>{ svg.append('line').attr('x1',m.l).attr('x2',W-m.r).attr('y1',y(v)).attr('y2',y(v)).attr('stroke','var(--cds-chart-reference)').attr('stroke-dasharray','4 4');
      svg.append('text').attr('x',W-m.r-4).attr('y',y(v)-4).attr('text-anchor','end').text(l+' '+f2(v)+' m'); });
    const style = {no:{c:'var(--cds-chart-muted)', band:0.5, line:'var(--color-fg-muted)'}, 'sí':{c:dash.colors[0], band:0.3, line:dash.colors[0]}};
    const area = d3.area().x(d=>x(d.x)).y0(d=>y(d.min)).y1(d=>y(d.max));
    const ln = d3.line().x(d=>x(d.x)).y(d=>y(d.avg));
    const G = d3.group(rows, d=>d.g);
    for (const k of ['no','sí']) { const v = G.get(k); if (!v) continue;
      svg.append('path').attr('d', area(v)).style('fill', style[k].c).attr('opacity', style[k].band); }
    for (const k of ['no','sí']) { const v = G.get(k); if (!v) continue;
      svg.append('path').attr('d', ln(v)).attr('fill','none').style('stroke', style[k].line).attr('stroke-width', 2.5).attr('stroke-dasharray','7 5');
      const pk = v.reduce((p,q)=>q.avg>p.avg?q:p);
      svg.append('rect').attr('x',x(pk.x)-6).attr('y',y(pk.avg)-6).attr('width',12).attr('height',12).attr('fill','none').style('stroke', style[k].line).attr('stroke-width',2.5);
      const row = k==='sí' ? 0 : 1, ly = m.t + 14 + row*20;
      svg.append('rect').attr('x',m.l+10).attr('y',ly-10).attr('width',10).attr('height',10).attr('fill','none').style('stroke', style[k].line).attr('stroke-width',2);
      svg.append('text').attr('x',m.l+26).attr('y',ly).style('fill', style[k].line).style('font-weight','600')
        .text((k==='sí'?'Con El Niño':'Sin El Niño')+': nivel típico más alto '+f2(pk.avg)+' m, día '+pk.x); }
    if (now.length) svg.append('path').attr('d', d3.line().x(d=>x(d.x)).y(d=>y(d.y))(now)).attr('fill','none').style('stroke','var(--color-warn)').attr('stroke-width',3.5);
    const tip = d3.select(el).append('div').attr('class','tip').style('display','none');
    const rule = svg.append('line').attr('y1',m.t).attr('y2',H-m.b).style('stroke','var(--color-fg-muted)').style('display','none');
    svg.append('rect').attr('x',m.l).attr('y',m.t).attr('width',W-m.l-m.r).attr('height',H-m.t-m.b).attr('fill','transparent')
      .on('pointermove', ev => {
        const [px] = d3.pointer(ev); const dx = Math.max(-30, Math.min(460, Math.round(x.invert(px))));
        rule.style('display',null).attr('x1',x(dx)).attr('x2',x(dx));
        tip.style('display',null).selectAll('*').remove();
        tip.append('b').text('Día '+dx);
        for (const k of ['sí','no']) { const r = (G.get(k)||[]).find(d=>d.x===dx); if (!r) continue;
          tip.append('div').text((k==='sí'?'Con El Niño':'Sin El Niño')+': típico '+f2(r.avg)+' m · 8 de 10 entre '+f2(r.min)+' y '+f2(r.max)+' m'); }
        const c = now.find(d=>d.x===dx); if (c) tip.append('div').text(window.RP.NOW.replace(' (actual)','')+': '+f2(c.y)+' m');
        const tw = tip.node().offsetWidth; let lx = x(dx)+12; if (lx+tw > W) lx = x(dx)-tw-12;
        tip.style('left', Math.max(0,lx)+'px').style('top', m.t+'px');
      })
      .on('pointerleave', () => { tip.style('display','none'); rule.style('display','none'); });
  });

  const val = (el, id, pred, field, fmt) => {
    const a = dash.data(id);
    if (a.status === 'loading') { el.textContent='—'; return; }
    el.classList.remove('dash-skeleton');
    const r = a.status==='ok' && Array.isArray(a.data) ? a.data.find(pred) : null;
    el.textContent = r && r[field] != null && r[field] !== '' ? fmt(r[field]) : '—';
  };
  const f0 = window.RP.f0;
  dash.draw('n-nino', el => val(el,'bandas', d=>d.grupo==='Con El Niño' && +d.dia===0, 'n', v=>f0(+v)));
  dash.draw('n-sin', el => val(el,'bandas', d=>d.grupo==='Sin El Niño' && +d.dia===0, 'n', v=>f0(+v)));
  dash.draw('p90-nino', el => val(el,'bandas', d=>d.grupo==='Con El Niño' && +d.dia===60, 'p90', v=>f2(+v)));
  dash.draw('p90-sin', el => val(el,'bandas', d=>d.grupo==='Sin El Niño' && +d.dia===60, 'p90', v=>f2(+v)));
  dash.draw('pr-55', el => val(el,'prob', ()=>true, 'sobre_6', v=>f0(+v)));
  dash.draw('pr-7', el => val(el,'prob', ()=>true, 'sobre_7', v=>f0(+v)));
  dash.draw('pr-8', el => val(el,'prob', ()=>true, 'sobre_8', v=>f0(+v)));
  for (const n of ['pr-n1','pr-n2','pr-n3']) dash.draw(n, el => val(el,'prob', ()=>true, 'n', v=>f0(+v)));
  dash.draw('cal-30', el => val(el,'calibracion', d=>+d.horizonte_dias===30, 'dentro_franja_pct', v=>f0(+v)));
  dash.draw('cal-e30', el => val(el,'calibracion', d=>+d.horizonte_dias===30, 'error_mediana_m', v=>f2(+v)));
  dash.draw('cal-e180', el => val(el,'calibracion', d=>+d.horizonte_dias===180, 'error_mediana_m', v=>f2(+v)));
  dash.draw('cal-p180', el => val(el,'calibracion', d=>+d.horizonte_dias===180, 'error_quedarse_igual_m', v=>f2(+v)));
  for (const n of ['sw-proy1','sw-proy2','sw-proy3']) dash.draw(n, el => { el.style.background = dash.colors[0]; });

  dash.draw('tabla-analogos', tb => {
    const a = dash.data('analogos');
    if (a.status !== 'ok') { tb.replaceChildren(); return; }
    tb.replaceChildren(...a.data.map(r => {
      const tr = document.createElement('tr'); tr.dataset.key = r.fecha_analoga;
      for (const c of [r.temporada, fd(r.fecha_analoga), f2(+r.nivel_ese_dia_m), f2(+r.pico_real_240d_m), fd(r.fecha_pico_real), f2(+r.pico_ajustado_240d_m)]) { const td=document.createElement('td'); td.textContent=c; tr.append(td); }
      return tr; }));
  });

  dash.draw('proy', el => {
    const a = dash.data('proy');
    el.querySelectorAll('svg,.tip,.err').forEach(n=>n.remove());
    if (a.status === 'loading') { el.textContent=''; return; }
    if (a.status === 'error') { el.textContent=''; const p=document.createElement('p'); p.className='err'; p.textContent='No se pudo cargar la proyección.'; el.append(p); return; }
    const R = Array.isArray(a.data) ? a.data : (a.data && a.data.rows) || [];
    if (a.status !== 'ok' || !R.length) { el.textContent='—'; return; }
    el.textContent='';
    const num = v => (v===null || v===undefined || v==='') ? null : +v;
    const rows = R.map(d=>({t:new Date(d.fecha+'T00:00:00Z'), f:d.fecha, dia:+d.dia, o:num(d.observado), p10:num(d.p10), p25:num(d.p25), p50:num(d.mediana), p75:num(d.p75), p90:num(d.p90)}));
    const obs = rows.filter(d=>d.o!==null), fut = rows.filter(d=>d.p50!==null);
    const W = Math.max(300, el.clientWidth), H = Math.max(340, Math.min(460, W*0.55));
    const m = {t:14, r:16, b:34, l:40};
    const x = d3.scaleUtc().domain(d3.extent(rows, d=>d.t)).range([m.l, W-m.r]);
    const y = d3.scaleLinear().domain([Math.min(0, d3.min(fut,d=>d.p10), d3.min(obs,d=>d.o)), Math.max(9, d3.max(fut,d=>d.p90))]).nice().range([H-m.b, m.t]);
    const mes = ['ene','feb','mar','abr','may','jun','jul','ago','sep','oct','nov','dic'];
    const svg = d3.select(el).append('svg').attr('viewBox',`0 0 ${W} ${H}`).attr('height',H).attr('role','img')
      .attr('aria-label','Nivel observado de los últimos dos meses y rango de escenarios hasta '+window.RP.mesAnio(rows[rows.length-1].f)+' según los 15 años más parecidos con El Niño');
    svg.append('g').attr('transform',`translate(0,${H-m.b})`).call(d3.axisBottom(x).ticks(d3.utcMonth.every(W<500?2:1)).tickFormat(d=>mes[d.getUTCMonth()]+(d.getUTCMonth()===0?' '+d.getUTCFullYear():''))).call(g=>g.select('.domain').attr('stroke','var(--cds-chart-axis)'));
    svg.append('g').attr('transform',`translate(${m.l},0)`).call(d3.axisLeft(y).ticks(8).tickSize(-(W-m.l-m.r)).tickFormat(d=>d+' m')).call(g=>g.select('.domain').remove()).call(g=>g.selectAll('line').attr('stroke','var(--cds-chart-grid)'));
    [[TH.am,'alerta amarilla'],[TH.cr,'crítico'],[TH.ev,'evacuación']].forEach(([v,l])=>{ svg.append('line').attr('x1',m.l).attr('x2',W-m.r).attr('y1',y(v)).attr('y2',y(v)).attr('stroke','var(--cds-chart-reference)').attr('stroke-dasharray','4 4');
      svg.append('text').attr('x',W-m.r).attr('y',y(v)-4).attr('text-anchor','end').text(l+' '+f2(v)+' m'); });
    const c0 = dash.colors[0];
    svg.append('path').attr('d', d3.area().x(d=>x(d.t)).y0(d=>y(d.p10)).y1(d=>y(d.p90))(fut)).style('fill',c0).attr('opacity',0.2);
    svg.append('path').attr('d', d3.area().x(d=>x(d.t)).y0(d=>y(d.p25)).y1(d=>y(d.p75))(fut)).style('fill',c0).attr('opacity',0.4);
    svg.append('path').attr('d', d3.line().x(d=>x(d.t)).y(d=>y(d.p50))(fut)).attr('fill','none').style('stroke',c0).attr('stroke-width',2.5).attr('stroke-dasharray','7 5');
    svg.append('path').attr('d', d3.line().x(d=>x(d.t)).y(d=>y(d.o))(obs)).attr('fill','none').style('stroke','var(--color-warn)').attr('stroke-width',3);
    const hoy = obs[obs.length-1];
    svg.append('line').attr('x1',x(hoy.t)).attr('x2',x(hoy.t)).attr('y1',m.t).attr('y2',H-m.b).style('stroke','var(--color-fg-muted)').attr('stroke-dasharray','2 3');
    svg.append('text').attr('x',x(hoy.t)+4).attr('y',m.t+10).text('hoy ('+f2(hoy.o)+' m)');
    const tip = d3.select(el).append('div').attr('class','tip').style('display','none');
    const rule = svg.append('line').attr('y1',m.t).attr('y2',H-m.b).style('stroke','var(--color-fg-muted)').style('display','none');
    const bis = d3.bisector(d=>d.t).center;
    svg.append('rect').attr('x',m.l).attr('y',m.t).attr('width',W-m.l-m.r).attr('height',H-m.t-m.b).attr('fill','transparent')
      .on('pointermove', ev => {
        const [px] = d3.pointer(ev); const r = rows[bis(rows, x.invert(px))]; if (!r) return;
        rule.style('display',null).attr('x1',x(r.t)).attr('x2',x(r.t));
        tip.style('display',null).selectAll('*').remove();
        tip.append('b').text(fd(r.f));
        if (r.o!==null) tip.append('div').text('Observado: '+f2(r.o)+' m');
        if (r.p50!==null && r.dia>0) { tip.append('div').text('Escenario típico: '+f2(r.p50)+' m'); tip.append('div').text('Rango central: '+f2(r.p25)+' a '+f2(r.p75)+' m'); tip.append('div').text('Rango amplio: '+f2(r.p10)+' a '+f2(r.p90)+' m'); }
        const tw = tip.node().offsetWidth; let lx = x(r.t)+12; if (lx+tw > W) lx = x(r.t)-tw-12;
        tip.style('left', Math.max(0,lx)+'px').style('top', m.t+'px');
      })
      .on('pointerleave', () => { tip.style('display','none'); rule.style('display','none'); });
  });

  const MAPCOL = [[43,108,176,200],[192,57,43,190],[230,126,34,175],[241,196,15,160],[247,231,161,140]];
  const mapLevel = () => {
    if (window.__mapLvl != null) return window.__mapLvl;
    const a = dash.data('actual');
    return a.status==='ok' && a.data && a.data[0] ? +a.data[0].nivel_m : null;
  };
  const terreno = () => {
    const t = dash.data('terreno');
    if (t.status !== 'ok' || !t.data || !t.data.alturas_b64) return null;
    if (!window.__terr || window.__terr.src !== t.data.alturas_b64.length) {
      const bin = atob(t.data.alturas_b64); const q = new Uint8Array(bin.length);
      for (let i=0;i<bin.length;i++) q[i]=bin.charCodeAt(i);
      window.__terr = {src:t.data.alturas_b64.length, q, nx:+t.data.ancho, ny:+t.data.alto, cero:+t.data.cero_hidrometrico_msnm,
        W:+t.data.oeste, E:+t.data.este, N:+t.data.norte, S:+t.data.sur};
    }
    return window.__terr;
  };
  window.__mapModo = window.__mapModo || 'nivel';
  const setLevel = v => { window.__mapLvl = Math.round(v*100)/100; for (const n of ['mapa','niv-txt']) dash.draw(n); };
  document.querySelectorAll('#mapa-ctrl .mbtn').forEach(b => b.addEventListener('click', () => {
    if (b.dataset.nivel === 'hoy') { window.__mapLvl = null; for (const n of ['mapa','niv-txt']) dash.draw(n); }
    else setLevel(+b.dataset.nivel);
  }));
  const aplicarModo = () => {
    const m = window.__mapModo;
    document.querySelectorAll('#mapa-modos .mmodo').forEach(b => { const on = b.dataset.modo === m; b.classList.toggle('on', on); b.setAttribute('aria-selected', on ? 'true' : 'false'); });
    document.querySelectorAll('.mapa-ley[data-ley]').forEach(l => { l.hidden = l.dataset.ley !== m; });
    const c = document.getElementById('mapa-ctrl'); if (c) c.hidden = m !== 'nivel';
  };
  document.querySelectorAll('#mapa-modos .mmodo').forEach(b => b.addEventListener('click', () => { window.__mapModo = b.dataset.modo; aplicarModo(); dash.draw('mapa'); }));
  aplicarModo();
  const opIn = document.getElementById('mapa-op');
  const aplicarOp = () => { const cv = document.querySelector('#mapa-asuncion canvas'); if (cv && opIn) cv.style.opacity = String(1 - (+opIn.value)/100); };
  if (opIn) opIn.addEventListener('input', aplicarOp);
  const proyNiveles = () => {
    const a = dash.data('proy'); if (a.status !== 'ok') return null;
    const R = Array.isArray(a.data) ? a.data : (a.data && a.data.rows) || [];
    const obs = R.filter(r => r.observado != null && r.observado !== ''), fut = R.filter(r => +r.dia > 0 && r.mediana != null && r.mediana !== '');
    if (!obs.length || !fut.length) return null;
    const hoy = +obs[obs.length-1].observado;
    return {hoy, p50: Math.max(...fut.map(r=>+r.mediana)), p75: Math.max(...fut.map(r=>+r.p75)), p90: Math.max(...fut.map(r=>+r.p90))};
  };
  const histNiveles = () => {
    const a = dash.data('tray'); if (a.status !== 'ok') return null;
    const HL = window.RP.HL, out = [];
    for (const k of HL) { const v = a.data.filter(d => d.crecida === k).map(d => +d.nivel_m); if (v.length) out.push({k, nivel: Math.max(...v)}); }
    return out;
  };
  const resolverColor = (css) => { const s = document.createElement('span'); s.style.color = css; document.body.appendChild(s); const c = getComputedStyle(s).color; s.remove(); const m = c.match(/\d+(\.\d+)?/g) || [0,0,0]; return [+m[0], +m[1], +m[2]]; };
  for (const [n, k] of [['lp-0','hoy'],['lp-50','p50'],['lp-75','p75'],['lp-90','p90']]) dash.draw(n, el => { const p = proyNiveles(); el.classList.remove('dash-skeleton'); el.textContent = p ? f2(p[k])+' m' : '—'; });
  dash.draw('hist-chips', el => {
    const H = histNiveles();
    if (!H) { el.replaceChildren(); return; }
    el.replaceChildren(...H.map(h => {
      const b = document.createElement('button'); b.type = 'button'; b.className = 'hchip' + (window.__histSel === h.k ? ' on' : '');
      const i = document.createElement('i'); i.style.background = window.RP.hlColor(h.k);
      b.append(i, document.createTextNode(h.k + ' · ' + f2(h.nivel) + ' m'));
      b.addEventListener('click', () => { window.__histSel = window.__histSel === h.k ? null : h.k; dash.draw('hist-chips'); dash.draw('mapa'); });
      return b; }));
  });
  const rng = document.getElementById('niv-rio');
  if (rng) rng.addEventListener('input', () => setLevel(+rng.value));
  dash.draw('niv-txt', el => {
    const v = mapLevel();
    if (v == null) { el.textContent='—'; return; }
    el.textContent = f2(v)+' m';
    if (rng && document.activeElement !== rng) rng.value = v;
  });
  dash.draw('mapa', {
    mount: (el) => {
      const img = document.createElement('img'); img.src = 'base_osm.jpg'; img.alt = 'Mapa de calles de Asunción (OpenStreetMap)';
      const cv = document.createElement('canvas'); cv.setAttribute('role','img');
      cv.setAttribute('aria-label','Mapa de Asunción coloreado según cuántos metros sobre el río está cada zona, para el nivel elegido');
      const tip = document.createElement('div'); tip.className = 'tip'; tip.style.display = 'none';
      el.append(img, cv, tip);
      cv.addEventListener('pointermove', ev => {
        const T = terreno(), v = mapLevel(); if (!T || v == null) return;
        const r = cv.getBoundingClientRect(); const x = Math.floor((ev.clientX-r.left)/r.width*T.nx), y = Math.floor((ev.clientY-r.top)/r.height*T.ny);
        if (x<0||y<0||x>=T.nx||y>=T.ny) return;
        const q = T.q[y*T.nx+x], h = 50+q/10, rel = h-(T.cero+v);
        tip.style.display = null;
        tip.textContent = q>=255 ? 'Terreno alto (más de 75 m s.n.m.)' : (h<=T.cero+0.6 ? 'Cauce del río o laguna' : (window.__mapModo !== 'nivel' ? 'El agua llega acá si el río marca '+f2(h-T.cero)+' m' : (rel<=0 ? 'Quedaría '+f2(-rel)+' m bajo el agua' : 'A '+f2(rel)+' m sobre el río')));
        const z = window.__mz || 1, px = (ev.clientX-r.left)/z, py = (ev.clientY-r.top)/z;
        tip.style.transformOrigin = '0 0'; tip.style.transform = 'scale(' + (1/z) + ')';
        tip.style.left = Math.min(px+12/z, r.width/z-tip.offsetWidth/z-4)+'px'; tip.style.top = Math.max(0,py-34/z)+'px';
      });
      cv.addEventListener('pointerleave', () => { tip.style.display='none'; });
      return {cv};
    },
    update: (el, made) => {
      const T = terreno(), cv = made.cv, modo = window.__mapModo;
      if (!T) return;
      const S = 2, NX = T.nx*S, NY = T.ny*S;
      if (cv.width !== NX) { cv.width = NX; cv.height = NY; }
      const ctx = cv.getContext('2d'), im = ctx.createImageData(NX, NY), d = im.data;
      const put = (x, y, c, a) => { for (let dy=0; dy<S; dy++) for (let dx=0; dx<S; dx++) { const j = ((y*S+dy)*NX + x*S+dx)*4; d[j]=c[0]; d[j+1]=c[1]; d[j+2]=c[2]; d[j+3]=a; } };
      const H = i => 50+T.q[i]/10;
      const BLUE=[43,108,176], RED=[192,57,43], ORA=[230,126,34], YEL=[241,196,15];
      if (modo === 'proy') {
        const p = proyNiveles(); if (!p) return;
        const L0 = T.cero+p.hoy, L1 = T.cero+Math.max(p.p50,p.hoy), L2 = T.cero+Math.max(p.p75,p.p50,p.hoy), L3 = T.cero+Math.max(p.p90,p.p75,p.p50,p.hoy);
        for (let y=0;y<T.ny;y++) for (let x=0;x<T.nx;x++) { const h = H(y*T.nx+x);
          if (h<=L0) put(x,y,BLUE,200); else if (h<=L1) put(x,y,RED,200); else if (h<=L2) put(x,y,ORA,190); else if (h<=L3) put(x,y,YEL,180); }
      } else if (modo === 'hist') {
        const p = proyNiveles(), HN = histNiveles() || []; const L0 = p ? T.cero+p.hoy : null;
        const sel = HN.find(h => h.k === window.__histSel), cSel = sel ? resolverColor(window.RP.hlColor(sel.k)) : null;
        for (let y=0;y<T.ny;y++) for (let x=0;x<T.nx;x++) { const h = H(y*T.nx+x);
          if (L0 != null && h<=L0) put(x,y,BLUE,200);
          else if (sel && h<=T.cero+sel.nivel) put(x,y,cSel,120); }
        const orden = HN.slice().sort((a,b) => b.nivel - a.nivel);
        for (const f of orden) {
          const L = T.cero+f.nivel, c = resolverColor(window.RP.hlColor(f.k));
          for (let y=1;y<T.ny-1;y++) for (let x=1;x<T.nx-1;x++) { const i = y*T.nx+x;
            if (H(i) <= L && (H(i-1) > L || H(i+1) > L || H(i-T.nx) > L || H(i+T.nx) > L)) put(x,y,c,255); }
        }
      } else {
        const v = mapLevel(); if (v == null) return; const lim = T.cero + v;
        for (let y=0;y<T.ny;y++) for (let x=0;x<T.nx;x++) { const r = H(y*T.nx+x)-lim; let c = null;
          if (r<=0) c = MAPCOL[0]; else if (r<1) c = MAPCOL[1]; else if (r<2) c = MAPCOL[2]; else if (r<3) c = MAPCOL[3]; else if (r<4) c = MAPCOL[4];
          if (c) put(x,y,c,c[3]); }
      }
      ctx.putImageData(im, 0, 0);
      aplicarOp();
    }
  });

  dash.draw('anual', el => {
    const a = dash.data('anual');
    el.querySelectorAll('svg,.tip,.err').forEach(n=>n.remove());
    if (a.status === 'loading') { el.textContent=''; return; }
    if (a.status === 'error') { el.textContent=''; const p=document.createElement('p'); p.className='err'; p.textContent='No se pudo cargar la serie anual.'; el.append(p); return; }
    if (a.status !== 'ok') { el.textContent='—'; return; }
    el.textContent='';
    const rows = a.data.map(d=>({y:+d.anio, v:+d.maximo_m}));
    const yUlt = d3.max(rows, d=>d.y);
    const W = Math.max(300, el.clientWidth), H = 260, m={t:10,r:10,b:26,l:40};
    const x = d3.scaleBand().domain(rows.map(d=>d.y)).range([m.l,W-m.r]).padding(0.15);
    const y = d3.scaleLinear().domain([0,9.5]).range([H-m.b,m.t]);
    const svg = d3.select(el).append('svg').attr('viewBox',`0 0 ${W} ${H}`).attr('height',H).attr('role','img').attr('aria-label','Nivel máximo anual del río Paraguay en Asunción de '+d3.min(rows,d=>d.y)+' a '+yUlt);
    svg.append('g').attr('transform',`translate(${m.l},0)`).call(d3.axisLeft(y).ticks(5).tickSize(-(W-m.l-m.r)).tickFormat(d=>d+' m')).call(g=>g.select('.domain').remove()).call(g=>g.selectAll('line').attr('stroke','var(--cds-chart-grid)'));
    const step = W<500?20:10;
    svg.append('g').attr('transform',`translate(0,${H-m.b})`).call(d3.axisBottom(x).tickValues(rows.map(d=>d.y).filter(v=>v%step===0)).tickSizeOuter(0)).call(g=>g.select('.domain').attr('stroke','var(--cds-chart-axis)'));
    const bars = svg.append('g').selectAll('rect').data(rows).join('rect').attr('x',d=>x(d.y)).attr('width',x.bandwidth()).attr('y',d=>y(Math.max(0,d.v))).attr('height',d=>Math.abs(y(0)-y(Math.max(0,d.v))))
      .style('fill', d=> d.y===yUlt ? 'var(--color-warn)' : d.v>=TH.cr ? dash.colors[0] : 'var(--cds-chart-muted)');
    [[TH.cr,'crítico 5,5 m'],[TH.ev,'evacuación 8 m']].forEach(([v,l])=>{ svg.append('line').attr('x1',m.l).attr('x2',W-m.r).attr('y1',y(v)).attr('y2',y(v)).attr('stroke','var(--cds-chart-reference)').attr('stroke-dasharray','4 4'); svg.append('text').attr('x',W-m.r).attr('y',y(v)-4).attr('text-anchor','end').text(l); });
    const tip = d3.select(el).append('div').attr('class','tip').style('display','none');
    bars.on('pointerenter', (ev,d)=>{ tip.style('display',null).selectAll('*').remove(); tip.append('b').text(d.y); tip.append('div').text('Máximo: '+f2(d.v)+' m'+(d.y===yUlt?' (hasta hoy)':''));
        const tw=tip.node().offsetWidth; let lx=x(d.y)+8; if(lx+tw>W) lx=x(d.y)-tw-8; tip.style('left',lx+'px').style('top',Math.max(0,y(Math.max(0,d.v))-46)+'px'); })
      .on('pointerleave', ()=>tip.style('display','none'));
  });

  dash.draw('tabla', tb => {
    const a = dash.data('crecidas');
    if (a.status !== 'ok') { tb.replaceChildren(); return; }
    const rows = a.data.slice().sort((p,q)=> +q.pico_m - +p.pico_m);
    tb.replaceChildren(...rows.map(r => {
      const tr = document.createElement('tr'); tr.dataset.key = r.fecha_cruce_4_5m; if (r.estado==='en curso') tr.className='now';
      const cells = [fd(r.fecha_cruce_4_5m)+(r.estado==='en curso'?' (en curso)':''), f2(+r.pico_m), fd(r.fecha_pico), r.dias_hasta_pico, r.dias_sobre_4_5m, f2(+r.subida_10_dias_m), f2(+r.nivel_60_dias_antes_m)];
      for (const c of cells){ const td=document.createElement('td'); td.textContent=c; tr.append(td); }
      return tr; }));
  });

  dash.draw('nino', el => {
    const a = dash.data('temporadas');
    el.querySelectorAll('svg,.tip,.err').forEach(n=>n.remove());
    if (a.status === 'loading') { el.textContent=''; return; }
    if (a.status !== 'ok') { el.textContent='—'; return; }
    el.textContent='';
    const rows = a.data.map(d=>({t:d.temporada, g:d.el_nino, v:+d.pico_dic_jul_m, f:d.fecha_pico}));
    const W = Math.max(280, el.clientWidth), H=240, m={t:10,r:12,b:30,l:110};
    const gy = d3.scaleBand().domain(['sí','no']).range([m.t,H-m.b]).padding(0.25);
    const x = d3.scaleLinear().domain([0,9.5]).range([m.l,W-m.r]);
    const svg = d3.select(el).append('svg').attr('viewBox',`0 0 ${W} ${H}`).attr('height',H).attr('role','img').attr('aria-label','Pico de diciembre a julio de cada temporada, separando años de El Niño fuerte del resto');
    svg.append('g').attr('transform',`translate(0,${H-m.b})`).call(d3.axisBottom(x).ticks(W<420?5:9).tickFormat(d=>d+' m')).call(g=>g.select('.domain').attr('stroke','var(--cds-chart-axis)'));
    svg.append('g').attr('transform',`translate(${m.l},0)`).call(d3.axisLeft(gy).tickFormat(g=>g==='sí'?'Con El Niño':'Sin El Niño')).call(g=>g.select('.domain').remove()).call(g=>g.selectAll('line').remove());
    [[TH.cr],[7],[TH.ev]].forEach(([v])=> svg.append('line').attr('x1',x(v)).attr('x2',x(v)).attr('y1',m.t).attr('y2',H-m.b).attr('stroke','var(--cds-chart-reference)').attr('stroke-dasharray','3 3'));
    let seed = 7; const jit = () => { seed = (seed*9301+49297)%233280; return seed/233280-0.5; };
    const dots = svg.append('g').selectAll('circle').data(rows).join('circle').attr('cx',d=>x(d.v)).attr('cy',d=>gy(d.g)+gy.bandwidth()/2+jit()*gy.bandwidth()*0.8).attr('r',4)
      .style('fill', d=> d.g==='sí' ? dash.colors[0] : 'var(--cds-chart-muted)').attr('opacity',0.85);
    const tip = d3.select(el).append('div').attr('class','tip').style('display','none');
    dots.on('pointerenter',(ev,d)=>{ tip.style('display',null).selectAll('*').remove(); tip.append('b').text('Temporada '+d.t); tip.append('div').text('Pico: '+f2(d.v)+' m ('+fd(d.f)+')');
      const cx=+ev.target.getAttribute('cx'), cy=+ev.target.getAttribute('cy'); const tw=tip.node().offsetWidth; let lx=cx+10; if(lx+tw>W) lx=cx-tw-10; tip.style('left',lx+'px').style('top',Math.max(0,cy-46)+'px'); })
      .on('pointerleave',()=>tip.style('display','none'));
  });

  dash.draw('bt', {
    mount: (el) => { const s = document.getElementById('sel-bt'); const h = () => dash.draw('bt'); if (s) s.addEventListener('change', h); return {s,h}; },
    update: (el, made) => {
      const a = dash.data('backtest');
      el.querySelectorAll('svg,.tip,.tip-legend').forEach(n=>n.remove());
      if (a.status !== 'ok') { if (a.status!=='loading') el.textContent='—'; return; }
      el.textContent='';
      const sit = (made && made.s && made.s.value) || 'todas las fechas';
      const rows = a.data.filter(d=>d.situacion===sit).map(d=>({m:d.metodo, h:+d.horizonte_dias, e:+d.error_medio_m}));
      const ms = Array.from(new Set(rows.map(d=>d.m)));
      const W = Math.max(280, el.clientWidth), H=240, m={t:10,r:14,b:44,l:44};
      const x = d3.scalePoint().domain([7,15,30,60,90,180]).range([m.l,W-m.r]).padding(0.2);
      const y = d3.scaleLinear().domain([0,2]).range([H-m.b,m.t]);
      const svg = d3.select(el).append('svg').attr('viewBox',`0 0 ${W} ${H}`).attr('height',H).attr('role','img').attr('aria-label','Error medio en metros de tres métodos de pronóstico según el horizonte en días');
      svg.append('g').attr('transform',`translate(${m.l},0)`).call(d3.axisLeft(y).ticks(4).tickSize(-(W-m.l-m.r)).tickFormat(d=>window.RP.f1(d)+' m')).call(g=>g.select('.domain').remove()).call(g=>g.selectAll('line').attr('stroke','var(--cds-chart-grid)'));
      svg.append('g').attr('transform',`translate(0,${H-m.b})`).call(d3.axisBottom(x).tickFormat(d=>d+' d')).call(g=>g.select('.domain').attr('stroke','var(--cds-chart-axis)'));
      svg.append('text').attr('x',W-m.r).attr('y',H-6).attr('text-anchor','end').text('horizonte del pronóstico');
      const col = (i)=>dash.colors[i%dash.colors.length];
      const ln = d3.line().x(d=>x(d.h)).y(d=>y(d.e));
      ms.forEach((k,i)=>{ const v=rows.filter(d=>d.m===k); svg.append('path').attr('d',ln(v)).attr('fill','none').style('stroke',col(i)).attr('stroke-width',2);
        svg.append('g').selectAll('circle').data(v).join('circle').attr('cx',d=>x(d.h)).attr('cy',d=>y(d.e)).attr('r',3.5).style('fill',col(i))
          .on('pointerenter',(ev,d)=>{ tip.style('display',null).selectAll('*').remove(); tip.append('b').text(d.m); tip.append('div').text(d.h+' días: error medio '+f2(d.e)+' m');
            const tw=tip.node().offsetWidth; let lx=x(d.h)+10; if(lx+tw>W) lx=x(d.h)-tw-10; tip.style('left',lx+'px').style('top',Math.max(0,y(d.e)-46)+'px'); })
          .on('pointerleave',()=>tip.style('display','none')); });
      const lg = d3.select(el).append('div').attr('class','legend tip-legend');
      ms.forEach((k,i)=>{ const s=lg.append('span'); s.append('i').attr('class','sw').style('background',col(i)); s.append('span').text(k); });
      const tip = d3.select(el).append('div').attr('class','tip').style('display','none');
    },
    unmount: (el, made) => { if (made && made.s) made.s.removeEventListener('change', made.h); }
  });
})();
