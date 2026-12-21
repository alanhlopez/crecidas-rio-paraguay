// ciudades_proy.js — proyección experimental por ciudad (data/ciudades_proy.json, scripts/modelo/ciudades_proy.py).
// Mismo estilo que el gráfico de Asunción (corto.js): nivel registrado, proyección con rango central y amplio, perspectiva
// oficial de la ciudad y umbrales de la DMH. Solo los plazos que pasaron la regla (experimentos/ciudades_proy/REGLA.md).
// La ciudad elegida la maneja ciudades.js (?ciudad=…); acá se lee la misma.
(function(){
  const {f2, f1} = window.RP;
  const dmc = s => { const [, m, d] = s.split('-'); return (+d) + '/' + (+m); };
  const deCada10 = p => { const f = Math.floor(p / 10), r = p % 10; return r <= 3 ? `${f} de cada 10` : `${f} o ${f + 1} de cada 10`; };
  const SIT = {subida: 'subidas', resto: 'días sin subida marcada'};
  const ciudadActual = () => { const v = new URLSearchParams(location.search).get('ciudad'); return ['concepcion', 'vallemi', 'alberdi', 'pilar'].includes(v) ? v : 'concepcion'; };
  let hz = null;
  const D = () => { const a = dash.data('ciudades_proy'); return a.status === 'ok' ? (a.json || a.data) : null; };
  // Boletín de pronóstico de la DMH (data/dmh_boletin.json, pipeline/boletin_dmh.py): solo si tiene 7 días o menos.
  const hoyPy = () => new Intl.DateTimeFormat('en-CA', {timeZone: 'America/Asuncion'}).format(new Date());
  const dmhB = k => { const a = dash.data('dmh_boletin'); const b = a.status === 'ok' ? (a.json || a.data) : null; if (!b || !b.puertos || !b.puertos[k]) return null;
    if ((Date.parse(hoyPy()) - Date.parse(b.emision)) / 864e5 > 7) return null;
    if (window.RP_ofiMasNuevo && window.RP_ofiMasNuevo(k, b.emision)) return null;   // lo reemplaza un pronóstico oficial más nuevo (oficial.js)
    const p = b.puertos[k], e0 = new Date(b.emision + 'T00:00:00Z');
    return {emision: b.emision, nota: b.nota, maximo: p.maximo_m, fecha_maximo: p.fecha_maximo, rango7: p.rango_7d_m,
      serie: [{t: e0, v: p.nivel_actual_m}, ...p.diario.map((v, i) => ({t: new Date(e0.getTime() + (i + 1) * 864e5), v}))]}; };
  const ofi = k => (window.RP_ofi ? window.RP_ofi(k) : null);   // pronóstico oficial vigente (DMH/DINAC), de referencias_oficiales.json
  const sinFranja = (c, B, O) => c.iv_foro.superado || (B && B.maximo > c.iv_foro.max_m) || (O && O.nivel_m > c.iv_foro.max_m);   // IV Foro: ya superado o un pronóstico oficial más nuevo ya prevé más
  const C = () => { const a = dash.data('ciudades'); return a.status === 'ok' ? (a.json || a.data) : null; };
  const actual = () => { const d = D(), k = ciudadActual(); if (!d) return null;
    const e = d.ciudades[k], p = d.param.ciudades[k]; if (!e || !p) return {k, p, e: null};
    if (!p.plazos.includes(hz)) hz = p.plazos.includes(7) ? 7 : p.plazos[p.plazos.length - 1]; return {k, p, e}; };   // plazo inicial: 7 días (o el mayor que haya)
  const NOMBRES = ['cp-hz', 'cp-txt', 'cp-aviso', 'cp-graf', 'cp-foro', 'cp-ley', 'cp-err', 'cp-nota'];
  const NOMU = [['P85', 'Vigilancia'], ['P90', 'Alerta'], ['P95', 'Crítico'], ['P99', 'Desastre']];
  const redibujar = () => NOMBRES.forEach(n => dash.draw(n));
  // ciudades.js avisa cuando cambia la ciudad (botones o atrás/adelante del navegador). Antes se escuchaba el clic, pero
  // ciudades.js redibuja sus botones en el mismo clic y el botón tocado ya no estaba en la página: la proyección no cambiaba.
  document.addEventListener('rp:ciudad', () => { hz = null; redibujar(); });

  dash.draw('cp-hz', el => {
    const A = actual(); el.replaceChildren(); if (!A || !A.p) return;
    el.append(Object.assign(document.createElement('span'), {className: 'sel-k', textContent: 'Plazo:'}));
    for (const h of A.p.plazos) { const b = document.createElement('button'); b.type = 'button'; b.className = 'mmodo' + (h === hz ? ' on' : '');
      b.setAttribute('aria-pressed', String(h === hz)); b.textContent = h + ' días'; b.addEventListener('click', () => { hz = h; redibujar(); }); el.append(b); }
  });
  dash.draw('cp-aviso', el => {
    const A = actual(), Cd = C(), d = D(); el.replaceChildren(); el.hidden = true; if (!A || !A.e || !Cd || !d) return;
    const c = Cd.ciudades[A.k], msj = [];
    if (A.e.datos_hasta < c.fecha) msj.push(`Hoy no se pudo actualizar: se muestra la última proyección, emitida con datos al ${dmc(A.e.datos_hasta)}.`);
    if (A.e.aviso_entradas) msj.push(A.e.aviso_entradas);
    if (msj.length) { el.hidden = false; el.textContent = msj.join(' '); }
  });
  dash.draw('cp-txt', el => {
    const A = actual(); if (!A) { el.textContent = dash.data('ciudades_proy').status === 'error' ? dash.ERROR_CARGA : ''; return; }
    if (!A.e) { el.textContent = 'Todavía no hay ninguna proyección guardada para esta ciudad.'; return; }
    el.replaceChildren('Emitida con datos al ', Object.assign(document.createElement('b'), {textContent: dmc(A.e.datos_hasta) + ' (' + f2(A.e.nivel_al_emitir_m) + ' m)'}),
      '. Se corre de nuevo cada vez que la DMH publica un dato nuevo; cada proyección queda guardada tal como salió y no se corrige después.'
      + (A.p.texto ? ' ' + A.p.texto : ''));
  });

  dash.draw('cp-graf', el => {
    el.querySelectorAll('svg,.tip,.err').forEach(n => n.remove());
    const A = actual(), Cd = C(); if (!A || !A.e || !Cd) return;
    const c = Cd.ciudades[A.k], e = A.e, t0 = new Date(e.datos_hasta + 'T00:00:00Z');
    const obs = c.cambio.map(d => ({t: new Date(d.fecha + 'T00:00:00Z'), v: d.nivel}));   // días sin dato: la línea se corta
    const fut = [{t: t0, p: e.nivel_al_emitir_m, p05: e.nivel_al_emitir_m, p20: e.nivel_al_emitir_m, p80: e.nivel_al_emitir_m, p95: e.nivel_al_emitir_m},
      ...e.proyeccion.filter(r => r.dia <= hz).map(r => ({t: new Date(r.fecha + 'T00:00:00Z'), p: r.prediccion, p05: r.p05, p20: r.p20, p80: r.p80, p95: r.p95, dia: r.dia}))];
    const W = Math.max(300, el.clientWidth), H = W < 500 ? 380 : Math.max(320, Math.min(420, W * 0.5)), chico = W < 560, m = {t: 24, r: chico ? 58 : 74, b: 30, l: 40};
    const t1 = fut[fut.length - 1].t;
    const x = d3.scaleUtc().domain([obs.length ? obs[0].t : t0, t1]).range([m.l, W - m.r]);
    const O = ofi(A.k), U = c.umbrales, iv = c.iv_foro, mesa = O ? null : c.mesa_m, B = dmhB(A.k), sinF = sinFranja(c, B, O);
    const t1v = fut[fut.length - 1].t, Bv = B ? B.serie.filter(d => d.t <= t1v) : [], r7 = B && B.serie.length === 8 && B.serie[7].t <= t1v ? B.serie[7] : null;
    const vals = [...obs.map(d => d.v).filter(v => v !== null), ...fut.flatMap(d => [d.p05, d.p95]), ...(sinF ? [] : [iv.max_m]), ...(mesa != null ? [mesa] : []),
      ...Bv.map(d => d.v), ...(r7 ? B.rango7 : []), ...(O ? [O.nivel_m, ...(O.rango_m || [])] : [])];
    const y = d3.scaleLinear().domain([Math.floor(Math.min(...vals) - 0.3), Math.ceil(Math.max(...vals) + 0.3)]).range([H - m.b, m.t]);
    const svg = d3.select(el).append('svg').attr('viewBox', `0 0 ${W} ${H}`).attr('height', H).attr('role', 'img')
      .attr('aria-label', `Proyección experimental de ${c.nombre} a ${hz} días, con el nivel de los últimos 60 días, su rango y la perspectiva oficial`);
    svg.append('g').attr('transform', `translate(0,${H - m.b})`).call(d3.axisBottom(x).ticks(chico ? 4 : 7).tickFormat(d3.utcFormat('%d/%m'))).call(g => g.select('.domain').attr('stroke', 'var(--cds-chart-axis)'));
    svg.append('g').attr('transform', `translate(${m.l},0)`).call(d3.axisLeft(y).ticks(7).tickSize(-(W - m.l - m.r)).tickFormat(d => d + ' m')).call(g => g.select('.domain').remove()).call(g => g.selectAll('line').attr('stroke', 'var(--cds-chart-grid)'));
    // umbrales de la DMH (en el celular, sin texto: van en la leyenda)
    const usadas = [];
    [...NOMU].reverse().map(([p, n]) => [U[p], n]).filter(([v]) => v != null && v >= y.domain()[0] && v <= y.domain()[1]).forEach(([v, l]) => {
      svg.append('line').attr('x1', m.l).attr('x2', W - m.r).attr('y1', y(v)).attr('y2', y(v)).attr('stroke', 'var(--cds-chart-reference)').attr('stroke-dasharray', '4 4');
      if (chico) return;
      const libre = ty => usadas.every(u => Math.abs(u - ty) >= 14);
      const ty = [y(v) - 4, y(v) + 13].find(libre);
      if (ty === undefined) return;
      usadas.push(ty); svg.append('text').attr('class', 'halo obst').attr('x', m.l + 4).attr('y', ty).text(l + ' ' + f2(v) + ' m'); });
    // perspectiva oficial: IV Foro (franja tenue, sin fecha) y Mesa Técnica (línea, sin fecha)
    const x0 = x(t0), x1 = W - m.r;
    if (!sinF) svg.append('rect').attr('x', x0).attr('width', x1 - x0).attr('y', y(iv.max_m)).attr('height', y(iv.min_m) - y(iv.max_m)).style('fill', '#7c3aed').attr('opacity', 0.05);
    if (!sinF) svg.append('rect').attr('x', x0).attr('width', x1 - x0).attr('y', y(iv.max_m)).attr('height', y(iv.min_m) - y(iv.max_m)).style('fill', 'none').style('stroke', '#7c3aed').attr('stroke-dasharray', '4 4').attr('opacity', 0.45);
    if (mesa != null) svg.append('line').attr('x1', x0).attr('x2', x1).attr('y1', y(mesa)).attr('y2', y(mesa)).style('stroke', '#7c3aed').attr('stroke-width', 1.5).attr('stroke-dasharray', '1 3');
    // DMH: pronóstico diario (línea violeta) y su rango al día 7
    if (Bv.length > 1) {
      svg.append('path').attr('d', d3.line().x(d => x(d.t)).y(d => y(d.v))(Bv)).attr('fill', 'none').style('stroke', '#7c3aed').attr('stroke-width', 2);
      for (const d of Bv.slice(1)) svg.append('circle').attr('cx', x(d.t)).attr('cy', y(d.v)).attr('r', 2.2).style('fill', '#7c3aed');
      if (r7) { const xr = x(r7.t); svg.append('line').attr('x1', xr).attr('x2', xr).attr('y1', y(B.rango7[0])).attr('y2', y(B.rango7[1])).style('stroke', '#7c3aed').attr('stroke-width', 1.5);
        for (const v of B.rango7) svg.append('line').attr('x1', xr - 4).attr('x2', xr + 4).attr('y1', y(v)).attr('y2', y(v)).style('stroke', '#7c3aed').attr('stroke-width', 1.5); }
      const u = Bv[Bv.length - 1];
      svg.append('text').attr('class', 'halo').attr('x', x(u.t) - 6).attr('y', y(u.v) - 8).attr('text-anchor', 'end').style('fill', '#7c3aed').style('font-weight', 600).text('DMH, ' + dmc(B.emision));
    }
    // pronóstico oficial vigente (21/12, DMH/DINAC): un punto con fecha y, si lo trae, su rango; si el plazo no llega a esa fecha, marca en el borde
    if (O) { const tm = new Date(O.fecha + 'T00:00:00Z'), dentro = tm <= t1v, px = dentro ? x(tm) : W - m.r, py = y(O.nivel_m);
      if (dentro && O.rango_m) { svg.append('line').attr('x1', px).attr('x2', px).attr('y1', y(O.rango_m[0])).attr('y2', y(O.rango_m[1])).style('stroke', '#7c3aed').attr('stroke-width', 1.5);
        for (const v of O.rango_m) svg.append('line').attr('x1', px - 4).attr('x2', px + 4).attr('y1', y(v)).attr('y2', y(v)).style('stroke', '#7c3aed').attr('stroke-width', 1.5); }
      if (dentro) svg.append('circle').attr('cx', px).attr('cy', py).attr('r', 5).style('fill', '#7c3aed').style('stroke', 'var(--color-panel)').attr('stroke-width', 1.5);
      else svg.append('path').attr('d', `M${px - 8},${py - 6} L${px},${py} L${px - 8},${py + 6}`).style('fill', 'none').style('stroke', '#7c3aed').attr('stroke-width', 2);
      const techo = Math.max(O.nivel_m, ...(dentro && O.rango_m ? O.rango_m : []), d3.max(fut, d => d.p95));   // etiqueta arriba de la franja del modelo: no pisa la proyección
      svg.append('text').attr('class', 'halo').attr('x', px - 9).attr('y', Math.min(py, y(techo)) - 9).attr('text-anchor', 'end').style('fill', '#7c3aed').style('font-weight', 600)
        .text((chico ? O.etiqueta + ': ' : `${O.etiqueta} (${dmc(O.emision)}): `) + f2(O.nivel_m) + ' m el ' + dmc(O.fecha) + (dentro ? '' : ' →')); }
    const c0 = dash.colors[0];
    svg.append('path').attr('d', d3.area().x(d => x(d.t)).y0(d => y(d.p05)).y1(d => y(d.p95))(fut)).style('fill', c0).attr('opacity', 0.18);
    svg.append('path').attr('d', d3.area().x(d => x(d.t)).y0(d => y(d.p20)).y1(d => y(d.p80))(fut)).style('fill', c0).attr('opacity', 0.4);
    svg.append('path').attr('d', d3.line().x(d => x(d.t)).y(d => y(d.p))(fut)).attr('fill', 'none').style('stroke', c0).attr('stroke-width', 2.5).attr('stroke-dasharray', '7 5');
    svg.append('path').attr('d', d3.line().defined(d => d.v !== null).x(d => x(d.t)).y(d => y(d.v))(obs)).attr('fill', 'none').style('stroke', 'var(--color-warn)').attr('stroke-width', 3);
    svg.append('line').attr('x1', x0).attr('x2', x0).attr('y1', m.t).attr('y2', H - m.b).attr('stroke', 'var(--cds-chart-axis)').attr('stroke-dasharray', '2 3');
    svg.append('text').attr('class', 'halo').attr('x', x0 - 4).attr('y', m.t - 8).attr('text-anchor', 'end').text('emitida ' + dmc(e.datos_hasta));
    svg.append('circle').attr('cx', x0).attr('cy', y(e.nivel_al_emitir_m)).attr('r', 4.5).style('fill', 'var(--color-warn)');
    for (const d of fut.slice(1)) svg.append('circle').attr('cx', x(d.t)).attr('cy', y(d.p)).attr('r', 3.5).style('fill', c0);
    const u = fut[fut.length - 1];
    svg.append('text').attr('x', x(u.t) + 7).attr('y', y(u.p) + 4).style('font-weight', 700).style('fill', 'var(--color-fg)').text(f2(u.p) + ' m');
    svg.append('text').attr('x', x(u.t) + 7).attr('y', y(u.p) + 18).text(dmc(u.t.toISOString().slice(0, 10)));
    // cursor / toque
    const tip = d3.select(el).append('div').attr('class', 'tip').style('display', 'none');
    const todos = [...obs.map(d => ({t: d.t, txt: [d.v === null ? 'Nivel registrado: sin dato' : `Nivel registrado: ${f2(d.v)} m`]})),
      ...fut.slice(1).map(d => ({t: d.t, txt: [`Proyección a ${d.dia} días: ${f2(d.p)} m`, `Rango central: ${f2(d.p20)}–${f2(d.p80)} m`, `Rango amplio: ${f2(d.p05)}–${f2(d.p95)} m`]}))];
    const mostrar = ev => { const [px] = d3.pointer(ev); const t = x.invert(px); const d = todos.reduce((a, b) => Math.abs(b.t - t) < Math.abs(a.t - t) ? b : a);
      tip.style('display', null).selectAll('*').remove(); tip.append('b').text(dmc(d.t.toISOString().slice(0, 10))); for (const s of d.txt) tip.append('div').text(s);
      const tw = tip.node().offsetWidth; let lx = x(d.t) + 12; if (lx + tw > W) lx = x(d.t) - tw - 12; tip.style('left', Math.max(0, lx) + 'px').style('top', m.t + 'px'); };
    svg.append('rect').attr('x', m.l).attr('y', m.t).attr('width', W - m.l - m.r).attr('height', H - m.t - m.b).attr('fill', 'transparent').style('touch-action', 'pan-y')
      .on('pointermove', mostrar).on('pointerdown', mostrar).on('pointerleave', ev => { if (ev.pointerType !== 'touch') tip.style('display', 'none'); });
  });

  dash.draw('cp-foro', el => {
    const A = actual(), Cd = C(); const c = A && Cd ? Cd.ciudades[A.k] : null;
    const B = c ? dmhB(A.k) : null, O = c ? ofi(A.k) : null, t = [];
    if (c && A.e && O) t.push(`Pronóstico hidrológico oficial del ${dmc(O.emision)} (DMH/DINAC): ${f2(O.nivel_m)} m al ${dmc(O.fecha)}` + (O.rango_m ? ` (rango ${f2(O.rango_m[0])}–${f2(O.rango_m[1])} m)` : '') + (O.nota ? `; ${O.nota}` : '') + '. Es una referencia oficial aparte.');
    if (c && A.e && c.iv_foro.superado) t.push(`El IV Foro (10–11/12) preveía un máximo de ${f2(c.iv_foro.min_m)}–${f2(c.iv_foro.max_m)} m; el río ya lo superó.`);
    else if (c && A.e && O && O.nivel_m > c.iv_foro.max_m && !(B && B.maximo > c.iv_foro.max_m)) t.push(`El IV Foro (10–11/12) preveía un máximo de ${f2(c.iv_foro.min_m)}–${f2(c.iv_foro.max_m)} m; el pronóstico oficial del ${dmc(O.emision)} ya prevé más.`);
    else if (c && A.e && B && B.maximo > c.iv_foro.max_m) t.push(`El IV Foro (10–11/12) preveía un máximo de ${f2(c.iv_foro.min_m)}–${f2(c.iv_foro.max_m)} m; la DMH ya prevé más en su boletín del ${dmc(B.emision)} (${f2(B.maximo)} m el ${dmc(B.fecha_maximo)}).`);
    if (c && A.e && B) t.push(`Pronóstico de la DMH (boletín del ${dmc(B.emision)}): no incluye lluvias extremas ni el efecto de remanso en el tramo sur. Es una referencia oficial aparte.`);
    el.hidden = !t.length; el.textContent = t.join(' ');
  });
  dash.draw('cp-ley', el => {
    const A = actual(), Cd = C(); el.replaceChildren(); if (!A || !A.e || !Cd) return;
    const c = Cd.ciudades[A.k], cov = A.p.cobertura[String(hz)][A.e.situacion], U = c.umbrales;
    const it = (sw, t) => { const s = document.createElement('span'); const i = document.createElement('i'); i.className = 'sw'; Object.assign(i.style, sw); s.append(i, t); return s; };
    const c0 = dash.colors[0];
    el.append(it({background: 'var(--color-warn)'}, 'Nivel registrado (DMH)'),
      it({backgroundImage: `repeating-linear-gradient(90deg,${c0} 0 5px,transparent 5px 8px)`}, 'Proyección del modelo ' + (A.p.plazos.length > 1 ? '(a ' + A.p.plazos.slice(0, -1).join(', ') + ' y ' + A.p.plazos.slice(-1) + ' días, unida por rectas)' : '(a ' + A.p.plazos[0] + ' días)')),
      it({height: '10px', background: c0, opacity: '.4'}, `Rango central (${deCada10(cov.central_pct)} veces a ${hz} días, en ${SIT[A.e.situacion]})`),
      it({height: '10px', background: c0, opacity: '.18'}, `Rango amplio (${deCada10(cov.amplio_pct)} veces a ${hz} días, en ${SIT[A.e.situacion]})`),
      ...(dmhB(A.k) ? [it({background: '#7c3aed'}, `DMH, ${dmc(dmhB(A.k).emision)}: pronóstico diario y rango al día 7`)] : []),
      ...(ofi(A.k) ? [it({background: '#7c3aed', borderRadius: '50%', width: '10px', height: '10px'}, `Pronóstico oficial (${ofi(A.k).etiqueta}, ${dmc(ofi(A.k).emision)}): punto con fecha` + (ofi(A.k).rango_m ? ' y rango' : ''))] : []),
      ...(sinFranja(c, dmhB(A.k), ofi(A.k)) ? [] : [it({background: 'transparent', border: '1px dashed #7c3aed', opacity: '.6'}, `IV Foro, 10–11/12: máximo ${f2(c.iv_foro.min_m)}–${f2(c.iv_foro.max_m)} m (dic–feb, sin fecha)`)]),
      ...(c.mesa_m != null && !ofi(A.k) ? [it({backgroundImage: 'repeating-linear-gradient(90deg,#7c3aed 0 2px,transparent 2px 5px)'}, `Mesa Técnica (16/12): hasta ${f2(c.mesa_m)} m (sin fecha)`)] : []),
      it({background: 'var(--cds-chart-reference)'}, 'Umbrales de la DMH: ' + NOMU.map(([p]) => `${p} ${U[p] == null ? 'sin dato' : f2(U[p])}`).join(', ') + ' m'));
  });

  // Error típico de cada plazo (prueba con datos del pasado, con el río sobre su P90 y subiendo)
  dash.draw('cp-err', el => {
    const A = actual(); el.replaceChildren(); if (!A || !A.p) return;
    el.append(...A.p.plazos.map(h => { const r = A.p.error_tipico[String(h)]; const d = document.createElement('div'); d.className = 'card tile';
      d.append(Object.assign(document.createElement('div'), {className: 'k', textContent: `Error medio a ${h} días, con el río alto y subiendo`}),
        Object.assign(document.createElement('div'), {className: 'v', textContent: '±' + f2(r.modelo_m) + ' m'}),
        Object.assign(document.createElement('div'), {className: 'k', textContent: `Suponer que queda igual erró ±${f2(r.persistencia_m)} m (${r.fechas} fechas de ${r.anios} años)`}));
      return d; }));
  });
  dash.draw('cp-nota', el => {
    const A = actual(), Cd = C(); if (!A || !A.p || !Cd) { el.textContent = ''; return; }
    const c = Cd.ciudades[A.k];
    el.textContent = `Un modelo de aprendizaje automático (LightGBM) por plazo, que usa el nivel de ${c.nombre} y el de las estaciones de aguas arriba (Brasil y Paraguay`
      + (['alberdi', 'pilar'].includes(A.k) ? ', más Asunción y el Paraná en Corrientes' : '') + '), cada una con el atraso con que llega. Como el de Asunción, no ve la lluvia. '
      + `Se muestra un plazo solo si, en la prueba con datos del pasado y con el río sobre su P90 (${f2(c.p90_regla)} m, el del informe de la DMH del 1/12 con el que se fijó la regla) y subiendo, el modelo se equivocó menos que suponer que el río queda igual, con un margen que no se explica por azar, y si pasan también los plazos más cortos. `
      + 'Los rangos salen de esos errores; su cobertura se midió en 2010–2026, años que no se usaron para calibrarlos. Los niveles de ciudades distintas no se comparan entre sí: cada puerto tiene su propio cero.';
  });
})();
