// corto.js — sección "Proyección experimental": una sola vista con selector entre
//   'diaria' → la última proyección del registro diario (corto_ultima.json, dataset corto_hoy)
//   '8-12'   → la publicada el 8/12 (corto_proyeccion.json, dataset corto; congelada, con el nivel real encima)
// La vista va en el hash (#proyeccion=diaria | #proyeccion=8-12). Sin botones desde el 17/12/2026: a la del 8/12 se llega por el
// enlace debajo del gráfico (o un link compartido) y se vuelve con "Volver a la última proyección". El plazo se comparte entre vistas.
(function(){
  const {f2, f0, TH, dm} = window.RP;
  const fd = (s)=>{const [y,m,d]=s.split('-');return d+'/'+m+'/'+y;};
  const fdc = (s)=>{const [y,m,d]=s.split('-');return d+'/'+m;};
  const num = v => (v===null || v===undefined || v==='') ? null : +v;
  const filas = a => a.status === 'ok' ? (Array.isArray(a.data) ? a.data : (a.data && a.data.rows) || []) : [];

  // Parámetros de cada vista: fuente de datos, indicadores y si se dibuja el nivel real después de la emisión
  const VISTAS = {
    'diaria': { id: 'corto_hoy', ind: a => (a.json && a.json.indicadores) || [], seguimiento: false },
    '8-12':   { id: 'corto', ind: () => filas(dash.data('corto_ind')), seguimiento: true },
  };
  const leerHash = () => { const m = /(?:^#|&)proyeccion=([^&]+)/.exec(location.hash); const v = m && decodeURIComponent(m[1]); return v && VISTAS[v] ? v : null; };
  window.__hz = window.__hz || 7;
  window.__vista = leerHash() || 'diaria';

  const NAMES = ['corto','corto-ritmo-nota','corto-ref-oficial','corto-bt','corto-vista-txt','corto-ley-obs','corto-ley-central','corto-ley-amplio','corto-resumen-812','corto-ley-dmh','corto-ley-foro','corto-ley-mesa','ct-emi','ct-ult','ct-fecha','ct-proy','ct-dif','ct-tend','ct-err','ct-errp','ct-prob','ct-probw'];
  const marcar = () => {
    document.querySelectorAll('#corto-hz .mmodo').forEach(o => { const on = +o.dataset.h === window.__hz; o.classList.toggle('on', on); o.setAttribute('aria-pressed', String(on)); });
    document.querySelectorAll('#corto-vista .mmodo').forEach(o => { const on = o.dataset.vista === window.__vista; o.classList.toggle('on', on); o.setAttribute('aria-pressed', String(on)); });

    // Aclaración del plazo de 30 días (experimentos/correccion_ana/numeros_web.py con bt_v2_ana1.csv, la misma prueba de la tarjeta:
    // 406 fechas con el río > 5 m y subiendo, error medio 0,79 m contra 0,90 m de la persistencia, IC 95% de la diferencia −0,34 a +0,10 m)
    const av = document.getElementById('corto-aviso-30'); if (av) av.hidden = window.__hz !== 30;
  };
  const redibujar = () => { marcar(); for (const n of NAMES) dash.draw(n); };
  const ponerVista = (v, enHash) => {
    if (!VISTAS[v]) return; window.__vista = v;
    if (enHash) history.replaceState(null, '', '#proyeccion=' + v);
    redibujar();
  };
  document.querySelectorAll('#corto-hz .mmodo').forEach(b => b.addEventListener('click', () => { window.__hz = +b.dataset.h; redibujar(); }));
  document.querySelectorAll('#corto-vista .mmodo').forEach(b => b.addEventListener('click', () => ponerVista(b.dataset.vista, true)));
  window.addEventListener('hashchange', () => { const v = leerHash(); if (v && v !== window.__vista) { ponerVista(v, false);
    const h = document.getElementById('h-corto'); if (h) h.scrollIntoView({block: 'start'}); } });
  marcar();

  for (const n of ['sw-c1','sw-c4']) dash.draw(n, el => { el.style.color = dash.colors[0]; el.style.backgroundColor = n === 'sw-c4' ? dash.colors[0] : ''; });
  for (const n of ['sw-c2','sw-c3']) dash.draw(n, el => { el.style.background = dash.colors[0]; });

  // Filas de una proyección recortadas al plazo elegido (60 días antes de la emisión hasta el plazo)
  const prep = (id, hz) => {
    const a = dash.data(id), R = filas(a);
    if (!R.length) return { a, rows: [], obs: [], fut: [] };
    const rows = R.map(d=>({t:new Date(d.fecha+'T00:00:00Z'), f:d.fecha, dia:+d.dia, o:num(d.observado), p:num(d.prediccion), p05:num(d.p05), p20:num(d.p20), p80:num(d.p80), p95:num(d.p95)}))
      .filter(d => d.dia >= -60 && d.dia <= hz);
    return { a, rows, obs: rows.filter(d=>d.o!==null), fut: rows.filter(d=>d.dia>=0 && d.p!==null) };
  };
  const emision = id => { const r = filas(dash.data(id)).find(d => +d.dia === 0); return r ? { f: r.fecha, o: num(r.observado) } : null; };
  // Misma escala Y en las dos vistas para el plazo elegido (unión de ambas), así el gráfico no salta al cambiar de vista.
  // Si la vista congelada tiene nivel real posterior a la emisión, el techo deja al menos ESPACIO px sobre ese punto
  // para su etiqueta (se calcula igual para las dos vistas, con el alto del gráfico).
  const ESPACIO = 64;
  // Referencia oficial (IV Foro, DMH): rango del nivel MÁXIMO de la temporada, sin fecha. Separada de nuestro modelo.
  // Mesa Técnica: el pronóstico oficial vigente más reciente (oficial.js, desde el 21/12 con la DMH); si no hay, la estimación del 16/12
  const refMesa = () => { const o = window.RP_ofi && window.RP_ofi('asuncion');
    if (o) return {nivel_m: o.nivel_m, fecha: o.fecha, publicado: o.emision, rango_m: o.rango_m, nota: o.nota, fuente: o.fuente, texto: o.texto, url: o.url, nuevo: true};
    const a = dash.data('ref_oficial'); const r = a.status === 'ok' && Array.isArray(a.data) ? a.data.find(d => d.id === 'mesa_tecnica_2026_12_16') || null : null;
    return r ? Object.assign({}, r, {publicado: r.publicado || '2026-12-16'}) : null; };
  // IV Foro superado: el nivel registrado desde el 10/12 (última emisión diaria) ya pasó su máximo. Se calcula en cada carga.
  const foroSuperado = () => { const r = refOficial(), a = dash.data('corto_hoy'); if (!r || a.status !== 'ok') return false;
    const obs = (a.data || []).filter(d => d.fecha >= '2026-12-10' && d.observado != null).map(d => +d.observado);
    return obs.length > 0 && Math.max(...obs) > r.maximo_max_m; };
  // Boletín de pronóstico de la DMH (data/dmh_boletin.json): pronóstico diario a 7 días y rango al día 7; solo si tiene 7 días o menos
  const hoyPyB = () => new Intl.DateTimeFormat('en-CA', {timeZone: 'America/Asuncion'}).format(new Date());
  const dmhAsu = () => { const a = dash.data('dmh_boletin'); const b = a.status === 'ok' ? (a.json || a.data) : null; if (!b || !b.puertos || !b.puertos.asuncion) return null;
    if ((Date.parse(hoyPyB()) - Date.parse(b.emision)) / 864e5 > 7) return null;
    if (window.RP_ofiMasNuevo && window.RP_ofiMasNuevo('asuncion', b.emision)) return null;   // lo reemplaza un pronóstico oficial más nuevo
    const p = b.puertos.asuncion, e0 = new Date(b.emision + 'T00:00:00Z');
    return {emision: b.emision, maximo: p.maximo_m, fecha_maximo: p.fecha_maximo, rango7: p.rango_7d_m, pron7: p.pronostico_7d_m,
      serie: [{t: e0, v: p.nivel_actual_m}, ...p.diario.map((v, i) => ({t: new Date(e0.getTime() + (i + 1) * 864e5), v}))]}; };
  // ¿Un pronóstico oficial más nuevo (boletín DMH o Mesa Técnica vigente) ya prevé más que el máximo del IV Foro?
  const dmhPreveMas = () => { const r = refOficial(), B = dmhAsu(), q = refMesa(); return !!(r && ((B && B.maximo > r.maximo_max_m) || (q && q.nuevo && q.nivel_m > r.maximo_max_m))); };
  const refOficial = () => { const a = dash.data('ref_oficial'); const r = a.status === 'ok' && Array.isArray(a.data) ? a.data.find(d => d.id === 'iv_foro_2026') : null; return r || null; };
  const dominioY = (hz, alto) => {
    let lo = Infinity, hi = TH.cr + 0.3;
    for (const v of Object.values(VISTAS)) { const P = prep(v.id, hz); if (!P.rows.length) continue;
      lo = Math.min(lo, d3.min(P.obs, d=>d.o) ?? Infinity, d3.min(P.fut, d=>d.p05) ?? Infinity);
      hi = Math.max(hi, d3.max(P.fut, d=>d.p95) ?? -Infinity, d3.max(P.obs, d=>d.o) ?? -Infinity); }
    const ro = refOficial(); if (ro) hi = Math.max(hi, ro.maximo_max_m);
    const rm = refMesa(); if (rm) hi = Math.max(hi, rm.nivel_m, ...(rm.rango_m || []));
    const B = dmhAsu(); if (B) hi = Math.max(hi, ...B.serie.map(d => d.v), ...B.rango7);
    lo = Math.floor(lo); let top = Math.ceil(hi + 0.2);
    const ult = prep(VISTAS['8-12'].id, hz).obs.filter(d => d.dia > 0).pop();
    if (ult) while (top < ult.o + 10 && (top - ult.o) / (top - lo) * alto < ESPACIO) top++;
    return [lo, top];
  };

  // Indicadores (recuadros) de la vista y el plazo elegidos
  const indRow = () => { const v = VISTAS[window.__vista], a = dash.data(v.id);
    return { a, r: v.ind(a).find(d => +d.horizonte_dias === window.__hz) || null }; };
  const tile = (name, field, fmt) => dash.draw(name, el => {
    const {a, r} = indRow();
    el.textContent = a.status === 'ok' && r && r[field] != null && r[field] !== '' ? fmt(r[field]) : '—';
  });
  const probMostrada = p => Math.min(95, Math.max(5, +p));
  tile('ct-ult', 'ultimo_nivel_m', v => f2(+v));
  tile('ct-proy', 'nivel_proyectado_m', v => f2(+v));
  tile('ct-dif', 'diferencia_m', v => (+v > 0 ? '+' : '') + f2(+v));
  tile('ct-tend', 'tendencia', v => String(v).charAt(0).toUpperCase() + String(v).slice(1));
  tile('ct-err', 'error_medio_m', v => f2(+v));
  tile('ct-errp', 'error_persistencia_m', v => f2(+v));
  tile('ct-prob', 'prob_sobre_5_5_pct', v => f0(probMostrada(v)));
  dash.draw('ct-probw', el => { const {r} = indRow(); const p = r ? +r.prob_sobre_5_5_pct : null;
    el.textContent = p === null ? '' : p >= 95 ? 'más de' : p <= 5 ? 'menos de' : ''; });
  dash.draw('ct-fecha', el => { const {r} = indRow(); el.textContent = r ? fdc(r.fecha_final) : '—'; });
  dash.draw('ct-emi', el => { const e = emision(VISTAS[window.__vista].id); el.textContent = e ? dm(e.f) : '—'; });

  // Aviso de corrección (16/12/2026): las emisiones diarias del 10 al 15/12 se calcularon con las 9 estaciones de la ANA vacías.
  // Si la última emisión tiene version_ana (ya corregida): aviso discreto, hasta el 22/12/2026 inclusive (hora de Asunción);
  // desde el 23/12 no se muestra (la nota de Método queda). Si la última emisión NO tiene version_ana: aviso fuerte, sin
  // importar la fecha, con el rango de fechas hasta esa emisión.
  const AVISO_HASTA = Date.parse('2026-12-23T00:00:00-03:00');
  dash.draw('aviso-correccion', el => {
    const a = dash.data('corto_hoy'); if (a.status !== 'ok') { el.textContent = ''; el.hidden = true; return; }
    if (a.json && a.json.version_ana) {
      el.className = 'aviso-suave'; el.removeAttribute('role');
      if (Date.now() >= AVISO_HASTA) { el.textContent = ''; el.hidden = true; return; }
      el.hidden = false;
      el.textContent = 'Corrección del 16/12/2026: las proyecciones diarias del 10 al 15/12 se calcularon sin las estaciones de aguas arriba y quedaron bajas. Esta ya las incluye. Detalle en Método.';
      return; }
    el.className = 'aviso-fuerte'; el.setAttribute('role', 'alert'); el.hidden = false;
    const e = emision('corto_hoy'); const fin = e && e.f > '2026-12-15' ? e.f : '2026-12-15';
    el.textContent = 'Corrección en curso (16/12/2026): por un error técnico, las proyecciones diarias del 10 al ' + dm(fin)
      + ' se calcularon sin los datos de las estaciones de aguas arriba (Brasil) y probablemente quedaron bajas. Estamos corrigiéndolo. Para decisiones, seguí a la DMH y al SEN.'
      + ' Recalculada, la del 15/12 da 8,40 m para el 22/12 (rango 7,77–9,17), no 7,91.';
  });
  // Texto de la vista: con qué datos se emitió
  dash.draw('corto-vista-txt', el => {
    const v = window.__vista, a = dash.data(VISTAS[v].id), e = emision(VISTAS[v].id);
    if (a.status === 'loading') { el.textContent = '—'; return; }
    if (a.status === 'error') { el.textContent = dash.ERROR_CARGA; return; }
    if (!e) { el.textContent = v === 'diaria' ? 'Todavía no hay ninguna proyección diaria guardada. Se emite una cada vez que la DMH publica un dato nuevo de Asunción.' : 'No se pudo cargar la proyección publicada.'; return; }
    if (v === '8-12') {
      const volver = Object.assign(document.createElement('a'), {href: '#proyeccion=diaria', textContent: '← Volver a la última proyección'});
      el.replaceChildren(Object.assign(document.createElement('b'), {textContent: 'Estás viendo la proyección publicada el ' + dm(e.f) + '.'}),
        ' Se emitió con ' + f2(e.o) + ' m y no se recalcula: el nivel real que publica la DMH después se dibuja encima, para ver si acierta. ', volver);
      return; }
    el.replaceChildren('Emitida con datos al ', Object.assign(document.createElement('b'), {textContent: dm(e.f) + ' (' + f2(e.o) + ' m)'}),
      '. El modelo se corre de nuevo cada vez que la DMH publica un dato nuevo de Asunción; cada proyección queda guardada tal como salió y no se corrige después.');
    // Si la emisión salió sin Porto Murtinho o sin más de 3 estaciones de la ANA (corrección del 16/12/2026), se avisa
    const av = (a.meta || []).find(x => x.label === 'Aviso de entradas');
    if (av) el.append(' ', Object.assign(document.createElement('b'), {className: 'err', textContent: av.value}));
  });
  // Cautela con el dato del experimento 2 (data/processed/corto_subidas_nuevas.csv, generado por experimentos/lluvia/exportar_web.py)
  dash.draw('corto-subidas-txt', el => {
    const a = dash.data('corto_subidas');
    if (a.status === 'loading') { el.textContent = ''; return; }
    if (a.status === 'error') { el.textContent = ' (' + dash.ERROR_CARGA + ')'; return; }
    const r = filas(a).find(d => +d.horizonte_dias === 15);
    const e = r ? num(r.error_medio_m) : null, s = r ? num(r.sesgo_m) : null;
    const v = e === null ? '— (dato faltante)' : 'unos ' + e.toFixed(1).replace('.', ',') + ' m';
    const debajo = (e && s !== null && s < 0 && -s >= 0.9 * e) ? ', casi siempre quedándose corta' : '';
    el.textContent = ' Por eso, cuando empieza una subida nueva, no la ve venir: en la prueba con datos del pasado, cuando el río subió más de 1 m '
      + 'en los 10 días previos a la fecha proyectada, la proyección a 15 días erró en promedio ' + v + debajo + '.';
  });
  // Leyenda de los rangos: con los rangos recalibrados (emisiones desde el 14/12/2026) dice la cobertura medida en la
  // validación por bloques para la situación al emitir y el plazo elegido; si no, el texto anterior.
  const deCada10 = p => { const f = Math.floor(p / 10), r = p % 10; return r <= 3 ? `${f} de cada 10` : `${f} o ${f + 1} de cada 10`; };
  const SIT = {subida: 'subidas', bajada: 'bajadas', estable: 'días sin subida ni bajada marcada'};
  const leyRango = (campo, viejo, nombre) => el => {
    const {r} = indRow(); const p = r && window.__vista !== '8-12' ? num(r[campo]) : null;
    el.textContent = p === null ? viejo : `${nombre} (${deCada10(p)} veces a ${window.__hz} días, en ${SIT[r.situacion] || 'esta situación'})`;
  };
  dash.draw('corto-ley-central', leyRango('cobertura_central_pct', 'Rango central (la mitad de las veces)', 'Rango central'));
  dash.draw('corto-ley-amplio', leyRango('cobertura_amplio_pct', 'Rango amplio (7 u 8 de cada 10 veces)', 'Rango amplio'));
  dash.draw('corto-ritmo-nota', el => {
    const cfg = VISTAS[window.__vista], P = prep(cfg.id, window.__hz);
    el.textContent = window.__hz <= 7 && P.rows.length && ritmo(cfg, P.rows) ? 'La línea gris de puntos no es un pronóstico: muestra dónde estaría el río si siguiera subiendo igual que en la última semana (hasta el plazo elegido, máximo 7 días). En el pasado, este cálculo se pasó de largo cerca de los picos (unos 27 cm a 7 días); el modelo se equivocó menos en promedio.' : '';
    el.style.display = el.textContent ? '' : 'none';
  });
  dash.draw('corto-ref-oficial', el => {
    el.replaceChildren(); if (dash.data('ref_oficial').status === 'error') { el.textContent = dash.ERROR_CARGA; return; }
    const r = refOficial(), q = refMesa(); if (!r && !q) return;
    const lk = (href, t) => Object.assign(document.createElement('a'), {href, target: '_blank', rel: 'noopener', textContent: t});
    el.append(Object.assign(document.createElement('b'), {textContent: 'Perspectivas oficiales, aparte de nuestro modelo (no salen de él ni se mezclan con él). '}));
    if (q && q.nuevo) el.append(Object.assign(document.createElement('b'), {textContent: `Mesa Técnica Hidroclimática, pronóstico del ${dm(q.publicado)} (con la DMH): `}),
      `${f2(q.nivel_m)} m en Asunción al ${dm(q.fecha)}` + (q.rango_m ? ` (rango ${f2(q.rango_m[0])}–${f2(q.rango_m[1])} m)` : '') + (q.nota ? `; ${q.nota}` : '') +
      '. ' + (q.texto ? q.texto + ' ' : ''),
      ...(q.url ? ['(', lk(q.url, 'fuente'), '). '] : []));
    else if (q) el.append(Object.assign(document.createElement('b'), {textContent: 'Mesa Técnica Hidroclimática (16/12): '}),
      `${f2(q.nivel_m)} m en Asunción hacia el ${dm(q.fecha)}, "${q.cita}"; la proyección la presentaron técnicos de la Facultad de Ingeniería (`, lk(q.url, 'RCC'), ', ', lk(q.url_2, 'ADN Digital'), '). ');
    const B = dmhAsu();
    if (B) el.append(Object.assign(document.createElement('b'), {textContent: `DMH, boletín de pronóstico del ${dm(B.emision)}: `}),
      `${f2(B.pron7)} m en Asunción al ${dm(B.serie[7].t.toISOString().slice(0, 10))} (rango ${f2(B.rango7[0])}–${f2(B.rango7[1])} m); no incluye lluvias extremas ni el efecto de remanso en el tramo sur (`, lk((dash.data('dmh_boletin').json || dash.data('dmh_boletin').data).url, 'boletín'), '). ');
    if (r && !foroSuperado() && !(B && B.maximo > r.maximo_max_m) && q && q.nuevo && q.nivel_m > r.maximo_max_m) el.append(`El IV Foro (10–11/12) preveía un máximo de ${f2(r.maximo_min_m)}–${f2(r.maximo_max_m)} m; la Mesa Técnica ya prevé más en su pronóstico del ${dm(q.publicado)} (`, lk(r.url, 'informe final del IV Foro, tabla 1'), ').');
    else if (r && !foroSuperado() && B && B.maximo > r.maximo_max_m) el.append(`El IV Foro (10–11/12) preveía un máximo de ${f2(r.maximo_min_m)}–${f2(r.maximo_max_m)} m; la DMH ya prevé más en su boletín del ${dm(B.emision)} (`, lk(r.url, 'informe final del IV Foro, tabla 1'), ').');
    else if (r && foroSuperado()) el.append(`El IV Foro (10–11/12) preveía un máximo de ${f2(r.maximo_min_m)}–${f2(r.maximo_max_m)} m; el río ya lo superó (`, lk(r.url, 'informe final, tabla 1'), ').');
    else if (r) el.append(Object.assign(document.createElement('b'), {textContent: 'IV Foro Hidroclimático (DMH, 10–11/12): '}),
      `máximo entre ${f2(r.maximo_min_m)} y ${f2(r.maximo_max_m)} m entre diciembre y febrero, sin fecha de pico, tomando 2015 como año parecido (`, lk(r.url, 'informe final, tabla 1'), ').');
  });
  dash.draw('corto-ley-mesa', el => { const q = refMesa(); el.hidden = !q; if (q) el.lastChild.textContent = `Mesa Técnica Hidroclimática (${dm(q.publicado)}): punto con fecha` + (q.rango_m ? ' y rango' : ''); });
  dash.draw('corto-ley-foro', el => { el.hidden = foroSuperado() || dmhPreveMas(); });
  dash.draw('corto-ley-dmh', el => { const B = dmhAsu(); el.hidden = !B || window.__vista === '8-12'; if (B) el.lastChild.textContent = `DMH, ${dm(B.emision)}: pronóstico diario y rango al día 7`; });
  dash.draw('corto-ley-obs', el => { el.textContent = window.__vista === '8-12' ? 'Nivel registrado (DMH), también después de emitida la proyección' : 'Nivel registrado (DMH) hasta el día de emisión'; });

  // En la vista diaria: cómo va la del 8/12 a la fecha (último día con dato real), con enlace a esa vista
  // Seguimiento de la crecida en curso: error medio a 7 días de las proyecciones emitidas desde el cruce de 4,5 m
  // (registro_eval.csv: solo proyecciones guardadas el día que se emitieron o la publicada del 8/12; error_m = proyectado − real)
  dash.draw('corto-sesgo-crecida', el => {
    const a = dash.data('corto_eval'), c = dash.data('crecidas');
    if (a.status === 'loading' || c.status === 'loading') { el.textContent = ''; return; }
    if (a.status !== 'ok' || c.status !== 'ok') { el.textContent = dash.ERROR_CARGA; return; }
    const cur = c.data.find(d => d.estado === 'en curso'); if (!cur) { el.textContent = ''; return; }
    const v = a.data.filter(d => +d.horizonte_dias === 7 && d.emision >= cur.fecha_cruce_4_5m && d.error_m !== '' && d.error_m != null);
    if (!v.length) {
      const prox = a.data.filter(d => +d.horizonte_dias === 7 && d.emision >= cur.fecha_cruce_4_5m).map(d => d.fecha_objetivo).sort()[0];
      el.textContent = 'En esta crecida, todavía ninguna proyección llegó a los 7 días' + (prox ? ' (la primera se cumple el ' + dm(prox) + ').' : '.'); return; }
    const e = Math.round(100 * d3.mean(v, d => +d.error_m)), n = v.length, em = n === 1 ? 'emisión' : 'emisiones';
    el.textContent = e < 0 ? `En esta crecida, a 7 días, el modelo se quedó corto en promedio ${-e} cm (${n} ${em}).`
      : e > 0 ? `En esta crecida, a 7 días, el modelo se pasó en promedio ${e} cm (${n} ${em}).`
      : `En esta crecida, a 7 días, el modelo acertó en promedio (${n} ${em}).`;
  });
  dash.draw('corto-resumen-812', el => {
    if (window.__vista !== 'diaria') { el.hidden = false;
      el.replaceChildren(Object.assign(document.createElement('a'), {href: '#proyeccion=diaria', textContent: '← Volver a la última proyección'})); return; }
    const R = filas(dash.data('corto')), e = emision('corto');
    const u = R.filter(d => +d.dia > 0 && num(d.observado) !== null && num(d.prediccion) !== null).pop();
    if (!e) { el.hidden = true; return; }
    el.hidden = false;
    const ir = Object.assign(document.createElement('a'), {href: '#proyeccion=8-12', textContent: 'Ver el seguimiento de la del ' + dm(e.f) + ' →'});
    if (!u) { el.replaceChildren('La proyección publicada el ' + dm(e.f) + ' todavía no tiene ningún día con dato real para comparar. ', ir); return; }
    const o = +u.observado, p = +u.prediccion, cm = Math.round((o - p) * 100);
    const dif = cm === 0 ? 'lo mismo que lo proyectado' : Math.abs(cm) + ' cm ' + (cm > 0 ? 'por encima' : 'por debajo') + ' de lo proyectado';
    el.replaceChildren('La proyección publicada el ' + dm(e.f) + ' daba ' + f2(p) + ' m para el ' + dm(u.fecha) + '; el río marcó ' + f2(o) + ' m, ' + dif + '. ', ir);
  });

  // Escenario (no es un modelo): "si sigue al ritmo de la última semana" = nivel de hoy + subida media de los últimos 7 días × días,
  // hasta 7 días. Solo en "Última proyección" y solo si el río viene subiendo (d10 > 0,5 m, la definición del backtest).
  const ritmo = (cfg, rows) => {
    if (cfg.seguimiento) return null;
    const o = k => { const r = rows.find(d => d.dia === k); return r && r.o !== null ? r.o : null; };
    const h0 = o(0), h7 = o(-7), h10 = o(-10);
    if (h0 === null || h7 === null || h10 === null || h0 - h10 <= 0.5) return null;
    const t = (h0 - h7) / 7, e = rows.find(d => d.dia === 0);
    return d3.range(0, 8).map(k => ({t: new Date(e.t.getTime() + k * 864e5), v: h0 + t * k, k}));
  };
  // Un solo gráfico para las dos vistas: cambia la fuente, la fecha de emisión y si dibuja el real posterior
  let yaDesplazado = false;
  const dibujarProy = (el, cfg) => {
    const hz = window.__hz, P = prep(cfg.id, hz), a = P.a;
    el.querySelectorAll('svg,.tip,.err').forEach(n=>n.remove());
    if (a.status === 'loading') { el.textContent=''; return; }
    if (!P.fut.length || !P.obs.length) { el.textContent=''; const q=document.createElement('p');
      // "todavía no hay" solo si el archivo llegó bien y está vacío; si no se pudo leer, se dice eso
      const falta = cfg.id === 'corto_hoy' && a.status === 'ok';
      q.className = falta ? 'sub' : 'err';
      q.textContent = falta ? 'Todavía no hay una proyección diaria guardada para mostrar.' : dash.ERROR_CARGA; el.append(q); return; }
    el.textContent='';
    const {rows, obs, fut} = P;
    const W = Math.max(300, el.clientWidth), H = Math.max(320, Math.min(440, W*0.52));
    const m = {t:16, r:70, b:30, l:40};
    const x = d3.scaleUtc().domain(d3.extent(rows, d=>d.t)).range([m.l, W-m.r]);
    const y = d3.scaleLinear().domain(dominioY(hz, H-m.t-m.b)).range([H-m.b, m.t]);
    const svg = d3.select(el).append('svg').attr('viewBox',`0 0 ${W} ${H}`).attr('height',H).attr('role','img')
      .attr('aria-label',(cfg.seguimiento ? 'Proyección publicada el '+dm(rows.find(d=>d.dia===0).f)+', con el nivel real registrado después; ' : 'Última proyección diaria; ')+'nivel del río en los últimos 60 días y proyección experimental del modelo con su franja de error hasta '+hz+' días');
    svg.append('g').attr('transform',`translate(0,${H-m.b})`).call(d3.axisBottom(x).ticks(W<500?4:7).tickFormat(d3.utcFormat('%d/%m'))).call(g=>g.select('.domain').attr('stroke','var(--cds-chart-axis)'));
    svg.append('g').attr('transform',`translate(${m.l},0)`).call(d3.axisLeft(y).ticks(7).tickSize(-(W-m.l-m.r)).tickFormat(d=>d+' m')).call(g=>g.select('.domain').remove()).call(g=>g.selectAll('line').attr('stroke','var(--cds-chart-grid)'));
    [[TH.am,'alerta amarilla'],[TH.cr,'crítico'],[TH.ev,'evacuación']].filter(([v])=>v>=y.domain()[0] && v<=y.domain()[1]).forEach(([v,l])=>{
      svg.append('line').attr('x1',m.l).attr('x2',W-m.r).attr('y1',y(v)).attr('y2',y(v)).attr('stroke','var(--cds-chart-reference)').attr('stroke-dasharray','4 4');
      svg.append('text').attr('class','obst').attr('x',m.l+4).attr('y',y(v)-4).text(l+' '+f2(v)+' m'); });
    const ro = refOficial();
    if (ro && !foroSuperado() && !dmhPreveMas()) {   // franja horizontal en todo el ancho futuro, sin fecha de pico; no se dibuja si el río ya la superó o si la DMH ya prevé más
      const x0 = x(rows.find(d=>d.dia===0).t), x1 = W - m.r;
      svg.append('rect').attr('x', x0).attr('width', x1 - x0).attr('y', y(ro.maximo_max_m)).attr('height', y(ro.maximo_min_m) - y(ro.maximo_max_m))
        .style('fill', 'none').style('stroke', '#7c3aed').attr('stroke-width', 1).attr('stroke-dasharray', '4 4').attr('opacity', 0.45);
      svg.append('rect').attr('x', x0).attr('width', x1 - x0).attr('y', y(ro.maximo_max_m)).attr('height', y(ro.maximo_min_m) - y(ro.maximo_max_m)).style('fill', '#7c3aed').attr('opacity', 0.04);
      svg.append('text').attr('class','halo obst').attr('x', x0 - 4).attr('y', y(ro.maximo_min_m) + 14).attr('text-anchor', 'end').style('fill', '#7c3aed').attr('opacity', 0.75)
        .text(W < 560 ? 'IV Foro: 7,80–8,20' : 'IV Foro, 10–11/12: máximo 7,80–8,20 m (dic–feb)');
    }
    const rm = refMesa();
    if (rm) {   // Mesa Técnica (vigente: 21/12 con la DMH; si no, 16/12): un punto con fecha; si el plazo elegido no llega a esa fecha, una marca en el borde derecho
      const tm = new Date(rm.fecha + 'T00:00:00Z'), dentro = tm <= x.domain()[1], px = dentro ? x(tm) : W - m.r, py = y(rm.nivel_m);
      const txt = (W < 560 ? 'Mesa Técnica: ' : 'Mesa Técnica (' + dm(rm.publicado) + '): ') + f2(rm.nivel_m) + ' m el ' + dm(rm.fecha) + (dentro ? '' : ' →');
      if (dentro && rm.rango_m) { svg.append('line').attr('x1', px).attr('x2', px).attr('y1', y(rm.rango_m[0])).attr('y2', y(rm.rango_m[1])).style('stroke', '#7c3aed').attr('stroke-width', 1.5);
        for (const v of rm.rango_m) svg.append('line').attr('x1', px - 4).attr('x2', px + 4).attr('y1', y(v)).attr('y2', y(v)).style('stroke', '#7c3aed').attr('stroke-width', 1.5); }
      if (dentro) svg.append('circle').attr('cx', px).attr('cy', py).attr('r', 5).style('fill', '#7c3aed').style('stroke', 'var(--color-panel)').attr('stroke-width', 1.5);
      else svg.append('path').attr('d', `M${px - 8},${py - 6} L${px},${py} L${px - 8},${py + 6}`).style('fill', 'none').style('stroke', '#7c3aed').attr('stroke-width', 2);
      svg.append('text').attr('class', 'halo obst').attr('x', px - 9).attr('y', W < 560 ? py + 24 : py - 9).attr('text-anchor', 'end').style('fill', '#7c3aed').style('font-weight', 600).text(txt);   // en el celular, debajo del punto (arriba choca con "emitida")
    }
    const B = !cfg.seguimiento ? dmhAsu() : null;   // DMH: pronóstico diario (violeta) y rango al día 7, solo en la última proyección
    if (B) { const tf = x.domain()[1], Bv = B.serie.filter(d => d.t <= tf), r7 = B.serie[7] && B.serie[7].t <= tf ? B.serie[7] : null;
      if (Bv.length > 1) {
        svg.append('path').attr('d', d3.line().x(d=>x(d.t)).y(d=>y(d.v))(Bv)).attr('fill','none').style('stroke','#7c3aed').attr('stroke-width',2);
        for (const d of Bv.slice(1)) svg.append('circle').attr('cx', x(d.t)).attr('cy', y(d.v)).attr('r', 2.2).style('fill', '#7c3aed');
        if (r7) { const xr = x(r7.t); svg.append('line').attr('x1', xr).attr('x2', xr).attr('y1', y(B.rango7[0])).attr('y2', y(B.rango7[1])).style('stroke', '#7c3aed').attr('stroke-width', 1.5);
          for (const v of B.rango7) svg.append('line').attr('x1', xr - 4).attr('x2', xr + 4).attr('y1', y(v)).attr('y2', y(v)).style('stroke', '#7c3aed').attr('stroke-width', 1.5); }
        const u = Bv[Bv.length - 1];
        svg.append('text').attr('class','halo obst').attr('x', x(u.t) - 6).attr('y', y(u.v) + 16).attr('text-anchor', 'end').style('fill', '#7c3aed').style('font-weight', 600).text('DMH, ' + dm(B.emision)); } }
    const c0 = dash.colors[0];
    svg.append('path').attr('d', d3.area().x(d=>x(d.t)).y0(d=>y(d.p05)).y1(d=>y(d.p95))(fut)).style('fill',c0).attr('opacity',0.18);
    svg.append('path').attr('d', d3.area().x(d=>x(d.t)).y0(d=>y(d.p20)).y1(d=>y(d.p80))(fut)).style('fill',c0).attr('opacity',0.4);
    svg.append('path').attr('d', d3.line().x(d=>x(d.t)).y(d=>y(d.p))(fut)).attr('fill','none').style('stroke',c0).attr('stroke-width',2.5).attr('stroke-dasharray','7 5');
    const obsDib = cfg.seguimiento ? rows : rows.filter(d => d.dia <= 0);
    svg.append('path').attr('d', d3.line().defined(d=>d.o!==null).x(d=>x(d.t)).y(d=>y(d.o))(obsDib)).attr('fill','none').style('stroke','var(--color-warn)').attr('stroke-width',3);
    const em = rows.find(d=>d.dia===0) || obs[obs.length-1];
    const hoy = cfg.seguimiento ? obs[obs.length-1] : (obs.filter(d=>d.dia<=0).pop() || em);
    svg.append('line').attr('x1',x(em.t)).attr('x2',x(em.t)).attr('y1',m.t).attr('y2',H-m.b).style('stroke','var(--color-fg-muted)').attr('stroke-dasharray','2 3');
    svg.append('text').attr('class','halo obst').attr('x',x(em.t)-4).attr('y',m.t+10).attr('text-anchor','end').text(W < 560 ? 'emitida '+dm(em.f) : 'proyección emitida el '+dm(em.f)+' ('+f2(em.o)+' m)');
    svg.append('circle').attr('cx',x(hoy.t)).attr('cy',y(hoy.o)).attr('r',4).style('fill','var(--color-warn)');
    if (cfg.seguimiento && hoy.dia > 0) {
      // Etiqueta del último real: arriba a la izquierda del punto, por encima de la franja y de la línea, con línea guía
      const pr = rows.find(d=>d.dia===hoy.dia), px = x(hoy.t), py = y(hoy.o), lx = px - 14;
      const g = svg.append('g');
      const t = g.append('text').attr('class','halo').attr('x',lx).attr('text-anchor','end').style('fill','var(--color-warn)').style('font-weight','600');
      t.append('tspan').attr('x',lx).text('real '+fdc(hoy.f)+': '+f2(hoy.o)+' m');
      if (pr && pr.p!=null) t.append('tspan').attr('x',lx).attr('dy','1.2em').text('proyectado '+f2(pr.p)+' m');
      // Lo más alto de la franja y de la línea en todo el ancho que ocupa el texto (y un poco a la derecha del punto)
      const bb = t.node().getBBox(), x0 = lx - bb.width - 6, x1 = px + 10;
      const techo = d3.min(rows.filter(d => x(d.t) >= x0 && x(d.t) <= x1), d => Math.min(d.p95!=null ? y(d.p95) : Infinity, d.o!=null ? y(d.o) : Infinity)) ?? py;
      // Primero 20 px sobre la franja y la línea; si choca con el texto de un umbral o de la emisión, va justo debajo de ese
      // texto (si sigue quedando sobre la franja) o justo arriba
      const tope = Math.min(py, techo), obst = svg.selectAll('text.obst').nodes().map(n => n.getBBox());
      const choca = b => obst.find(o => o.x < lx && o.x + o.width > lx - bb.width && o.y < b && o.y + o.height > b - bb.height);
      let base = tope - 20;
      for (let i = 0, o; i < 4 && (o = choca(base)); i++) {
        const abajo = o.y + o.height + bb.height + 3, arriba = o.y - 3;
        base = (abajo <= tope - 6 && !choca(abajo)) ? abajo : arriba;
      }
      base = Math.max(base, m.t + bb.height);
      t.attr('transform', `translate(0,${base - bb.height - bb.y})`);
      g.insert('path','text').attr('d', `M${px},${py-5} L${px},${base-4} L${lx+4},${base-4}`).attr('fill','none').style('stroke','var(--color-warn)').attr('stroke-width',1);
    }
    const R7 = hz <= 7 ? ritmo(cfg, rows) : null;   // sigue al plazo elegido; con 15 y 30 días no se dibuja
    if (R7) { const vis = R7.filter(d => d.k <= hz);
      svg.append('path').attr('d', d3.line().x(d=>x(d.t)).y(d=>y(d.v))(vis)).attr('fill','none').style('stroke','var(--cds-chart-muted)').attr('stroke-width',1.5).attr('stroke-dasharray','2 4');
      const u = vis[vis.length-1], fp = fut[fut.length-1];
      // etiqueta al final de la línea; si queda pegada a la del modelo (mismo día), se corre hacia afuera
      let ly = y(u.v) + 4; const lm = y(fp.p) + 4;
      if (+u.t === +fp.t && Math.abs(ly - lm) < 32) ly = u.v >= fp.p ? lm - 32 : lm + 32;
      const tx = svg.append('text').attr('class','halo').attr('x', x(u.t) + 6).attr('y', ly).style('fill','var(--color-fg-muted)');
      tx.append('tspan').style('font-weight', 600).text(f2(u.v) + ' m');
      tx.append('tspan').attr('x', x(u.t) + 6).attr('dy', '1.2em').style('font-size', '11px').text('si sigue igual'); }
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
        const o = (cfg.seguimiento || r.dia <= 0) ? r.o : null;
        rule.style('display',null).attr('x1',x(r.t)).attr('x2',x(r.t));
        tip.style('display',null).selectAll('*').remove();
        tip.append('b').text(fd(r.f));
        if (o!==null) tip.append('div').text('Registrado: '+f2(o)+' m');
        if (r.dia>0) { tip.append('div').text('Proyección: '+f2(r.p)+' m'); tip.append('div').text('Rango central: '+f2(r.p20)+' a '+f2(r.p80)+' m'); tip.append('div').text('Rango amplio: '+f2(r.p05)+' a '+f2(r.p95)+' m');
          if (o!==null) tip.append('div').text('Real menos proyectado: '+(o-r.p>0?'+':'')+f2(o-r.p)+' m'); }
        const tw = tip.node().offsetWidth; let lx = x(r.t)+12; if (lx+tw > W) lx = x(r.t)-tw-12;
        tip.style('left', Math.max(0,lx)+'px').style('top', m.t+'px');
      })
      .on('pointerleave', () => { tip.style('display','none'); rule.style('display','none'); });
    // Link directo a una vista: llevar la sección a la pantalla una vez que la página terminó de dibujarse
    if (!yaDesplazado && leerHash()) { yaDesplazado = true; setTimeout(() => document.getElementById('sec-corto').scrollIntoView(), 0); }
  };
  dash.draw('corto', el => dibujarProy(el, VISTAS[window.__vista]));

  dash.draw('corto-bt', el => {
    const a = dash.data('corto_bt');
    el.querySelectorAll('svg,.tip,.err').forEach(n=>n.remove());
    if (a.status === 'loading') { el.textContent=''; return; }
    if (a.status !== 'ok') { el.textContent=''; const q=document.createElement('p'); q.className='err'; q.textContent=dash.ERROR_CARGA; el.append(q); return; }
    if (!a.data.length) { el.textContent='—'; return; }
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
    if (a.status === 'error') { tb.replaceChildren(window.RP.filaError(7)); return; }
    if (a.status !== 'ok') { tb.replaceChildren(); return; }
    const nom = {persistencia:'Se queda igual', climatologia:'Climatología', ridge:'Regresión lineal (ridge)', lightgbm:'LightGBM', lgbm_asuncion:'LightGBM solo Asunción (versión 1)', lgbm_aguas_arriba:'LightGBM + aguas arriba (elegido)', lgbm_aguas_arriba_oni:'LightGBM + aguas arriba + El Niño'};
    tb.replaceChildren(...a.data.map(r => {
      const tr = document.createElement('tr'); if (r.modelo === 'lgbm_aguas_arriba') tr.style.fontWeight = '600';
      for (const c of [r.regimen, r.horizonte_dias, nom[r.modelo] || r.modelo, f2(+r.mae_m), f2(+r.rmse_m), f2(+r.bias_m), window.RP.f0(+r.n)]) { const td = document.createElement('td'); td.textContent = c; tr.append(td); }
      return tr; }));
  });
})();
