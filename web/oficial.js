// oficial.js — pronóstico oficial más reciente por puerto, de referencias_oficiales.json (entradas tipo 'pronostico', por
// ejemplo el pronóstico hidrológico oficial del 21/12/2026, DMH/DINAC). Lo usan corto.js, ciudades.js, ciudades_proy.js y aviso_record.js.
// Vale hasta su fecha de validez ('fecha'); después no se muestra. Reemplaza en los gráficos a los anteriores (Mesa Técnica del
// 16/12 y boletín de la DMH del 17/12) cuando su emisión es más reciente.
(function(){
  const hoy = () => new Intl.DateTimeFormat('en-CA', {timeZone: 'America/Asuncion'}).format(new Date());
  const lista = () => { const a = dash.data('ref_oficial'); return a.status === 'ok' && Array.isArray(a.data) ? a.data : []; };
  window.RP_ofi = k => {
    const r = lista().filter(d => d.tipo === 'pronostico' && d.puertos && d.puertos[k] && d.fecha >= hoy())
      .sort((a, b) => (a.emision < b.emision ? 1 : -1))[0];
    return r ? Object.assign({id: r.id, emision: r.emision, fecha: r.fecha, fuente: r.fuente, texto: r.texto, url: r.url, etiqueta: r.etiqueta || 'Oficial',
      titulo: r.titulo, presentacion: r.presentacion, fuentes: r.fuentes || []}, r.puertos[k]) : null;
  };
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
