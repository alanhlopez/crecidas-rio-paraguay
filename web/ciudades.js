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
      b.addEventListener('click', () => { actual = k; guardar(k); redibujar(); document.dispatchEvent(new CustomEvent('rp:ciudad')); }); return b; }));
  });
  dash.draw('ciudad-tit', el => { el.textContent = NOMBRE[actual]; });

  const u2 = v => v == null ? 'sin dato' : f2(v);   // umbral que el boletín no trae: no se estima
  const NOMU = [['P85', 'Vigilancia'], ['P90', 'Alerta'], ['P95', 'Crítico'], ['P99', 'Desastre']];
  const fila = (k, v, nota) => { const d = document.createElement('div'); d.className = 'card tile';
    const a = document.createElement('div'); a.className = 'k'; a.textContent = k; const b = document.createElement('div'); b.className = 'v'; b.textContent = v; d.append(a, b);
    if (nota) { const n = document.createElement('div'); n.className = 'k'; n.textContent = nota; d.append(n); } return d; };
  // "Categoría que prevé la DMH": se oculta cuando el boletín tiene más de 7 días (su pronóstico diario llega a 7) o cuando el nivel
  // medido ya superó el máximo previsto (23/12/2026: el boletín del 17/12 preveía menos de lo que ya marcaban las cuatro ciudades)
  const prevVigente = c => { if (!c.boletin_emision) return true;
    const hoy = new Intl.DateTimeFormat('en-CA', {timeZone: 'America/Asuncion'}).format(new Date());
    if ((Date.parse(hoy) - Date.parse(c.boletin_emision)) / 864e5 > 7) return false;
    return !(c.prevista_maximo_m != null && c.nivel_m > c.prevista_maximo_m); };
  dash.draw('ciudad-tiles', el => {
    const c = ciudad(); if (!c) { el.textContent = dash.data('ciudades').status === 'loading' ? '' : dash.ERROR_CARGA; return; }
    const cd = c.cambio_diario_cm;
    el.replaceChildren(fila(`Nivel (${dmc(c.fecha)})`, f2(c.nivel_m) + ' m'),
      fila('Cambio en el día', cd == null ? '—' : (cd > 0 ? '+' : '') + cd + ' cm'),
      fila('Categoría con el nivel de hoy', c.categoria || 'sin dato', c.categoria ? `Umbrales P85 / P90 / P95 / P99: ${NOMU.map(([p]) => u2(c.umbrales[p])).join(' / ')} m`
        : 'Falta un umbral en el boletín de la DMH para decidirla; no se estima.'),
      ...(prevVigente(c) ? [fila('Categoría que prevé la DMH', c.categoria_prevista || 'sin dato', c.categoria_prevista ? `Boletín del ${dmc(c.boletin_emision)}: máximo ${f2(c.prevista_maximo_m)} m el ${dmc(c.prevista_fecha_maximo)}` : 'Sin boletín de pronóstico vigente.')] : []));
  });
  dash.draw('ciudad-cat', el => {
    const D = datos(); if (!D) { el.textContent = ''; return; }
    const c = ciudad();
    el.textContent = `Categorías y umbrales del ${c ? c.umbrales_fuente : D.informe.fuente}: Normal por debajo del P85, Vigilancia del P85 al P90, Alerta del P90 al P95, Crítico del P95 al P99 y Desastre desde el P99`
      + (c && Object.values(c.umbrales).some(v => v == null) ? ` (el boletín no trae el ${NOMU.filter(([p]) => c.umbrales[p] == null).map(([p]) => p).join(' ni el ')} de ${c.nombre})` : '') + '. '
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
    window.RP_grafEpoca(el, R, S, NOMU.filter(([p]) => U[p] != null).map(([p, n]) => [U[p], `${n} (${p})`]),
      {sinEtiquetaChico: S.slice(1).map(s => s.k), umbralesEnLeyendaChico: true, aria: `Nivel del río en ${c.nombre} por fecha del año, de septiembre a agosto: lo habitual, la mediana y el máximo de cada día desde ${c.desde}, la temporada 2026-27 y sus crecidas de referencia ${c.referencias.join(', ')}`});
  });
  dash.draw('ciudad-ley', el => {
    const c = ciudad(); if (!c) { el.replaceChildren(); return; }
    const it = (sw, t) => { const s = document.createElement('span'); const i = document.createElement('i'); i.className = 'sw'; Object.assign(i.style, sw); s.append(i, t); return s; };
    el.replaceChildren(...series(c).map(s => it({background: s.color}, s.nombre)),
      it({height: '10px', background: 'var(--cds-chart-muted)', opacity: '.3'}, 'Lo habitual: 8 de cada 10 años (percentil 10 a 90)'),
      it({backgroundImage: 'repeating-linear-gradient(90deg,var(--cds-text-secondary) 0 4px,transparent 4px 7px)'}, 'Mediana de cada día'),
      it({background: 'var(--color-fg)', opacity: '.7'}, 'Máximo de cada día (el año, al pasar el cursor)'),
      it({background: 'var(--cds-chart-reference)'}, 'Umbrales de la DMH: ' + NOMU.map(([p, n]) => `${n} (${p}) ${u2(c.umbrales[p])}`).join(', ') + ' m'));
  });
  dash.draw('ciudad-epoca-nota', el => {
    const c = ciudad(); if (!c) { el.textContent = ''; return; }
    const [a, b] = c.anios_por_fecha;
    el.textContent = `Nivel diario en ${c.nombre} (DMH) por fecha del año, de septiembre a agosto. Lo habitual, la mediana y el máximo salen de los años ${c.desde} a agosto de 2026, sin la temporada actual: `
      + (a === b ? `${a} años por fecha` : `entre ${a} y ${b} años por fecha`) + ', según cuántos tienen dato ese día. Los días sin dato no se rellenan y el 29 de febrero se deja afuera. '
      + `Las crecidas de referencia son las tres temporadas con el pico más alto en este puerto (${c.referencias.join(', ')}). `
      + (c.excluidos.length ? 'Fuera de la base, por dudosos: ' + c.excluidos.join('; ') + '. ' : '')
      + ((c.faltan_2026_27 || []).length ? 'A la temporada 2026-27 le faltan datos de la DMH: ' + c.faltan_2026_27.map(t => t.desde === t.hasta ? dmc(t.desde) : `del ${dmc(t.desde)} al ${dmc(t.hasta)}`).join(', ') + ' (la línea queda cortada).' : '');
  });

  // ¿Cuánto sube por día?
  dash.draw('ciudad-sube', el => {
    const c = ciudad(); if (!c) { el.textContent = ''; return; }
    const t = (v) => v == null ? '—' : (v >= 0 ? 'subió ' : 'bajó ') + f1(Math.abs(v)) + ' cm por día';
    el.textContent = c.media7_cm == null ? `Faltan días con dato para el promedio de la última semana (al ${dmc(c.fecha)}).`
      : `En los últimos 7 días (al ${dmc(c.fecha)}) ${t(c.media7_cm)} en promedio; la semana anterior, ${c.media7_anterior_cm == null ? 'sin dato completo' : t(c.media7_anterior_cm).replace(' por día', '')}.`
      + (c.cambio && c.cambio.length ? ' ' + window.RP.ultimoDia(c.cambio.map(d => ({f: d.fecha, d: d.cm}))) : '');
  });
  // Igual que "¿Cuánto sube por día?" de Asunción (delta.js): barras azules si subió y grises si bajó, línea del promedio de 7 días,
  // línea del 0 y el mismo cuadro al pasar el cursor o tocar. Los días sin dato quedan en blanco.
  dash.draw('ciudad-sube-graf', el => {
    const c = ciudad(); el.querySelectorAll('svg,.tip').forEach(n => n.remove()); if (!c) return;
    const R = c.cambio.map(d => ({f: d.fecha, d: d.cm, m: d.m7 == null ? null : d.m7, n: d.nivel}));
    const W = Math.max(300, el.clientWidth), H = W < 500 ? 380 : Math.max(320, Math.min(420, W * 0.5)), m = {t: 30, r: 14, b: 40, l: 46};
    const x = d3.scaleBand().domain(R.map(d => d.f)).range([m.l, W - m.r]).paddingInner(0.2), xc = f => x(f) + x.bandwidth() / 2;
    const vals = [0, ...R.map(d => d.d), ...R.map(d => d.m)].filter(v => v !== null);
    const y = d3.scaleLinear().domain([Math.min(-5, d3.min(vals)), Math.max(10, d3.max(vals))]).nice().range([H - m.b, m.t]);
    const svg = d3.select(el).append('svg').attr('viewBox', `0 0 ${W} ${H}`).attr('height', H).attr('role', 'img')
      .attr('aria-label', `Cambio diario del nivel en ${c.nombre}, últimos 60 días, en centímetros, con el promedio de 7 días`);
    const step = W < 500 ? 15 : 10, marcas = R.filter((d, i) => i % step === 0).map(d => d.f);
    svg.append('g').attr('transform', `translate(0,${H - m.b})`).call(d3.axisBottom(x).tickValues(marcas).tickSize(4).tickFormat(dmc))
      .call(g => g.select('.domain').remove()).call(g => g.selectAll('line').attr('stroke', 'var(--cds-chart-axis)'));
    svg.append('g').attr('transform', `translate(${m.l},0)`).call(d3.axisLeft(y).ticks(6).tickSize(-(W - m.l - m.r)).tickFormat(d => d + ' cm'))
      .call(g => g.select('.domain').remove()).call(g => g.selectAll('line').attr('stroke', 'var(--cds-chart-grid)'));
    svg.append('g').selectAll('rect').data(R.filter(d => d.d !== null)).join('rect').attr('x', d => x(d.f)).attr('width', x.bandwidth())
      .attr('y', d => y(Math.max(0, d.d))).attr('height', d => Math.abs(y(d.d) - y(0))).style('fill', d => d.d > 0 ? dash.colors[0] : 'var(--cds-chart-muted)');
    svg.append('line').attr('x1', m.l).attr('x2', W - m.r).attr('y1', y(0)).attr('y2', y(0)).attr('stroke', 'var(--color-fg)').attr('stroke-width', 1.2);
    svg.append('text').attr('x', m.l).attr('y', 14).style('fill', 'var(--color-fg-muted)').text(W < 500 ? 'Sobre el 0 sube; debajo, baja' : 'Sobre la línea del 0, el río sube; debajo, baja');
    svg.append('path').attr('d', d3.line().defined(d => d.m !== null).x(d => xc(d.f)).y(d => y(d.m))(R)).attr('fill', 'none').style('stroke', 'var(--color-fg)').attr('stroke-width', 2.5);
    const tip = d3.select(el).append('div').attr('class', 'tip').style('display', 'none');
    const guia = svg.append('line').attr('y1', m.t).attr('y2', H - m.b).attr('stroke', 'var(--cds-chart-axis)').style('display', 'none');
    const fdl = s => { const [a, b, d] = s.split('-'); return (+d) + '/' + (+b) + '/' + a; };
    const mostrar = ev => {
      const [px] = d3.pointer(ev); const i = Math.max(0, Math.min(R.length - 1, Math.round((px - m.l) / x.step() - 0.5))); const p = R[i]; if (!p) return;
      guia.style('display', null).attr('x1', xc(p.f)).attr('x2', xc(p.f));
      tip.style('display', null).selectAll('*').remove();
      tip.append('b').text(fdl(p.f));
      tip.append('div').text(p.d === null ? 'Cambio del día: sin dato' : `Cambio del día: ${p.d > 0 ? '+' : ''}${p.d} cm`);
      tip.append('div').text(p.m === null ? 'Promedio 7 días: sin dato' : `Promedio 7 días: ${p.m > 0 ? '+' : ''}${f1(p.m)} cm`);
      if (p.n !== null) tip.append('div').text('Nivel: ' + f2(p.n) + ' m');
      const tw = tip.node().offsetWidth; let lx = xc(p.f) + 12; if (lx + tw > W) lx = xc(p.f) - tw - 12;
      tip.style('left', Math.max(0, lx) + 'px').style('top', m.t + 'px');
    };
    svg.append('rect').attr('x', m.l).attr('y', m.t).attr('width', W - m.l - m.r).attr('height', H - m.t - m.b).attr('fill', 'transparent').style('touch-action', 'pan-y')
      .on('pointermove', mostrar).on('pointerdown', mostrar)
      .on('pointerleave', ev => { if (ev.pointerType === 'touch') return; tip.style('display', 'none'); guia.style('display', 'none'); });
  });

  // Perspectiva oficial
  dash.draw('ciudad-persp', el => {
    const D = datos(), c = ciudad(); el.replaceChildren(); if (!D || !c) return;
    const lk = (href, t) => Object.assign(document.createElement('a'), {href, target: '_blank', rel: 'noopener', textContent: t});
    el.append(Object.assign(document.createElement('b'), {textContent: 'IV Foro Hidroclimático (DMH, 10–11/12): '}),
      `máximo entre ${f2(c.iv_foro.min_m)} y ${f2(c.iv_foro.max_m)} m entre diciembre y febrero, sin fecha de pico, tomando 2015 como año parecido (nivel al 10/12: ${f2(c.iv_foro.nivel_al_10_12_m)} m; `, lk(D.iv_foro.url, 'informe final, tabla 1'), '). ',
      ...(() => { const O = window.RP_ofi && window.RP_ofi(actual);
        return O ? window.RP_ofiNodos(O, window.RP_ofiValores(O, c.nombre))
          : [Object.assign(document.createElement('b'), {textContent: 'Mesa Técnica Hidroclimática (16/12): '}),
            ...(c.mesa_m == null ? ['no dio un número para ' + c.nombre + '.'] : [`hasta ${f2(c.mesa_m)} m, "${D.mesa.cita}", sin fecha (`, lk(D.mesa.url, 'RCC'), ').'])]; })(),
      ' Son referencias oficiales aparte: no salen de este sitio.');
  });

  window.addEventListener('popstate', () => { actual = leer(); redibujar(); document.dispatchEvent(new CustomEvent('rp:ciudad')); });
})();
