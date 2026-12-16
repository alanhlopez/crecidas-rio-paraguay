// ciudades.js — sección "Otras ciudades": Concepción, Vallemí, Alberdi y Pilar (data/ciudades.json, pipeline/ciudades.py).
// La ciudad elegida queda en el link (?ciudad=pilar). Cada puerto tiene su propio cero: los niveles no se comparan entre ciudades.
(function(){
  const {f2, f1, hlColor, dm} = window.RP;
  const ORDEN = ['concepcion', 'vallemi', 'alberdi', 'pilar'];
  const NOMBRE = {concepcion: 'Concepción', vallemi: 'Vallemí', alberdi: 'Alberdi', pilar: 'Pilar'};
  const leer = () => { const v = new URLSearchParams(location.search).get('ciudad'); return ORDEN.includes(v) ? v : 'concepcion'; };
  let actual = leer();
  const guardar = k => { const u = new URL(location.href); u.searchParams.set('ciudad', k); history.replaceState(history.state, '', u.pathname + '?' + u.searchParams.toString().replace(/%2C/g, ',') + u.hash); };
  const hoyPy = () => new Intl.DateTimeFormat('en-CA', {timeZone: 'America/Asuncion'}).format(new Date());
  const dmc = s => { const [, m, d] = s.split('-'); return (+d) + '/' + (+m); };
  const datos = () => { const a = dash.data('ciudades'); return a.status === 'ok' ? (a.json || a.data) : null; };
  const ciudad = () => { const D = datos(); return D && D.ciudades ? D.ciudades[actual] : null; };
  const NOMBRES = ['ciudad-sel', 'ciudad-tiles', 'ciudad-cat', 'ciudad-epoca-frase', 'ciudad-epoca', 'ciudad-epoca-nota', 'ciudad-ley', 'ciudad-sube', 'ciudad-sube-graf', 'ciudad-persp', 'ciudad-tit'];
  const redibujar = () => NOMBRES.forEach(n => dash.draw(n));
  // colores de las crecidas de referencia: el de la crecida en el resto de la página si existe (por su año de pico), si no uno fijo
  const RESERVA = ['#4d7c0f', '#475569', '#0f766e', '#b45309'];   // para crecidas sin color propio; nunca se repite uno ya usado
  const colorPropio = lab => { const fin = lab.slice(0, 2) + lab.slice(5), m = 'var(--cds-chart-muted)';
    return hlColor(lab) !== m ? hlColor(lab) : hlColor(fin) !== m ? hlColor(fin) : null; };
  const series = c => {
    const usados = new Set(c.referencias.map(colorPropio).filter(Boolean)), libres = RESERVA.filter(x => !usados.has(x));
    return [{k: '2026-27', nombre: '2026-27', color: 'var(--color-warn)', w: 3.5},
      ...c.referencias.map(r => ({k: r, nombre: r, color: colorPropio(r) || libres.shift(), w: 1.4}))]; };

  dash.draw('ciudad-sel', el => {
    el.replaceChildren(...ORDEN.map(k => { const b = document.createElement('button'); b.type = 'button'; b.className = 'mmodo' + (k === actual ? ' on' : '');
      b.setAttribute('aria-pressed', String(k === actual)); b.textContent = NOMBRE[k];
      b.addEventListener('click', () => { actual = k; guardar(k); redibujar(); }); return b; }));
  });
  dash.draw('ciudad-tit', el => { el.textContent = NOMBRE[actual]; });

  const fila = (k, v, nota) => { const d = document.createElement('div'); d.className = 'card tile';
    const a = document.createElement('div'); a.className = 'k'; a.textContent = k; const b = document.createElement('div'); b.className = 'v'; b.textContent = v; d.append(a, b);
    if (nota) { const n = document.createElement('div'); n.className = 'k'; n.textContent = nota; d.append(n); } return d; };
  dash.draw('ciudad-tiles', el => {
    const c = ciudad(); if (!c) { el.textContent = dash.data('ciudades').status === 'loading' ? '' : dash.ERROR_CARGA; return; }
    const cd = c.cambio_diario_cm;
    el.replaceChildren(fila(`Nivel (${dmc(c.fecha)})`, f2(c.nivel_m) + ' m'),
      fila('Cambio en el día', cd == null ? '—' : (cd > 0 ? '+' : '') + cd + ' cm'),
      fila('Categoría de la DMH', c.categoria, `Umbrales P85 / P90 / P95 / P99: ${['P85', 'P90', 'P95', 'P99'].map(p => f2(c.umbrales[p])).join(' / ')} m`));
  });
  dash.draw('ciudad-cat', el => {
    const D = datos(); if (!D) { el.textContent = ''; return; }
    el.textContent = `Categorías del ${D.informe.fuente}: Normal por debajo del P85, Vigilancia del P85 al P90, Advertencia del P90 al P95, Crítico del P95 al P99 y Desastre desde el P99. `
      + 'Son umbrales estadísticos (percentiles de los niveles de cada puerto), no órdenes de evacuación: las decisiones son de la SEN y de cada municipio. '
      + 'Cada puerto tiene su propio cero: los niveles de ciudades distintas no se comparan entre sí.';
  });

  // ¿Es normal este nivel para la época del año?
  dash.draw('ciudad-epoca-frase', el => {
    const c = ciudad(); if (!c || !c.frase) { el.textContent = ''; return; }
    const pre = c.frase_fecha === hoyPy() ? 'Hoy, ' + dmc(c.frase_fecha) + ', ' : 'El ' + dmc(c.frase_fecha) + ' (último dato publicado por la DMH), ';
    el.textContent = pre + c.frase;
  });
  dash.draw('ciudad-epoca', el => {
    const c = ciudad(); el.querySelectorAll('svg,.tip,.err').forEach(n => n.remove());
    if (!c) { if (dash.data('ciudades').status === 'error') { const p = document.createElement('p'); p.className = 'err'; p.textContent = dash.ERROR_CARGA; el.append(p); } return; }
    const S = series(c);
    const R = c.epoca.map(d => ({x: d.pos, md: d.md, n: d.n, p10: d.p10, p50: d.p50, p90: d.p90, mx: d.max, amx: d.max_anio,
      ...Object.fromEntries(S.map(s => [s.k, c.temporadas[s.k] && c.temporadas[s.k][d.pos] != null ? c.temporadas[s.k][d.pos] : null]))}));
    const U = c.umbrales;
    window.RP_grafEpoca(el, R, S, [[U.P85, 'Vigilancia (P85)'], [U.P90, 'Advertencia (P90)'], [U.P95, 'Crítico (P95)'], [U.P99, 'Desastre (P99)']],
      {sinEtiquetaChico: S.slice(1).map(s => s.k), aria: `Nivel del río en ${c.nombre} por fecha del año, de septiembre a agosto: lo habitual, la mediana y el máximo de cada día desde ${c.desde}, la temporada 2026-27 y sus crecidas de referencia ${c.referencias.join(', ')}`});
  });
  dash.draw('ciudad-ley', el => {
    const c = ciudad(); if (!c) { el.replaceChildren(); return; }
    const it = (sw, t) => { const s = document.createElement('span'); const i = document.createElement('i'); i.className = 'sw'; Object.assign(i.style, sw); s.append(i, t); return s; };
    el.replaceChildren(...series(c).map(s => it({background: s.color}, s.nombre)),
      it({height: '10px', background: 'var(--cds-chart-muted)', opacity: '.3'}, 'Lo habitual: 8 de cada 10 años (percentil 10 a 90)'),
      it({backgroundImage: 'repeating-linear-gradient(90deg,var(--cds-text-secondary) 0 4px,transparent 4px 7px)'}, 'Mediana de cada día'),
      it({background: 'var(--color-fg)', opacity: '.7'}, 'Máximo de cada día (el año, al pasar el cursor)'),
      it({background: 'var(--cds-chart-reference)'}, 'Umbrales de la DMH (P85, P90, P95, P99)'));
  });
  dash.draw('ciudad-epoca-nota', el => {
    const c = ciudad(); if (!c) { el.textContent = ''; return; }
    const [a, b] = c.anios_por_fecha;
    el.textContent = `Nivel diario en ${c.nombre} (DMH) por fecha del año, de septiembre a agosto. Lo habitual, la mediana y el máximo salen de los años ${c.desde} a agosto de 2026, sin la temporada actual: `
      + (a === b ? `${a} años por fecha` : `entre ${a} y ${b} años por fecha`) + ', según cuántos tienen dato ese día. Los días sin dato no se rellenan y el 29 de febrero se deja afuera. '
      + `Las crecidas de referencia son las tres temporadas con el pico más alto en este puerto (${c.referencias.join(', ')}). `
      + (c.excluidos.length ? 'Fuera de la base, por dudosos: ' + c.excluidos.join('; ') + '.' : '');
  });

  // ¿Cuánto sube por día?
  dash.draw('ciudad-sube', el => {
    const c = ciudad(); if (!c) { el.textContent = ''; return; }
    const t = (v) => v == null ? '—' : (v >= 0 ? 'subió ' : 'bajó ') + f1(Math.abs(v)) + ' cm por día';
    el.textContent = c.media7_cm == null ? `Faltan días con dato para el promedio de la última semana (al ${dmc(c.fecha)}).`
      : `En los últimos 7 días (al ${dmc(c.fecha)}) ${t(c.media7_cm)} en promedio; la semana anterior, ${c.media7_anterior_cm == null ? 'sin dato completo' : t(c.media7_anterior_cm).replace(' por día', '')}.`;
  });
  dash.draw('ciudad-sube-graf', el => {
    const c = ciudad(); el.querySelectorAll('svg,.tip').forEach(n => n.remove()); if (!c) return;
    const R = c.cambio.map(d => ({t: new Date(d.fecha + 'T00:00:00Z'), f: d.fecha, v: d.cm})).filter(d => d.v !== null);
    const W = Math.max(300, el.clientWidth), H = 220, m = {t: 10, r: 10, b: 26, l: 44};
    const x = d3.scaleBand().domain(c.cambio.map(d => d.fecha)).range([m.l, W - m.r]).padding(0.15);
    const ext = d3.extent(R, d => d.v); const y = d3.scaleLinear().domain([Math.min(0, ext[0] || 0), Math.max(0, ext[1] || 0)]).nice().range([H - m.b, m.t]);
    const svg = d3.select(el).append('svg').attr('viewBox', `0 0 ${W} ${H}`).attr('height', H).attr('role', 'img').attr('aria-label', `Cambio diario del nivel en ${c.nombre}, últimos 60 días, en centímetros`);
    svg.append('g').attr('transform', `translate(${m.l},0)`).call(d3.axisLeft(y).ticks(5).tickSize(-(W - m.l - m.r)).tickFormat(d => d + ' cm')).call(g => g.select('.domain').remove()).call(g => g.selectAll('line').attr('stroke', 'var(--cds-chart-grid)'));
    const marcas = c.cambio.filter((d, i) => i % (W < 500 ? 15 : 10) === 0).map(d => d.fecha);
    svg.append('g').attr('transform', `translate(0,${H - m.b})`).call(d3.axisBottom(x).tickValues(marcas).tickFormat(dmc)).call(g => g.select('.domain').attr('stroke', 'var(--cds-chart-axis)'));
    svg.append('g').selectAll('rect').data(R).join('rect').attr('x', d => x(d.f)).attr('width', x.bandwidth())
      .attr('y', d => y(Math.max(0, d.v))).attr('height', d => Math.abs(y(d.v) - y(0))).style('fill', d => d.v >= 0 ? 'var(--color-warn)' : 'var(--cds-chart-muted)');
    const tip = d3.select(el).append('div').attr('class', 'tip').style('display', 'none');
    const mostrar = ev => { const [px] = d3.pointer(ev); const i = Math.floor((px - m.l) / x.step()); const d = c.cambio[Math.max(0, Math.min(c.cambio.length - 1, i))]; if (!d) return;
      tip.style('display', null).text(dmc(d.fecha) + ': ' + (d.cm == null ? 'sin dato' : (d.cm > 0 ? '+' : '') + d.cm + ' cm'));
      const lx = x(d.fecha) + 12; tip.style('left', Math.min(lx, W - 120) + 'px').style('top', m.t + 'px'); };
    svg.append('rect').attr('x', m.l).attr('y', m.t).attr('width', W - m.l - m.r).attr('height', H - m.t - m.b).attr('fill', 'transparent').style('touch-action', 'pan-y')
      .on('pointermove', mostrar).on('pointerdown', mostrar).on('pointerleave', ev => { if (ev.pointerType !== 'touch') tip.style('display', 'none'); });
  });

  // Perspectiva oficial
  dash.draw('ciudad-persp', el => {
    const D = datos(), c = ciudad(); el.replaceChildren(); if (!D || !c) return;
    const lk = (href, t) => Object.assign(document.createElement('a'), {href, target: '_blank', rel: 'noopener', textContent: t});
    el.append(Object.assign(document.createElement('b'), {textContent: 'IV Foro Hidroclimático (DMH, 10–11/12): '}),
      `máximo entre ${f2(c.iv_foro.min_m)} y ${f2(c.iv_foro.max_m)} m entre diciembre y febrero, sin fecha de pico, tomando 2015 como año parecido (nivel al 10/12: ${f2(c.iv_foro.nivel_al_10_12_m)} m; `, lk(D.iv_foro.url, 'informe final, tabla 1'), '). ',
      Object.assign(document.createElement('b'), {textContent: 'Mesa Técnica Hidroclimática (16/12): '}),
      ...(c.mesa_m == null ? ['no dio un número para ' + c.nombre + '.'] : [`hasta ${f2(c.mesa_m)} m, "${D.mesa.cita}", sin fecha (`, lk(D.mesa.url, 'RCC'), ').']),
      ' Son referencias oficiales aparte: no salen de este sitio.');
  });

  window.addEventListener('popstate', () => { actual = leer(); redibujar(); });
})();
