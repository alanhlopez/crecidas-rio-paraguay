// estado.js — textos que dependen de los datos (fechas, años) y marca de frases escritas a mano que dejaron de ser ciertas.
// Las condiciones de cada frase están en scripts/pipeline/estado.py (estado.json, afirmaciones.csv); en el HTML, data-afirma="<id>".
(function(){
  const {fdateLong, mesAnio, dm, f0} = window.RP;
  const filas = id => { const a = dash.data(id); return a.status === 'ok' ? (Array.isArray(a.data) ? a.data : (a.data && a.data.rows) || []) : []; };
  const est = () => filas('estado')[0] || null;
  const txt = (name, fn) => dash.draw(name, el => { const e = est(); const v = e ? fn(e) : null; el.textContent = v == null ? '—' : v; });
  // hora de Paraguay: UTC−3 fijo desde 2024 (se calcula a mano para no depender de la base de husos del navegador)
  const horaPy = utc => { const d = new Date(Date.parse(utc) - 3 * 3600e3); return isNaN(d) ? null : `${String(d.getUTCHours()).padStart(2, '0')}:${String(d.getUTCMinutes()).padStart(2, '0')}`; };
  txt('upd-fecha', e => { const h = e.actualizado_utc ? horaPy(e.actualizado_utc) : null; return h ? `${e.actualizado_texto}, a las ${h} (hora de Paraguay),` : e.actualizado_texto; });
  txt('upd-dmh', e => dm(e.dmh_asuncion_hasta));
  txt('upd-ana', e => dm(e.ana_hasta));
  txt('anio-fin', e => e.ultimo_anio);
  txt('dias-sin-dato', e => f0(+e.dias_sin_dato));
  txt('hoy-cruce', e => e.cruce_alerta_crecida_actual ? fdateLong(e.cruce_alerta_crecida_actual).replace(/ de \d{4}$/, '') : null);
  // fin del horizonte de los escenarios por análogos (240 días desde el último dato)
  dash.draw('proy-fin', el => { const r = filas('proy'); el.textContent = r.length ? mesAnio(r[r.length-1].fecha) : '—'; });
  // día de emisión de la proyección publicada (congelada)
  dash.draw('corto-emision', el => { const r = filas('corto').find(x => +x.dia === 0);
    // en el botón alcanza "—" (el aviso de arriba explica); en la frase, se dice que no se pudo cargar
    el.textContent = r ? dm(r.fecha) : dash.data('corto').status === 'error' && !el.closest('button') ? '— (no se pudo cargar la fecha; recargá la página)' : '—'; });
  // frases que dejaron de ser ciertas: se marcan (clase 'vieja') para que nadie las lea como actuales
  dash.draw('afirma', () => {
    for (const a of filas('afirmaciones')) {
      const ok = String(a.ok).toLowerCase() === 'true';
      document.querySelectorAll(`[data-afirma="${a.id}"]`).forEach(n => n.classList.toggle('vieja', !ok));
    }
  });
})();
