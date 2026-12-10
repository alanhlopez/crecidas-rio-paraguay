// estado.js — textos que dependen de los datos (fechas, años) y marca de frases escritas a mano que dejaron de ser ciertas.
// Las condiciones de cada frase están en scripts/pipeline/estado.py (data/processed/estado.json); en el HTML, data-afirma="<id>".
(function(){
  const {fdateLong, mesAnio, dm, f0} = window.RP;
  const est = () => { const a = dash.data('estado'); return a.status === 'ok' && a.data && !Array.isArray(a.data) ? a.data : null; };
  const txt = (name, fn) => dash.draw(name, el => { const e = est(); if (e) { const v = fn(e); if (v != null) el.textContent = v; } });
  txt('upd-fecha', e => e.actualizado_texto);
  txt('upd-dmh', e => dm(e.dmh_asuncion_hasta));
  txt('upd-ana', e => dm(e.ana_hasta));
  txt('dias-sin-dato', e => f0(e.dias_sin_dato));
  txt('hoy-cruce', e => e.cruce_alerta_crecida_actual ? fdateLong(e.cruce_alerta_crecida_actual).replace(/ de \d{4}$/, '') : null);
  dash.draw('anio-fin', el => { const e = est(); if (!e) return; el.textContent = e.ultimo_anio;
    document.title = 'Crecidas del río Paraguay en Asunción (' + e.primer_anio + '–' + e.ultimo_anio + ')'; });
  // fin del horizonte de los escenarios por análogos (240 días desde el último dato)
  dash.draw('proy-fin', el => { const a = dash.data('proy'); if (a.status !== 'ok' || !a.data || !a.data.rows) return;
    const r = a.data.rows; el.textContent = mesAnio(r[r.length-1].fecha); });
  // día de emisión de la proyección publicada (congelada)
  dash.draw('corto-emision', el => { const a = dash.data('corto'); if (a.status !== 'ok' || !a.data || !a.data.rows) return;
    const r = a.data.rows.find(x => +x.dia === 0); if (r) el.textContent = dm(r.fecha); });
  // frases que dejaron de ser ciertas: se marcan para que nadie las lea como actuales
  dash.draw('afirma', () => { const e = est(); if (!e) return;
    for (const a of e.afirmaciones) document.querySelectorAll(`[data-afirma="${a.id}"]`).forEach(n => {
      n.classList.toggle('vieja', !a.ok);
      if (!a.ok) n.title = 'Esta frase se escribió con datos anteriores y puede no describir la situación actual (' + a.detalle + ').'; else n.removeAttribute('title');
    }); });
})();
