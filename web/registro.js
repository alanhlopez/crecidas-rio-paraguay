// registro.js — proyección del registro diario (datos de corto_ultima.json) y su evaluación contra el nivel real
// (registro_eval.csv, registro_resumen.csv). El gráfico lo dibuja corto.js ('corto-hoy').
(function(){
  const {f2, f0} = window.RP;
  const fdc = (s)=>{const [y,m,d]=s.split('-');return (+d)+'/'+(+m);};
  const num = v => (v===null || v===undefined || v==='') ? null : +v;
  const sg = v => (v>0?'+':'')+f2(v);
  const td = (tr, txt, cls) => { const c = document.createElement('td'); c.textContent = txt; if (cls) c.className = cls; tr.append(c); return c; };

  // Texto con la fecha de emisión y las estaciones atrasadas de la proyección más reciente
  dash.draw('hoy-emision', el => {
    const a = dash.data('corto_hoy');
    if (a.status !== 'ok' || !a.data || !a.data.rows) { el.textContent = '—'; return; }
    const e = a.data.rows.find(r => +r.dia === 0);
    el.textContent = e ? fdc(e.fecha) + ' (' + f2(+e.observado) + ' m)' : '—';
  });
  dash.draw('hoy-atraso', el => {
    const a = dash.data('corto_hoy');
    if (a.status !== 'ok' || !a.data || !a.data.meta) { el.textContent = ''; return; }
    const m = a.data.meta.find(x => x.label === 'Estaciones atrasadas');
    el.textContent = m ? 'Las estaciones de Brasil (ANA) entran con su último día completo: ' + m.value + '.' : '';
  });

  // Resumen: error medio acumulado por horizonte
  dash.draw('eval-res-tb', tb => {
    const a = dash.data('corto_eval_res');
    if (a.status !== 'ok') { tb.replaceChildren(); return; }
    tb.replaceChildren(...a.data.map(r => {
      const tr = document.createElement('tr'), n = +r.proyecciones_evaluadas;
      td(tr, r.horizonte_dias + (+r.horizonte_dias === 1 ? ' día' : ' días'));
      td(tr, f0(n) + (+r.proyecciones_pendientes ? ' (' + f0(+r.proyecciones_pendientes) + ' pendientes)' : ''));
      if (!n) { const c = td(tr, 'Todavía no se cumplió ninguna proyección a este plazo'); c.colSpan = 5; c.className = 'muted'; }
      else {
        td(tr, '±' + f2(+r.error_medio_m) + ' (' + sg(+r.sesgo_m) + ')');
        td(tr, '±' + f2(+r.error_medio_persistencia_m));
        td(tr, f0(+r.pct_dentro_20_80) + '%');
        td(tr, f0(+r.pct_dentro_05_95) + '%');
      }
      td(tr, r.error_medio_backtest_subidas_m === '' ? '—' : '±' + f2(+r.error_medio_backtest_subidas_m));
      return tr;
    }));
  });

  // Detalle: cada proyección emitida, a 3, 7 y 15 días
  const HZ = [3, 7, 15];
  dash.draw('eval-tb', tb => {
    const a = dash.data('corto_eval');
    if (a.status !== 'ok') { tb.replaceChildren(); return; }
    const by = d3.group(a.data, d => d.emision);
    const ems = Array.from(by.keys()).sort().reverse();
    tb.replaceChildren(...ems.map(em => {
      const rs = by.get(em), tr = document.createElement('tr');
      const r0 = rs[0];
      td(tr, fdc(em) + (r0.tipo.startsWith('publicada') ? ' · publicada' : ''));
      td(tr, f2(+r0.nivel_al_emitir_m));
      for (const h of HZ) {
        const r = rs.find(d => +d.horizonte_dias === h);
        if (!r) { td(tr, '—'); td(tr, '—'); continue; }
        td(tr, f2(+r.prediccion_m) + ' (' + fdc(r.fecha_objetivo) + ')');
        const o = num(r.observado_m);
        if (o === null) td(tr, 'pendiente', 'muted');
        else td(tr, f2(o) + ' (' + sg(-(+r.error_m)) + ')', r.dentro_20_80 === 'True' ? '' : 'fuera');
      }
      return tr;
    }));
  });
})();
