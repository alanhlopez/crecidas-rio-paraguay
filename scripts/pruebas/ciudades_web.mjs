// Prueba de la sección "Otras ciudades" (se corre antes de cada push que toque la web; ver probar_web.sh).
// Recorre CON LOS BOTONES (clic de mouse en escritorio, toque en celular) Concepción → Alberdi → Pilar → Vallemí → Concepción y, en
// cada una, compara lo que muestra la página con los datos de ESA ciudad (data/ciudades.json y data/ciudades_proy.json):
//   - el link (?ciudad=) y el título;
//   - el nivel de arriba con el nivel de la ciudad, y con el de "Emitida con datos al…" (si la emisión es de ese mismo día;
//     si es anterior, tiene que verse "Hoy no se pudo actualizar");
//   - "Emitida con datos al…" con la emisión guardada de la ciudad;
//   - los plazos con los de la ciudad, el plazo elegido (7 días o el mayor) y el valor final del gráfico con esa emisión.
// Falla (código 1) si algo no es de la ciudad elegida. Error del 16/12/2026: al cambiar de ciudad, la proyección seguía siendo
// la de Concepción.
// Uso: node ciudades_web.mjs URL ANCHO   (con Chrome escuchando en el puerto 9333; lo arranca probar_web.sh)
const [url, ancho] = process.argv.slice(2); const W = +ancho, movil = W < 600;
const sleep = ms => new Promise(r => setTimeout(r, ms));
let tabs; for (let i = 0; i < 60; i++) { try { tabs = await (await fetch('http://127.0.0.1:9333/json')).json(); break; } catch { await sleep(250); } }
const ws = new WebSocket(tabs.find(t => t.type === 'page').webSocketDebuggerUrl); await new Promise(r => ws.onopen = r);
let id = 0; const pend = {}, errs = [];
const consola = [];   // toda la consola, para guardarla si la prueba falla
ws.onmessage = e => { const m = JSON.parse(e.data); if (m.id && pend[m.id]) { pend[m.id](m.result || m.error); delete pend[m.id]; }
  if (m.method === 'Runtime.exceptionThrown') { const t = m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text; errs.push(t); consola.push('[excepción] ' + t); }
  if (m.method === 'Runtime.consoleAPICalled') consola.push(`[${m.params.type}] ` + m.params.args.map(a => a.value ?? a.description ?? '').join(' '));
  if (m.method === 'Log.entryAdded') consola.push(`[${m.params.entry.level}] ${m.params.entry.text}${m.params.entry.url ? ' (' + m.params.entry.url + ')' : ''}`); };
const send = (method, params = {}) => new Promise(r => { pend[++id] = r; ws.send(JSON.stringify({id, method, params})); });
const ev = async x => (await send('Runtime.evaluate', {expression: x, returnByValue: true, awaitPromise: true})).result?.value;
await send('Runtime.enable'); await send('Log.enable'); await send('Network.setCacheDisabled', {cacheDisabled: true});
await send('Emulation.setDeviceMetricsOverride', {width: W, height: 900, deviceScaleFactor: 1, mobile: movil});
if (movil) await send('Emulation.setTouchEmulationEnabled', {enabled: true, maxTouchPoints: 1});
const base = url.split('?')[0].replace(/#.*$/, '');
await send('Page.navigate', {url: base + '?v=' + Date.now()});
for (let i = 0; i < 80; i++) { if (await ev(`!!(window.dash&&dash.cargado&&dash.cargado())`)) break; await sleep(500); }
await sleep(1500);
const datos = await ev(`(async()=>{const t=Date.now(); const C=await (await fetch('data/ciudades.json?'+t)).json(); const P=await (await fetch('data/ciudades_proy.json?'+t)).json(); return {C,P};})()`);
const num = s => s == null ? null : parseFloat(String(s).replace(/[^0-9,]/g, '').replace(',', '.'));   // "8,97 m" → 8.97
const NOMBRE = {concepcion: 'Concepción', alberdi: 'Alberdi', pilar: 'Pilar', vallemi: 'Vallemí'};
const fallas = [];
const tocar = async k => {
  await ev(`(()=>{const e=document.getElementById('ciudad-sel'); scrollTo({top:e.getBoundingClientRect().top+scrollY-120,behavior:'instant'})})()`); await sleep(400);
  const r = await ev(`(()=>{const b=[...document.querySelectorAll('#ciudad-sel .mmodo')].find(b=>b.textContent===${JSON.stringify(NOMBRE[k])}); if(!b) return null; const q=b.getBoundingClientRect(); return {x:q.x+q.width/2,y:q.y+q.height/2}})()`);
  if (!r) { fallas.push(`${k}: no está el botón`); return false; }
  if (movil) { await send('Input.dispatchTouchEvent', {type: 'touchStart', touchPoints: [{x: r.x, y: r.y}]}); await send('Input.dispatchTouchEvent', {type: 'touchEnd', touchPoints: []}); }
  else { await send('Input.dispatchMouseEvent', {type: 'mousePressed', x: r.x, y: r.y, button: 'left', clickCount: 1}); await send('Input.dispatchMouseEvent', {type: 'mouseReleased', x: r.x, y: r.y, button: 'left', clickCount: 1}); }
  // espera a que la página muestre la ciudad elegida (link, título y emisión de esa ciudad), hasta 6 s; después compara todo
  const e = datos.P.ciudades[k], txt = e ? `(${e.nivel_al_emitir_m.toFixed(2).replace('.', ',')} m)` : '';
  for (let i = 0; i < 30; i++) {
    const listo = await ev(`new URLSearchParams(location.search).get('ciudad')===${JSON.stringify(k)} && (document.querySelector('[data-draw=ciudad-tit]')||{}).textContent===${JSON.stringify(NOMBRE[k])} && ((document.querySelector('[data-draw=cp-txt]')||{}).innerText||'').includes(${JSON.stringify(txt)})`);
    if (listo) break; await sleep(200); }
  await sleep(400); return true;
};
for (const k of ['concepcion', 'alberdi', 'pilar', 'vallemi', 'concepcion']) {
  if (!await tocar(k)) continue;
  const v = await ev(`(()=>{const t=s=>{const e=document.querySelector(s); return e?e.innerText:''};
    const tile=[...document.querySelectorAll('[data-draw=ciudad-tiles] .tile')].map(x=>x.innerText).find(x=>/^Nivel/.test(x))||'';
    const av=document.querySelector('[data-draw=cp-aviso]');
    return {ciudad:new URLSearchParams(location.search).get('ciudad'), titulo:t('[data-draw=ciudad-tit]'), tile, emitida:t('[data-draw=cp-txt]'),
      aviso: av && !av.hidden ? av.innerText : '', plazos:[...document.querySelectorAll('[data-draw=cp-hz] .mmodo')].map(b=>({h:parseInt(b.textContent), on:b.classList.contains('on')})),
      etiqueta:[...document.querySelectorAll('#chart-ciudad-proy text')].map(x=>x.textContent).filter(x=>/^[0-9]+,[0-9]{2} m$/.test(x)).pop()||null}})()`);
  const c = datos.C.ciudades[k], e = datos.P.ciudades[k], p = datos.P.param.ciudades[k];
  const f = (cond, msj) => { if (!cond) fallas.push(`${k} (${W}px): ${msj}`); };
  f(v.ciudad === k, `el link dice ciudad=${v.ciudad}`);
  f(v.titulo === NOMBRE[k], `el título dice ${v.titulo}`);
  const mTile = v.tile.match(/([0-9]+,[0-9]{2}) m/), mEmi = v.emitida.match(/Emitida con datos al (\d+\/\d+) \(([0-9]+,[0-9]{2}) m\)/);
  f(mTile && Math.abs(num(mTile[1]) - c.nivel_m) < 0.005, `nivel de arriba ${mTile && mTile[1]} y el de la ciudad es ${c.nivel_m}`);
  f(mEmi && Math.abs(num(mEmi[2]) - e.nivel_al_emitir_m) < 0.005, `"Emitida con datos al…" dice ${mEmi && mEmi[2]} y la emisión de ${k} es ${e.nivel_al_emitir_m}`);
  if (e.datos_hasta === c.fecha) f(mTile && mEmi && mTile[1] === mEmi[2], `nivel de arriba ${mTile && mTile[1]} distinto del de "Emitida con datos al…" ${mEmi && mEmi[2]}`);
  else f(/Hoy no se pudo actualizar/.test(v.aviso), `la emisión es del ${e.datos_hasta} y el dato del ${c.fecha}, pero no dice "Hoy no se pudo actualizar"`);
  const pl = v.plazos.map(x => x.h), sel = (v.plazos.find(x => x.on) || {}).h;
  f(JSON.stringify(pl) === JSON.stringify(p.plazos), `plazos ${pl} y los de la ciudad son ${p.plazos}`);
  const esperado = p.plazos.includes(7) ? 7 : p.plazos[p.plazos.length - 1];
  f(sel === esperado, `plazo elegido ${sel}, debería ser ${esperado}`);
  const r = e.proyeccion.find(x => x.dia === sel);
  f(r && v.etiqueta && Math.abs(num(v.etiqueta) - r.prediccion) < 0.005, `el gráfico termina en ${v.etiqueta} y la proyección de ${k} a ${sel} días es ${r && r.prediccion}`);
  console.log(`${NOMBRE[k].padEnd(11)} nivel ${mTile && mTile[1]} · emitida ${mEmi && mEmi[2]} · plazos ${pl.join('/')} (elegido ${sel}) · gráfico ${v.etiqueta}`);
}
if (errs.length) fallas.push('errores de JavaScript: ' + errs.join(' | '));
if (fallas.length) {
  console.log('FALLA:\n  ' + fallas.join('\n  '));
  // registro de la falla: captura de la página completa, consola y lista de fallas, con fecha y hora (FALLAS_DIR lo pone probar_web.sh)
  try { const fs = await import('fs'), d = process.env.FALLAS_DIR; if (d) { fs.mkdirSync(d, {recursive: true});
      const st = new Date().toISOString().replace(/[-:]/g, '').replace('T', '-').slice(0, 15), base = `${d}/${st}Z_${W}px`;   // hora UTC
      const shot = await send('Page.captureScreenshot', {format: 'png', captureBeyondViewport: true});
      if (shot && shot.data) fs.writeFileSync(base + '.png', Buffer.from(shot.data, 'base64'));
      fs.writeFileSync(base + '.txt', `URL: ${url}\nAncho: ${W}px\n\nFallas:\n  ${fallas.join('\n  ')}\n\nConsola:\n${consola.join('\n') || '(vacía)'}\n`);
      console.log('Registro de la falla: ' + base + '.png / .txt'); } } catch (e) { console.log('No se pudo guardar el registro de la falla: ' + e.message); }
  ws.close(); process.exit(1); }
ws.close();
console.log(`OK (${W}px): cada ciudad muestra su propio nivel, su emisión, sus plazos y su gráfico.`); process.exit(0);
