window.RP = (function(){
  const loc = d3.formatLocale({decimal:",",thousands:".",grouping:[3],currency:["₲",""]});
  const TH = {am:4.5, cr:5.5, ev:8.0};
  const f2 = loc.format(",.2f"), f1 = loc.format(",.1f"), f0 = loc.format(",.0f");
  const fdate = d3.utcFormat("%d/%m/%Y");
  const fdateLong = (s)=>{const d=new Date(s+"T00:00:00Z");const m=["enero","febrero","marzo","abril","mayo","junio","julio","agosto","septiembre","octubre","noviembre","diciembre"];return d.getUTCDate()+" de "+m[d.getUTCMonth()]+" de "+d.getUTCFullYear();};
  const NOW = "2026 (actual)";
  const HL = ["1905","1919","1982-83","1988","1992","2015-16","2019"];
  // Color fijo por crecida, igual en todos los gráficos (y en las imágenes de experimentos/capturas/hilo).
  // Ninguno naranja: el naranja es de la crecida actual.
  const COLORES = {"1905":"#475569","1911-12":"#0e7490","1919":"#78350f","1982-83":"#15803d","1988":"#2f6fb0",
                   "1992":"#a16207","2015-16":"#7c3aed","2019":"#be185d"};
  const GRANDES = ["1905","1911-12","1919","1982-83","1988","1992","2015-16","2019"];   // las que se pueden elegir con los botones
  const hlColor = (k) => COLORES[k] || 'var(--cds-chart-muted)';
  const MAX_ELEGIDAS = 4;
  // Selección en el link: ?comparar=2015,1911 → ['2015-16','1911-12'] (se acepta el año de inicio o la etiqueta completa)
  const leerLink = (param) => {
    const v = new URLSearchParams(location.search).get(param); if (!v) return [];
    const out = [];
    for (const t of v.split(',').map(s => s.trim()).filter(Boolean)) {
      const k = GRANDES.find(g => g === t || g.slice(0, 4) === t.slice(0, 4));
      if (k && !out.includes(k) && out.length < MAX_ELEGIDAS) out.push(k);
    }
    return out;
  };
  const guardarLink = (param, elegidas) => {
    const u = new URL(location.href);
    if (elegidas.length) u.searchParams.set(param, elegidas.map(k => k.slice(0, 4)).join(',')); else u.searchParams.delete(param);
    history.replaceState(history.state, '', u.pathname + (u.searchParams.toString() ? '?' + u.searchParams.toString().replace(/%2C/g, ',') : '') + u.hash);
  };
  // Botones que se prenden y apagan (hasta MAX_ELEGIDAS) más "Ninguna". cambiar(lista) se llama con la selección nueva.
  const chips = (el, elegidas, cambiar) => {
    el.replaceChildren();
    const aviso = document.createElement('span'); aviso.className = 'chip-aviso'; aviso.setAttribute('aria-live', 'polite');
    const btns = GRANDES.map(k => {
      const b = document.createElement('button'); b.type = 'button'; b.className = 'chip'; b.textContent = k;
      b.style.setProperty('--chip', hlColor(k));
      const on = elegidas.includes(k); b.classList.toggle('on', on); b.setAttribute('aria-pressed', on ? 'true' : 'false');
      b.onclick = () => {
        const i = elegidas.indexOf(k);
        if (i >= 0) { aviso.textContent = ''; cambiar(elegidas.filter(x => x !== k)); return; }
        if (elegidas.length >= MAX_ELEGIDAS) { aviso.textContent = 'máximo ' + MAX_ELEGIDAS; clearTimeout(aviso._t); aviso._t = setTimeout(() => aviso.textContent = '', 3000); return; }
        aviso.textContent = ''; cambiar([...elegidas, k]);
      };
      return b;
    });
    const ning = document.createElement('button'); ning.type = 'button'; ning.className = 'chip chip-ninguna'; ning.textContent = 'Ninguna';
    ning.disabled = !elegidas.length; ning.onclick = () => { aviso.textContent = ''; cambiar([]); };
    el.append(...btns, ning, aviso);
  };
  const MESES=["enero","febrero","marzo","abril","mayo","junio","julio","agosto","septiembre","octubre","noviembre","diciembre"];
  const mesAnio = (s)=>{const d=new Date(s+"T00:00:00Z");return MESES[d.getUTCMonth()]+" de "+d.getUTCFullYear();};
  const dm = (s)=>{const [y,m,d]=s.split('-');return (+d)+'/'+(+m);};
  // fila de tabla con el aviso de datos que no se pudieron leer (ocupa n columnas)
  const filaError = n => { const tr = document.createElement('tr'), td = document.createElement('td'); td.colSpan = n; td.className = 'err'; td.textContent = window.dash.ERROR_CARGA; tr.append(td); return tr; };
  // "¿Cuánto sube por día?": frase del último día. R = [{f:'AAAA-MM-DD', d: cm o null}] en orden de fecha (días sin dato en null).
  // Compara solo contra días con dato del mismo R: "el menor aumento desde el X" = X es el último día anterior con un aumento
  // igual o menor (los del medio fueron todos mayores). Si X es el día con dato anterior, no se dice nada más.
  const ultimoDia = (R) => {
    const v = R.filter(r => r.d !== null && r.d !== undefined); const u = R[R.length - 1];
    if (!u || u.d === null || u.d === undefined) return u ? `Del último día (${dm(u.f)}) falta el dato.` : '';
    const ant = v.slice(0, -1), prev = ant[ant.length - 1], d = u.d, n = v.length;
    if (d === 0) return `El último día el río no cambió.`;
    let t = `El último día ${d > 0 ? 'subió' : 'bajó'} ${Math.abs(d)} cm`;
    if (!prev) return t + '.';
    const desde = (cond, que) => { const j = [...ant].reverse().find(cond);
      if (j === prev) return ''; return j ? `, ${que} desde el ${dm(j.f)}` : `, ${que} de los ${n} días con dato del gráfico`; };
    if (d < 0) { if (prev.d < 0) return t + '.'; const j = [...ant].reverse().find(r => r.d < 0);
      return t + (j ? `, la primera bajada desde el ${dm(j.f)}.` : `, la primera bajada de los ${n} días con dato del gráfico.`); }
    if (d === prev.d) return t + ', igual que el día anterior.';
    return t + (d < prev.d ? desde(r => r.d <= d, 'el menor aumento') : desde(r => r.d >= d, 'el mayor aumento')) + '.';
  };
  return {loc,TH,f2,f1,f0,fdate,fdateLong,mesAnio,dm,ultimoDia,NOW,HL,hlColor,COLORES,GRANDES,MAX_ELEGIDAS,leerLink,guardarLink,chips,filaError};
})();

dash.calc('actual', {
  title: 'Crecida actual: nivel, subida y distancia al crítico',
  description: 'Último dato de la crecida 2026, subida contra 10 días antes, nivel 60 días antes y distancia al nivel crítico de 5,5 m.',
  inputs: ['tray','crecidas'],
  fn: (tray, crecidas) => {
    const r = tray.filter(d => d.crecida === '2026 (actual)').map(d => ({dia:+d.dia, fecha:d.fecha, nivel:+d.nivel_m})).sort((a,b)=>a.dia-b.dia);
    if (!r.length) return [];
    const last = r[r.length-1];
    const prev = r.find(d => d.dia === last.dia - 10);
    const ev = crecidas.find(d => d.estado === 'en curso');
    return [{fecha: last.fecha, nivel_m: last.nivel, subida_10d_m: prev ? Math.round((last.nivel-prev.nivel)*100)/100 : null, subida_10d_abs_m: prev ? Math.round(Math.abs(last.nivel-prev.nivel)*100)/100 : null,
             nivel_60d_antes_m: ev ? +ev.nivel_60_dias_antes_m : null, falta_critico_m: Math.round((5.5-last.nivel)*100)/100}];
  }
});
dash.calc('resumen_crecidas', {
  title: 'Cantidad de crecidas sobre 4,5 m',
  description: 'Cuenta de episodios en la tabla de crecidas, incluida la actual.',
  inputs: ['crecidas'],
  fn: (crecidas) => [{n_crecidas: crecidas.length}]
});
dash.calc('prob', {
  title: 'Años parecidos que superaron cada umbral',
  description: 'De los 15 años análogos, cuántos superaron 5,5 m, 6 m, 7 m y 8 m en los 240 días siguientes (ajustados al nivel de hoy).',
  inputs: ['analogos'],
  fn: (analogos) => {
    const n = analogos.length, c = k => analogos.filter(a => String(a[k]).toLowerCase() === 'true').length;
    const g = u => analogos.filter(a => +a.pico_ajustado_240d_m > u).length;
    return [{n, sobre_5_5: c('supera_5_5'), sobre_6: g(6), sobre_7: c('supera_7'), sobre_8: c('supera_8')}];
  }
});
dash.calc('nino_stats', {
  title: 'Picos dic–jul según El Niño',
  description: 'Por grupo de temporadas: cantidad, pico promedio y porcentaje que pasó 5,5 m y 7 m.',
  inputs: ['temporadas'],
  fn: (temporadas) => ['sí','no'].map(g => {
    const s = temporadas.filter(d => d.el_nino === g).map(d => +d.pico_dic_jul_m);
    return {el_nino: g, temporadas: s.length, pico_promedio_m: Math.round(d3.mean(s)*100)/100,
            pct_sobre_5_5m: Math.round(100*s.filter(v=>v>5.5).length/s.length), pct_sobre_7m: Math.round(100*s.filter(v=>v>7).length/s.length)};
  })
});

(function(){
  const {f2,f0,TH,fdateLong} = window.RP;
  const setTxt = (el, id, field, fmt) => {
    const a = dash.data(id);
    if (a.status === 'loading') { el.textContent = '—'; return; }
    el.classList.remove('dash-skeleton');
    if (a.status !== 'ok' || !a.data || !a.data.length || a.data[0][field] == null) { el.textContent = '—'; return; }
    el.textContent = fmt(a.data[0][field]);
  };
  dash.draw('th-am', el => { el.textContent = f2(TH.am); });
  dash.draw('th-cr', el => { el.textContent = f2(TH.cr); });
  for (const n of ['hoy-nivel','t-nivel']) dash.draw(n, el => setTxt(el,'actual','nivel_m',f2));
  dash.draw('t-sube', el => setTxt(el,'actual','subida_10d_m',v=>(v>0?'+':'')+f2(v)));
  // Lugar del nivel de hoy entre los picos de las crecidas terminadas desde 1904 (crecidas.csv): se muestra solo si 1 o 2 crecidas
  // llegaron más alto (el récord lo cubre aviso_record.js). Compara picos de crecida, no días: en 1983 hubo 18 días sobre 8,82 m.
  dash.draw('t-rank', el => {
    const a = dash.data('actual'), c = dash.data('crecidas');
    const R = c.status === 'ok' ? (Array.isArray(c.data) ? c.data : (c.data && c.data.rows) || []) : [];
    if (a.status !== 'ok' || !a.data || !a.data.length || a.data[0].nivel_m == null || !R.length) { el.hidden = true; return; }
    const v = +a.data[0].nivel_m, T = R.filter(r => r.estado === 'terminada' && r.pico_m != null && r.pico_m !== '');
    const mas = T.filter(r => +r.pico_m > v).sort((x, y) => y.pico_m - x.pico_m), igual = T.filter(r => +r.pico_m === v);
    const abajo = T.filter(r => +r.pico_m < v).sort((x, y) => y.pico_m - x.pico_m)[0];
    if (!mas.length || mas.length > 2) { el.hidden = true; return; }
    const an = r => String(r.fecha_pico).slice(0, 4), fe = r => { const [y, m, d] = String(r.fecha_pico).slice(0, 10).split('-'); return `${+d}/${+m}/${y}`; };
    el.textContent = (mas.length === 1 ? `Desde 1904, solo en la crecida de ${an(mas[0])} el río estuvo más alto (récord de ${f2(+mas[0].pico_m)} m, el ${fe(mas[0])}).`
        : `Desde 1904, solo en las crecidas de ${an(mas[0])} y ${an(mas[1])} el río estuvo más alto.`)
      + (igual.length ? ` Igual al pico de ${igual.map(an).join(' y ')}.` : '') + (abajo ? ` Ya supera el pico de ${an(abajo)} (${f2(+abajo.pico_m)} m).` : '');
    el.hidden = false;
  });
  dash.draw('hoy-sube10', el => setTxt(el,'actual','subida_10d_abs_m',v=>f2(+v)));
  dash.draw('hoy-verbo', el => setTxt(el,'actual','subida_10d_m',v=>v<0?'bajó':'subió'));
  dash.draw('t-base', el => setTxt(el,'actual','nivel_60d_antes_m',f2));
  dash.draw('hoy-falta', el => setTxt(el,'actual','falta_critico_m', v => +v > 0 ? 'Está a '+f2(+v)+' m del nivel crítico ('+f2(TH.cr)+' m).' : 'Llegó al nivel crítico ('+f2(TH.cr)+' m)'+(+v < 0 ? ' y lo supera por '+f2(-v)+' m.' : '.')));
  dash.draw('hoy-fecha', el => setTxt(el,'actual','fecha',fdateLong));
  dash.draw('t-n', el => setTxt(el,'resumen_crecidas','n_crecidas',f0));
  const pick = (el, g) => {
    const a = dash.data('nino_stats');
    if (a.status === 'loading') { el.textContent='—'; return; }
    el.classList.remove('dash-skeleton');
    const r = a.status==='ok' && a.data ? a.data.find(d=>d.el_nino===g) : null;
    el.textContent = r ? f0(r.pct_sobre_7m) : '—';
  };
  dash.draw('nino-p7', el => pick(el,'sí'));
  dash.draw('otros-p7', el => pick(el,'no'));
})();
