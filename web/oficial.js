// oficial.js — pronóstico oficial más reciente por puerto, de referencias_oficiales.json (entradas tipo 'pronostico', por
// ejemplo el pronóstico hidrológico oficial del 21/12/2026, DMH/DINAC). Lo usan corto.js, ciudades.js, ciudades_proy.js y aviso_record.js.
// Vale hasta su fecha de validez ('fecha'); después no se muestra. Reemplaza en los gráficos a los anteriores (Mesa Técnica del
// 16/12 y boletín de la DMH del 17/12) cuando su emisión es más reciente.
(function(){
  const hoy = () => new Intl.DateTimeFormat('en-CA', {timeZone: 'America/Asuncion'}).format(new Date());
  const lista = () => { const a = dash.data('ref_oficial'); return a.status === 'ok' && Array.isArray(a.data) ? a.data : []; };
  // Solo entradas con valor para ese puerto (23/12: la fila de Pilar no se lee; Pilar sigue con el del 21/12 y un aviso).
  // forma 'pico' (desde el 23/12): pico probable entre pico_desde y fecha, con más probable (nivel_m) y bajo/alto (rango_m).
  const dm = s => { const [, m, d] = s.split('-'); return (+d) + '/' + (+m); };
  const conValor = k => lista().filter(d => d.tipo === 'pronostico' && d.puertos && d.puertos[k] && d.puertos[k].nivel_m != null)
    .sort((a, b) => (a.emision < b.emision ? 1 : -1));
  window.RP_ofi = k => {
    const todos = conValor(k), r = todos.find(d => d.fecha >= hoy()); if (!r) return null;
    const ant = todos.find(d => d.emision < r.emision && (r.reemplaza || []).includes(d.id));   // el que reemplaza, para decir qué daba
    const sinLeer = lista().find(d => d.tipo === 'pronostico' && d.emision > r.emision && d.puertos && d.puertos[k] && d.puertos[k].nivel_m == null);
    return Object.assign({id: r.id, emision: r.emision, fecha: r.fecha, pico_desde: r.pico_desde || null, fuente: r.fuente, texto: r.texto, url: r.url,
      etiqueta: r.etiqueta || 'Oficial', titulo: r.titulo, presentacion: r.presentacion, fuentes: r.fuentes || []}, r.puertos[k],
      {anterior: ant ? {emision: ant.emision, fecha: ant.fecha, nivel_m: ant.puertos[k].nivel_m} : null,
       sin_leer: sinLeer ? `Hay un pronóstico oficial más nuevo (${dm(sinLeer.emision)}) cuyo valor para ${r.puertos[k].nombre} no se pudo leer.` : null});
  };
  // Valores del puerto en texto: pico (franja de fechas) o valor a una fecha; más lo que daba el anterior y avisos
  window.RP_ofiValores = (O, lugar) => {
    const f2 = window.RP.f2;
    const v = O.pico_desde
      ? `pico de ${f2(O.nivel_m)} m en ${lugar} (más probable` + (O.rango_m ? `; bajo ${f2(O.rango_m[0])} m, alto ${f2(O.rango_m[1])} m` : '') + `) entre el ${dm(O.pico_desde)} y el ${dm(O.fecha)}`
      : `${f2(O.nivel_m)} m en ${lugar} al ${dm(O.fecha)}` + (O.rango_m ? ` (rango ${f2(O.rango_m[0])}–${f2(O.rango_m[1])} m)` : '');
    return v + (O.nota ? `; ${O.nota}` : '') + '.' + (O.anterior ? ` El pronóstico oficial del ${dm(O.anterior.emision)} daba ${f2(O.anterior.nivel_m)} m al ${dm(O.anterior.fecha)}.` : '')
      + (O.sin_leer ? ' ' + O.sin_leer : '');
  };
  // Dibujo en un gráfico d3 (corto.js y ciudades_proy.js). Pico: franja entre pico_desde y fecha, de bajo a alto, con una línea en el
  // más probable; si el gráfico termina antes, se corta en el borde (→); si termina antes de que empiece, una marca en el borde.
  // Punto: como antes (punto con fecha y rango). Devuelve {x, y, fuera} para ubicar la etiqueta.
  window.RP_ofiDibujar = (svg, O, x, y, xBorde) => {
    const V = '#7c3aed', tf = x.domain()[1], py = y(O.nivel_m);
    const flecha = () => svg.append('path').attr('d', `M${xBorde - 8},${py - 6} L${xBorde},${py} L${xBorde - 8},${py + 6}`).style('fill', 'none').style('stroke', V).attr('stroke-width', 2);
    if (O.pico_desde) { const t0 = new Date(O.pico_desde + 'T00:00:00Z'), t1 = new Date(O.fecha + 'T00:00:00Z');
      if (t0 > tf) { flecha(); return {x: xBorde, y: py, fuera: true}; }
      const xa = x(t0), xb = t1 <= tf ? x(t1) : xBorde, r = O.rango_m || [O.nivel_m, O.nivel_m];
      svg.append('rect').attr('x', xa).attr('width', Math.max(2, xb - xa)).attr('y', y(r[1])).attr('height', Math.max(2, y(r[0]) - y(r[1]))).style('fill', V).attr('opacity', 0.16);
      svg.append('rect').attr('x', xa).attr('width', Math.max(2, xb - xa)).attr('y', y(r[1])).attr('height', Math.max(2, y(r[0]) - y(r[1]))).style('fill', 'none').style('stroke', V).attr('stroke-width', 1);
      svg.append('line').attr('x1', xa).attr('x2', xb).attr('y1', py).attr('y2', py).style('stroke', V).attr('stroke-width', 2.5);
      return {x: xb, y: y(r[1]), fuera: t1 > tf}; }
    const tm = new Date(O.fecha + 'T00:00:00Z'), dentro = tm <= tf, px = dentro ? x(tm) : xBorde;
    if (dentro && O.rango_m) { svg.append('line').attr('x1', px).attr('x2', px).attr('y1', y(O.rango_m[0])).attr('y2', y(O.rango_m[1])).style('stroke', V).attr('stroke-width', 1.5);
      for (const v of O.rango_m) svg.append('line').attr('x1', px - 4).attr('x2', px + 4).attr('y1', y(v)).attr('y2', y(v)).style('stroke', V).attr('stroke-width', 1.5); }
    if (dentro) svg.append('circle').attr('cx', px).attr('cy', py).attr('r', 5).style('fill', V).style('stroke', 'var(--color-panel)').attr('stroke-width', 1.5); else flecha();
    return {x: px, y: Math.min(py, dentro && O.rango_m ? y(O.rango_m[1]) : py), fuera: !dentro};
  };
  // Etiqueta corta del gráfico
  window.RP_ofiEtiqueta = (O, chico, fuera) => { const f2 = window.RP.f2, pre = chico ? O.etiqueta + ': ' : `${O.etiqueta} (${dm(O.emision)}): `;
    return pre + (O.pico_desde ? `pico ${f2(O.nivel_m)} m` + (chico ? '' : (O.rango_m ? ` (${f2(O.rango_m[0])}–${f2(O.rango_m[1])})` : '') + `, ${dm(O.pico_desde)}–${dm(O.fecha)}`) : f2(O.nivel_m) + ' m el ' + dm(O.fecha)) + (fuera ? ' →' : ''); };
  // Leyenda
  window.RP_ofiLeyenda = O => `Pronóstico oficial (${O.etiqueta}, ${dm(O.emision)}): ` + (O.pico_desde ? `franja del pico (${dm(O.pico_desde)}–${dm(O.fecha)}), de bajo a alto, con el más probable` : 'punto con fecha' + (O.rango_m ? ' y rango' : ''));
  // Texto de la referencia: título, quién lo difundió, los valores del puerto, las fuentes (con enlace si lo hay) y qué reemplaza
  window.RP_ofiNodos = (O, valores) => {
    const lk = (href, t) => Object.assign(document.createElement('a'), {href, target: '_blank', rel: 'noopener', textContent: t});
    const fs = O.fuentes.flatMap((f, i, a) => [f.url ? lk(f.url, f.nombre) : f.nombre, i < a.length - 1 ? '; ' : '']);
    return [Object.assign(document.createElement('b'), {textContent: (O.titulo || 'Pronóstico oficial') + ', '}), (O.presentacion || '') + ' ', valores + ' ',
      ...(fs.length ? ['Fuentes: ', ...fs, '. '] : []), ...(O.texto ? [O.texto + ' '] : [])];
  };
  // ¿Hay un pronóstico oficial más nuevo que una emisión dada (AAAA-MM-DD) para ese puerto?
  window.RP_ofiMasNuevo = (k, emision) => { const o = window.RP_ofi(k); return !!(o && (!emision || o.emision > emision)); };
})();
