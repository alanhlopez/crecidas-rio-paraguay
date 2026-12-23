// aviso_record.js — PROPUESTA (21/12/2026, sin aplicar): aviso arriba de la página cuando una proyección (nuestra o la oficial
// vigente) supera el récord de Asunción, 9,01 m (29/5/1983, serie de la DMH; estado.py verifica que siga siendo el máximo).
// Nuestra proyección: la emisión más reciente (corto_ultima.json), valor central, hasta 15 días. Oficial: oficial.js.
(function(){
  const {f2} = window.RP; const REC = 9.01, REC_TXT = '9,01 m, el 29/5/1983';
  const dm = s => { const [, m, d] = s.split('-'); return (+d) + '/' + (+m); };
  dash.draw('aviso-record', el => {
    const a = dash.data('corto_hoy'); const R = a.status === 'ok' ? (Array.isArray(a.data) ? a.data : (a.data && a.data.rows) || []) : [];
    const hoy = R.filter(d => +d.dia === 0)[0], fut = R.filter(d => +d.dia > 0 && +d.dia <= 15 && d.prediccion != null);
    const cruce = fut.find(d => +d.prediccion > REC), p7 = fut.find(d => +d.dia === 7);
    const O = window.RP_ofi ? window.RP_ofi('asuncion') : null, oSup = O && O.nivel_m > REC;
    el.replaceChildren();
    if (hoy && +hoy.observado > REC) { el.hidden = false;
      el.append(Object.assign(document.createElement('b'), {textContent: 'Récord superado: '}), `el río marca ${f2(+hoy.observado)} m (DMH, ${dm(hoy.fecha)}), por encima del máximo registrado (${REC_TXT}).`); return; }
    if (!cruce && !oSup) { el.hidden = true; return; }
    el.hidden = false;
    el.append(Object.assign(document.createElement('b'), {textContent: `Las proyecciones superan el récord de Asunción (${REC_TXT}). `}));
    if (cruce) el.append(`Nuestra proyección lo pasa el ${dm(cruce.fecha)}` + (p7 ? ` y da ${f2(+p7.prediccion)} m al ${dm(p7.fecha)} (7 días)` : '') + '. ');
    if (oSup && O.pico_desde) el.append(`El pronóstico oficial del ${dm(O.emision)} prevé un pico de ${f2(O.nivel_m)} m (más probable` + (O.rango_m ? `; entre ${f2(O.rango_m[0])} y ${f2(O.rango_m[1])} m` : '') + `) entre el ${dm(O.pico_desde)} y el ${dm(O.fecha)}` + (O.rango_m && O.rango_m[0] > REC ? ': aun el valor bajo pasa el récord. ' : '. '));
    else if (oSup) el.append(`El pronóstico oficial (${O.etiqueta}, ${dm(O.emision)}) da ${f2(O.nivel_m)} m al ${dm(O.fecha)}. `);
    el.append(`Son proyecciones, no niveles medidos: hoy el río marca ${hoy ? f2(+hoy.observado) + ' m' : '—'}, y el récord se supera solo si la DMH lo registra. Por encima de 9 m nuestro modelo casi no tiene casos del pasado para comprobarse (solo 3 días, en 1983).`);
  });
})();
