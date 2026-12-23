// mapa.js — mapa interactivo de zonas bajas de Asunción: MapLibre + mosaicos vectoriales de OpenFreeMap (datos de OpenStreetMap).
// La capa de agua se calcula en el navegador con el terreno (FABDEM, derivado de Copernicus GLO-30, celdas de ~30 m) y se dibuja como
// POLÍGONOS: contornos del relieve (d3.contours, interpolación lineal entre celdas) suavizados (Chaikin) y simplificados. Es solo
// presentación: el dato y las celdas son los mismos (km², consulta de un punto y conexión con el río se calculan por celda); el borde
// suavizado no gana precisión. MapLibre se carga recién cuando la sección del mapa se acerca a la pantalla.
// Conexión con el río: una celda baja cuenta como "bajo el agua" solo si se llega a ella desde el cauce pasando por celdas
// también por debajo del nivel (vecinas en cruz). Las demás se dibujan rayadas: "zona baja sin conexión directa con el río".
(function(){
  const {f2} = window.RP;
  const sec = document.getElementById('mapa'); if (!sec) return;
  const Q = new URLSearchParams(location.search);
  const ZMAX = Math.min(18, Math.max(12, +Q.get('zmax') || 16));   // ?zmax=17 solo para comparar capturas
  const ESTILO = 'https://tiles.openfreemap.org/styles/liberty';   // calles en color (OpenFreeMap; no se usa tile.openstreetmap.org)
  const PUERTO = [-57.64137, -25.27590];   // cero de la regla principal (CEMIT-UNA, DMH y FIUNA, 28/9/2024)
  const COL = {agua:[43,108,176], c1:[192,57,43], c2:[230,126,34], c3:[241,196,15], c4:[247,231,161], rell:[128,128,128]};
  const VERS = 'vendor/maplibre-gl.4.7.1';

  // ---------- terreno ----------
  let T = null;
  const terreno = () => {
    // al entrar: el recorte de Asunción (dataset 'terreno'); al alejarse, el ampliado (window.__terrAmp, mismos valores por celda)
    const t = window.__terrAmp ? {status: 'ok', data: window.__terrAmp} : dash.data('terreno');
    if (t.status !== 'ok' || !t.data || !t.data.alturas_b64) return null;
    if (T && T.src === t.data.alturas_b64.length) return T;
    const dec = s => { const b = atob(s), u = new Uint8Array(b.length); for (let i = 0; i < b.length; i++) u[i] = b.charCodeAt(i); return u; };
    const q = dec(t.data.alturas_b64), nx = +t.data.ancho, ny = +t.data.alto, n = nx*ny;
    const cauce = new Uint8Array(n), asu = new Uint8Array(n), rell = new Uint8Array(n);
    if (t.data.clases_b64) {
      const p = dec(t.data.clases_b64);
      for (let i = 0; i < n; i++) { const c = (p[i >> 2] >> ((i & 3) * 2)) & 3; cauce[i] = c & 1; asu[i] = c >> 1; }
    }
    // rellenos posteriores al terreno (costaneras, bahía): sin datos de altura, en gris, sin cálculo de agua
    if (t.data.relleno_b64) { const p = dec(t.data.relleno_b64); for (let i = 0; i < n; i++) rell[i] = (p[i >> 3] >> (i & 7)) & 1; }
    // área calculada limitada a un radio del puerto (terreno ampliado): afuera no hay cálculo (el agua no es horizontal lejos del puerto)
    const fuera = new Uint8Array(n), radio = +t.data.radio_km || 0;
    if (radio) { const [lon0, lat0] = t.data.centro_radio, kx = 111.32 * Math.cos(lat0 * Math.PI / 180), W0 = +t.data.oeste, N0 = +t.data.norte;
      const dx = (+t.data.este - W0) / nx, dy = (N0 - +t.data.sur) / ny;
      for (let y = 0; y < ny; y++) for (let x = 0; x < nx; x++) { const i = y*nx + x, la = N0 - (y + .5) * dy, lo = W0 + (x + .5) * dx;
        if (Math.hypot((la - lat0) * 111.32, (lo - lon0) * kx) > radio) { fuera[i] = 1; q[i] = 255; cauce[i] = 0; } } }
    // zonas de confianza (terreno ampliado, experimentos/mapa_zonas_v2/zonas_confianza.py): 0 hasta 5 km del puerto por el río,
    // 1 de 5 a 15 km (calculado, pero el nivel real puede ser distinto y no está medido), 2 más lejos o tierra adentro (solo relieve)
    const zona = new Uint8Array(n); let bb = {x0: 0, y0: 0, x1: nx, y1: ny};
    if (t.data.zona_b64) { const p = dec(t.data.zona_b64); let x0 = nx, y0 = ny, x1 = 0, y1 = 0;
      for (let i = 0; i < n; i++) { const z = (p[i >> 2] >> ((i & 3) * 2)) & 3; zona[i] = z; if (z < 2) { const x = i % nx, y = (i / nx) | 0; if (x < x0) x0 = x; if (x >= x1) x1 = x + 1; if (y < y0) y0 = y; if (y >= y1) y1 = y + 1; } }
      bb = {x0: Math.max(0, x0 - 2), y0: Math.max(0, y0 - 2), x1: Math.min(nx, x1 + 2), y1: Math.min(ny, y1 + 2)}; }
    // nivel con pendiente: desnivel de la superficie del agua respecto del puerto (cm, por bloques); qe = altura relativa a esa
    // superficie, en cm sobre 50 m (sin desnivel: 10 × la altura en dm, el mismo cálculo horizontal de siempre)
    const des = new Int16Array(n), qe = new Int16Array(n), Bk = +t.data.desnivel_bloque || 0;
    if (Bk && t.data.desnivel_b64) { const d8 = new Int8Array(dec(t.data.desnivel_b64).buffer), bw = Math.ceil(nx / Bk);
      for (let y = 0; y < ny; y++) for (let x = 0; x < nx; x++) des[y * nx + x] = d8[((y / Bk) | 0) * bw + ((x / Bk) | 0)]; }
    for (let i = 0; i < n; i++) qe[i] = q[i] >= 255 ? 32000 : 10 * q[i] - des[i];
    // km²: siempre sobre el recorte inicial (−57,70 −25,37 −57,54 −25,22), así no cambian al cargar el área ampliada
    const enIni = new Uint8Array(n), W0 = +t.data.oeste, N0 = +t.data.norte, kx0 = (+t.data.este - W0) / nx, ky0 = (N0 - +t.data.sur) / ny;
    for (let y = 0; y < ny; y++) { const la = N0 - (y + .5) * ky0; for (let x = 0; x < nx; x++) { const lo = W0 + (x + .5) * kx0; enIni[y * nx + x] = lo >= -57.70 && lo <= -57.54 && la >= -25.37 && la <= -25.22 ? 1 : 0; } }
    T = {src: t.data.alturas_b64.length, q, qe, des, enIni, pend: t.data.pendiente || null, amp: t.data.ampliado || null, nx, ny, n, cauce, asu, rell, fuera, radio, zona, bb, zonas: !!t.data.zona_b64, centro: t.data.centro_radio, cero: +t.data.cero_hidrometrico_msnm,
         W: +t.data.oeste, E: +t.data.este, N: +t.data.norte, S: +t.data.sur, km2: (+t.data.celda_m2 || 861) / 1e6, cache: new Map()};
    return T;
  };
  const H = i => 50 + T.q[i] / 10;
  // celdas bajo `lim` (m s.n.m.) conectadas al cauce; se guarda el resultado de los últimos niveles pedidos
  const conectado = lim => {   // celdas conectadas al cauce con el río en `lim` (m s.n.m. en el puerto): lc ≤ nivel (cm)
    const k = lim.toFixed(2); if (T.cache.has(k)) return T.cache.get(k);
    nivelConexion(); const L = Math.floor((lim - 50) * 100 + 1e-6), m = new Uint8Array(T.n); for (let i = 0; i < T.n; i++) m[i] = T.lc[i] <= L ? 1 : 0;
    if (T.cache.size > 12) T.cache.delete(T.cache.keys().next().value);
    T.cache.set(k, m); return m;
  };

  // ---------- estado y controles ----------
  window.__mapModo = window.__mapModo || 'nivel';
  const mapLevel = () => {
    if (window.__mapLvl != null) return window.__mapLvl;
    const a = dash.data('actual');
    return a.status === 'ok' && a.data && a.data[0] ? +a.data[0].nivel_m : null;
  };
  const proyNiveles = () => {
    const a = dash.data('proy'); if (a.status !== 'ok') return null;
    const R_ = Array.isArray(a.data) ? a.data : (a.data && a.data.rows) || [];
    const obs = R_.filter(r => r.observado != null && r.observado !== ''), fut = R_.filter(r => +r.dia > 0 && r.mediana != null && r.mediana !== '');
    if (!obs.length || !fut.length) return null;
    const hoy = +obs[obs.length-1].observado;
    return {hoy, p50: Math.max(...fut.map(r => +r.mediana)), p75: Math.max(...fut.map(r => +r.p75)), p90: Math.max(...fut.map(r => +r.p90))};
  };
  const histNiveles = () => {
    const a = dash.data('tray'); if (a.status !== 'ok') return null;
    const out = [];
    for (const k of window.RP.HL) { const v = a.data.filter(d => d.crecida === k).map(d => +d.nivel_m); if (v.length) out.push({k, nivel: Math.max(...v)}); }
    return out;
  };
  // Color de cada crecida en el mapa: el de toda la página (core.js), salvo 2015-16, que en el resto es violeta (#7c3aed) como
  // el agua del radar; acá va en #0e7490, que no usa ninguna otra cosa del mapa (1911-12 no se dibuja en el mapa).
  const colorMapa = k => k === '2015-16' ? '#0e7490' : window.RP.hlColor(k);
  const resolverColor = css => { const s = document.createElement('span'); s.style.color = css; document.body.appendChild(s); const c = getComputedStyle(s).color; s.remove(); const m = c.match(/\d+(\.\d+)?/g) || [0,0,0]; return [+m[0], +m[1], +m[2]]; };
  const redibujar = () => { for (const n of ['mapa', 'niv-txt', 'niv-txt-v', 'mapa-km2']) dash.draw(n); };
  // con el área ampliada cargada cada nivel tarda más (~1 s en un celular modesto): al arrastrar se actualiza el número enseguida
  // y el mapa recién cuando el control queda quieto 200 ms
  let espera = null;
  const MAXN = 12;   // máximo del control (23/12: ningún pronóstico, nuestro ni oficial, pasa de ~12 m)
  const setLevel = v => { window.__mapLvl = Math.min(MAXN, Math.max(0, Math.round(v*100)/100));
    if (!window.__terrAmp) { redibujar(); return; }
    for (const n of ['niv-txt', 'niv-txt-v']) dash.draw(n); clearTimeout(espera); espera = setTimeout(redibujar, 200); };
  // botones de 1 cm (el arrastre va de a 5 cm): suben o bajan desde el nivel que se ve
  document.querySelectorAll('#mapa-ctrl .mbtn[data-paso]').forEach(b => b.addEventListener('click', () => { const v = mapLevel(); if (v != null) setLevel(v + +b.dataset.paso); }));
  document.querySelectorAll('#mapa-ctrl .mbtn[data-nivel]').forEach(b => b.addEventListener('click', () => {
    if (b.dataset.nivel === 'hoy') { window.__mapLvl = null; redibujar(); } else setLevel(+b.dataset.nivel);
  }));
  const rng = document.getElementById('niv-rio');
  if (rng) rng.addEventListener('input', () => setLevel(+rng.value));
  const aplicarModo = () => {
    const m = window.__mapModo;
    document.querySelectorAll('#mapa-modos .mmodo').forEach(b => { const on = b.dataset.modo === m; b.classList.toggle('on', on); b.setAttribute('aria-selected', on ? 'true' : 'false'); });
    document.querySelectorAll('.mapa-ley[data-ley]').forEach(l => { l.hidden = l.dataset.ley !== m; });
    const rel = !!window.__relieve;
    if (rel) document.querySelectorAll('.mapa-ley[data-ley]').forEach(l => { l.hidden = l.dataset.ley !== 'relieve'; });
    const c = document.getElementById('mapa-ctrl'); if (c) c.hidden = m !== 'nivel' || rel;   // el nivel elegido solo se usa en "Elegir un nivel"
    const vv = document.getElementById('niv-vert'); if (vv) vv.hidden = m !== 'nivel' || rel;
    const rb = document.getElementById('radar-badge'), rl = document.getElementById('radar-ley');
    if (rb) rb.hidden = !window.__radar; if (rl) rl.hidden = !window.__radar;
  };
  document.querySelectorAll('#mapa-modos .mmodo').forEach(b => b.addEventListener('click', () => {
    if (window.__mapModo === b.dataset.modo) return;
    window.__mapModo = b.dataset.modo; window.__mapLvl = null;            // al cambiar de modo se vuelve al último dato
    aplicarModo(); redibujar();
  }));
  aplicarModo();
  // capas opcionales: relieve (reemplaza los colores del modo elegido) y agua vista por radar (encima)
  const chkRel = document.getElementById('capa-relieve'), chkRad = document.getElementById('capa-radar');
  if (chkRel) chkRel.addEventListener('change', () => { window.__relieve = chkRel.checked; aplicarModo(); redibujar(); });
  if (chkRad) chkRad.addEventListener('change', () => { window.__radar = chkRad.checked; aplicarModo();
    if (map && map.getLayer('radar')) map.setLayoutProperty('radar', 'visibility', window.__radar ? 'visible' : 'none'); });
  const opIn = document.getElementById('mapa-op');
  const opacidad = () => opIn ? 1 - (+opIn.value) / 100 : 0.65;
  const opExpr = () => ['case', ['has', 'fija'], ['get', 'a'], ['*', ['get', 'a'], opacidad()]];
  if (opIn) opIn.addEventListener('input', () => { if (map && map.getLayer('agua')) for (const id of ['agua', 'agua-ray']) map.setPaintProperty(id, 'fill-opacity', opExpr()); });

  for (const [n, k] of [['lp-0','hoy'],['lp-50','p50'],['lp-75','p75'],['lp-90','p90']]) dash.draw(n, el => { const p = proyNiveles(); el.classList.remove('dash-skeleton'); el.textContent = p ? f2(p[k]) + ' m' : '—'; });
  dash.draw('hist-chips', el => {
    const HN = histNiveles();
    if (!HN) { el.replaceChildren(); return; }
    el.replaceChildren(...HN.map(h => {
      const b = document.createElement('button'); b.type = 'button'; b.className = 'hchip' + (window.__histSel === h.k ? ' on' : '');
      b.setAttribute('aria-pressed', window.__histSel === h.k ? 'true' : 'false');
      const i = document.createElement('i'); i.style.background = colorMapa(h.k);
      b.append(i, document.createTextNode(h.k + ' · ' + f2(h.nivel) + ' m'));
      b.addEventListener('click', () => { window.__histSel = window.__histSel === h.k ? null : h.k; dash.draw('hist-chips'); dash.draw('mapa'); });
      return b; }));
  });
  const rngV = document.getElementById('niv-rio-v');   // control vertical al costado del mapa (en el celular se usa el horizontal)
  if (rngV) rngV.addEventListener('input', () => setLevel(+rngV.value));
  for (const nm of ['niv-txt', 'niv-txt-v']) dash.draw(nm, el => {
    const v = mapLevel();
    if (v == null) { el.textContent = '—'; return; }
    el.textContent = f2(v) + ' m';
    if (rng && document.activeElement !== rng) rng.value = v;
    if (rngV && document.activeElement !== rngV) rngV.value = v;
  });
  // superficie: sin el cauce permanente, separada por lado, y aparte las zonas bajas sin conexión
  const fkm = v => v < 10 ? v.toLocaleString('es-PY', {maximumFractionDigits: 1, minimumFractionDigits: 1}) : Math.round(v).toLocaleString('es-PY');
  dash.draw('mapa-km2', el => {
    const ley = document.getElementById('mapa-corte-ley');
    if (!terreno()) { el.textContent = ''; if (ley) ley.hidden = true; return; }
    const ct = cortes(nivelTope()); if (ley) ley.hidden = !ct.F.length;
    const m = window.__mapModo, p = proyNiveles();
    const v = m === 'nivel' ? mapLevel() : (p ? p.hoy : null);
    if (v == null) { el.textContent = ''; return; }
    const lim = T.cero + v, con = conectado(lim), L = Math.floor((lim - 50) * 100 + 1e-6);
    let a = 0, c = 0, ais = 0;
    for (let i = 0; i < T.n; i++) { if (!T.enIni[i] || T.cauce[i] || T.rell[i] || T.qe[i] > L || T.zona[i] === 2) continue; if (!con[i]) ais++; else if (T.asu[i]) a++; else c++; }
    el.textContent = `Con el río en ${f2(v)} m${m === 'nivel' ? '' : ' (último dato)'}, en el recorte inicial del mapa quedarían bajo el agua según el terreno, sin contar el cauce permanente: ${fkm(a*T.km2)} km² del lado de Asunción y ${fkm(c*T.km2)} km² del lado del Chaco${T.zonas ? ' (incluye territorio argentino)' : ''}. Zonas bajas sin conexión directa con el río (rayadas): ${fkm(ais*T.km2)} km².` + (T.pend ? ' El nivel se estima con la pendiente del río (cotas de los ceros, FIUNA 1996); lejos del puerto no está medido.' : '')
      + (ct.chaco ? ' Del lado del Chaco, el agua calculada llega al límite del mapa: más allá puede haber más zona inundada.' : '');
  });

  // ---------- capa de agua (polígonos) ----------
  // Nivel de conexión de cada celda (en decímetros sobre 50 m, como el terreno): el nivel más bajo del río con el que el agua llega a
  // la celda desde el cauce pasando por vecinas en cruz. conectado(lim)[i] equivale a lc[i] <= lim: mismo criterio, calculado una vez.
  const nivelConexion = () => { if (T.lc) return T.lc;
    const {n, nx, qe, cauce} = T, lc = new Uint16Array(n).fill(65535), NB = 2900, B = Array.from({length: NB}, () => []);
    for (let i = 0; i < n; i++) if (cauce[i] && qe[i] >= 0 && qe[i] < NB) { lc[i] = qe[i]; B[qe[i]].push(i); }
    for (let b = 0; b < NB; b++) { const L = B[b]; while (L.length) { const i = L.pop(); if (lc[i] !== b) continue; const x = i % nx;
      const vis = j => { const v = Math.max(b, qe[j]); if (v < lc[j] && v < NB) { lc[j] = v; B[v].push(j); } };
      if (x > 0) vis(i - 1); if (x < nx - 1) vis(i + 1); if (i >= nx) vis(i - nx); if (i < n - nx) vis(i + nx); } }
    return (T.lc = lc); };
  const aq = m => (T.cero + m - 50) * 100;         // nivel en el puerto (m) → cm sobre 50 m (unidad de qe y lc)
  const aqd = m => (T.cero + m - 50) * 10;         // → dm sobre 50 m (unidad del terreno crudo: relieve)
  // Contorno de la región donde g > 0 (g por celda: +1 adentro, −1 afuera o excluida, igual que cualquier celda de afuera, así el
  // borde queda a mitad de camino también junto al cauce y los rellenos), como polígonos en lon/lat, suavizados y simplificados.
  // Se contornea la PERTENENCIA de cada celda (+1 adentro, −1 afuera), no el valor: el borde pasa a mitad de camino entre centros de
  // celda y el suavizado lo mueve menos de esa distancia, así el polígono nunca contradice la consulta de un punto (que es por celda).
  const G = () => (T.g = T.g || new Float32Array(T.n));
  // Suaviza con Chaikin acotado, una sola pasada: el recorte de cada esquina es como mucho 0,15 celda. El borde crudo pasa a ≥ 0,354
  // celda de cualquier centro (contorno de pertenencia) y 0,15 < 0,354, así que ninguna celda cambia de lado: el polígono coincide
  // con la consulta en todas las celdas (verificado con un barrido exacto, 22/12/2026). NO se simplifica antes: aun quitando solo
  // puntos colineales, la simplificación cambiaba ~1.100 celdas del borde (puntas y cuellos de una celda). MapLibre simplifica al dibujar.
  const anillo = r => {
    let p = r;
    for (let it = 0; it < 1; it++) { const o = [];   // una pasada (23/12): la mitad de vértices y de memoria en el worker de MapLibre
      for (let t = 0; t < p.length - 1; t++) { const [x0, y0] = p[t], [x1, y1] = p[t + 1], c = Math.min(0.25, 0.15 / (Math.hypot(x1 - x0, y1 - y0) || 1));
        o.push([x0 + c * (x1 - x0), y0 + c * (y1 - y0)], [x1 - c * (x1 - x0), y1 - c * (y1 - y0)]); }
      o.push(o[0]); p = o; }
    const kx = (T.E - T.W) / T.nx, ky = (T.N - T.S) / T.ny; return p.map(([x, y]) => [T.W + x * kx, T.N - y * ky]); };
  // contorno solo dentro de un rectángulo (por defecto, el de las zonas calculadas): afuera no hay agua calculada y así es más rápido
  const contorno = (g, bb = T.bb) => { const w = bb.x1 - bb.x0, h = bb.y1 - bb.y0; let sub = g;
    if (w !== T.nx || h !== T.ny) { sub = (T.sub && T.sub.length === w * h) ? T.sub : (T.sub = new Float32Array(w * h)); for (let y = 0; y < h; y++) sub.set(g.subarray((y + bb.y0) * T.nx + bb.x0, (y + bb.y0) * T.nx + bb.x1), y * w); }
    return d3.contours().size([w, h]).thresholds([0])(sub)[0].coordinates.map(pol => pol.map(r => anillo(bb.x0 || bb.y0 ? r.map(([x, y]) => [x + bb.x0, y + bb.y0]) : r))); };
  const TODO = () => ({x0: 0, y0: 0, x1: T.nx, y1: T.ny});
  const feat = (g, props, bb) => { const c = contorno(g, bb); return c.length ? [{type: 'Feature', properties: props, geometry: {type: 'MultiPolygon', coordinates: c}}] : []; };
  // líneas de contorno sin los tramos que caen sobre el borde del área cargada (no son un límite real, es donde termina el archivo)
  const lineas = (g, props, bb) => { const tx = 3 * (T.E - T.W) / T.nx, ty = 3 * (T.N - T.S) / T.ny, out = [];
    const marco = ([lo, la]) => lo < T.W + tx || lo > T.E - tx || la < T.S + ty || la > T.N - ty;
    for (const pol of contorno(g, bb)) for (const r of pol) { let tramo = [];
      for (const p of r) { if (marco(p)) { if (tramo.length > 1) out.push(tramo); tramo = []; } else tramo.push(p); }
      if (tramo.length > 1) out.push(tramo); }
    return out.map(c => ({type: 'Feature', properties: props, geometry: {type: 'LineString', coordinates: c}})); };
  const hex = c => '#' + c.map(v => v.toString(16).padStart(2, '0')).join('');
  // región: celdas no excluidas que cumplen todas las condiciones c(i) > 0 (g = mínimo de las condiciones: borde interpolado)
  const region = (conds, props, todo) => { const g = G(), {n, cauce, rell, fuera, q, zona} = T;
    for (let i = 0; i < n; i++) { if (cauce[i] || rell[i] || fuera[i] || q[i] >= 255 || (!todo && zona[i] === 2)) { g[i] = -1; continue; } let m = Infinity; for (const c of conds) { const v = c(i); if (v < m) m = v; } g[i] = m > 0 ? 1 : -1; }
    return feat(g, props, todo ? TODO() : undefined); };
  const sol = (c, a) => ({col: hex(c), a: a / 255}), ray = (c, a) => ({col: hex(c), a: a / 255, pat: 'ray-' + c.join('-')});
  // condiciones (en decímetros; +0,5 para que "≤ nivel" quede adentro, igual que antes con celdas enteras)
  // condiciones (en decímetros, alturas enteras): "≤ nivel" es q ≤ piso(nivel), igual que la consulta y los km²
  const fl = L => Math.floor(L + 1e-6);
  const bajo = L => i => fl(L) + 0.5 - T.qe[i], sobre = L => i => T.qe[i] - fl(L) - 0.5, con = L => i => fl(L) + 0.5 - T.lc[i], sin = L => i => T.lc[i] - fl(L) - 0.5;
  const bajoQ = L => i => fl(L) + 0.5 - T.q[i], sobreQ = L => i => T.q[i] - fl(L) - 0.5;   // relieve: altura cruda sobre el cero del puerto
  // Tramos del límite del cálculo donde el agua llega a los dos lados (23/12/2026): una celda de adentro (zona 0) con agua conectada y
  // una vecina en cruz de afuera también con agua conectada (la conexión se calcula en todo el archivo). Ahí termina el cálculo, no
  // necesariamente el agua. Mismo criterio que experimentos/mapa_zonas_v2/agua_contra_limite.py; sin el cauce permanente.
  const aguaC = (i, L) => !T.cauce[i] && !T.rell[i] && !T.fuera[i] && T.q[i] < 255 && T.qe[i] <= L && T.lc[i] <= L;
  const celdaCorte = (i, L) => { if (!aguaC(i, L)) return false; const x = i % T.nx, d = T.zona[i] === 0;
    for (const j of [x > 0 ? i - 1 : -1, x < T.nx - 1 ? i + 1 : -1, i - T.nx, i + T.nx]) if (j >= 0 && j < T.n && (T.zona[j] === 0) !== d && aguaC(j, L)) return true;
    return false; };
  // nivel más alto que dibuja el modo actual (cm sobre 50 m), o null (relieve, sin datos)
  const nivelTope = () => { if (window.__relieve) return null; const m = window.__mapModo, p = proyNiveles();
    if (m === 'proy') return p ? aq(Math.max(p.p90, p.p75, p.p50, p.hoy)) : null;
    if (m === 'hist') { const sel = (histNiveles() || []).find(h => h.k === window.__histSel), v = [p && p.hoy, sel && sel.nivel].filter(x => x != null); return v.length ? aq(Math.max(...v)) : null; }
    const v = mapLevel(); return v == null ? null : aq(v); };
  // recorre la línea del límite y se queda con los tramos cuyos puntos tocan una celda de corte (de las 4 que rodean el punto)
  const cortes = L => { if (!T.zonas || L == null) return {F: [], chaco: false}; nivelConexion(); const Lf = fl(L);
    if (T.corte && T.corte.L === Lf) return T.corte;
    if (!T.fZonas) { const g2 = G(); for (let i = 0; i < T.n; i++) g2[i] = T.zona[i] === 0 ? 1 : -1; T.fZonas = lineas(g2, {zb: 1}, TODO()); }
    const kx = (T.E - T.W) / T.nx, ky = (T.N - T.S) / T.ny, F = []; let chaco = false;
    const punto = ([lo, la]) => { const gx = Math.floor((lo - T.W) / kx - 0.5), gy = Math.floor((T.N - la) / ky - 0.5); let r = -1;
      for (const [dx, dy] of [[0, 0], [1, 0], [0, 1], [1, 1]]) { const x = gx + dx, y = gy + dy; if (x < 0 || y < 0 || x >= T.nx || y >= T.ny) continue;
        const i = y * T.nx + x; if (celdaCorte(i, Lf)) { r = i; if (!T.asu[i]) return i; } }
      return r; };
    for (const f of T.fZonas) { let tramo = [], ch = false;
      const cerrar = () => { if (tramo.length > 1) { F.push({type: 'Feature', properties: {zc: 1}, geometry: {type: 'LineString', coordinates: tramo}}); if (ch) chaco = true; } tramo = []; ch = false; };
      for (const p of f.geometry.coordinates) { const i = punto(p); if (i < 0) { cerrar(); continue; } tramo.push(p); if (!T.asu[i]) ch = true; }
      cerrar(); }
    return (T.corte = {L: Lf, F, chaco}); };
  const construir = () => {
    if (!terreno()) return null; nivelConexion(); const F = [], modo = window.__mapModo;
    // cauce permanente (la consulta dice "Cauce del río o laguna"): en el tono del agua del mapa base, opacidad fija, debajo de todo;
    // así no queda un hueco blanco donde el mapa base ya muestra tierra (rellenos posteriores, parques sobre el cauce)
    if (!T.fCauce) { const g = G(); for (let i = 0; i < T.n; i++) g[i] = T.cauce[i] && !T.rell[i] && !T.fuera[i] ? 1 : -1; T.fCauce = feat(g, {col: '#d3dde6', a: 1, fija: 1}, TODO()); }
    F.push(...T.fCauce);
    if (window.__relieve) {   // altura sobre el cero del puerto, en franjas ligadas a los niveles de la página
      const cortes = [4.5, 5.5, 8, 9, 12].map(aqd), C = [COL.agua, COL.c1, COL.c2, COL.c3, COL.c4], A = [170, 170, 160, 150, 140];
      cortes.forEach((c, k) => F.push(...region(k ? [sobreQ(cortes[k - 1]), bajoQ(c)] : [bajoQ(c)], sol(C[k], A[k]), true)));   // el relieve, en toda el área
    } else if (modo === 'proy') {
      const p = proyNiveles(); if (!p) return null;
      const Ls = [p.hoy, Math.max(p.p50, p.hoy), Math.max(p.p75, p.p50, p.hoy), Math.max(p.p90, p.p75, p.p50, p.hoy)].map(aq), C = [COL.agua, COL.c1, COL.c2, COL.c3], A = [200, 200, 190, 180];
      Ls.forEach((L, k) => { const base = k ? [sobre(Ls[k - 1]), bajo(L)] : [bajo(L)];
        F.push(...region([...base, con(L)], sol(C[k], A[k])), ...region([...base, sin(L)], ray(C[k], A[k]))); });
    } else if (modo === 'hist') {
      const p = proyNiveles(), HN = histNiveles() || [], L0 = p ? aq(p.hoy) : null;
      if (L0 != null) F.push(...region([bajo(L0), con(L0)], sol(COL.agua, 200)), ...region([bajo(L0), sin(L0)], ray(COL.agua, 200)));
      const sel = HN.find(h => h.k === window.__histSel);
      if (sel) { const Ls = aq(sel.nivel), c = resolverColor(colorMapa(sel.k)), base = L0 != null ? [sobre(L0), bajo(Ls)] : [bajo(Ls)];
        F.push(...region([...base, con(Ls)], sol(c, 120)), ...region([...base, sin(Ls)], ray(c, 120))); }
      // borde de la zona conectada de cada crecida (de la más alta a la más baja, para que las bajas queden encima)
      for (const f of HN.slice().sort((a, b) => b.nivel - a.nivel)) { const L = aq(f.nivel), g = G();
        for (let i = 0; i < T.n; i++) g[i] = !T.rell[i] && !T.fuera[i] && T.zona[i] < 2 && T.lc[i] <= Math.floor(L + 1e-6) ? 1 : -1;
        F.push(...lineas(g, {col: colorMapa(f.k).startsWith('#') ? colorMapa(f.k) : hex(resolverColor(colorMapa(f.k))), a: 1})); }
    } else {
      const v = mapLevel(); if (v == null) return null;
      const L = aq(v), B = [COL.c1, COL.c2, COL.c3, COL.c4], A = [190, 175, 160, 140];
      F.push(...region([bajo(L), con(L)], sol(COL.agua, 200)), ...region([bajo(L), sin(L)], ray(COL.agua, 200)));
      // franja k = [k, k+1) m sobre el agua (como la leyenda y la consulta): 0 < r < 1, 1 ≤ r < 2, …; en cm enteros: qe − L ≥ 100k y < 100(k+1)
      B.forEach((c, k) => F.push(...region([sobre(L + 100 * k - (k ? 1 : 0)), bajo(L + 100 * (k + 1) - 1)], sol(c, A[k]))));
    }
    // rellenos posteriores al terreno: en gris, sin cálculo de agua (en todos los modos)
    const g = G(); for (let i = 0; i < T.n; i++) g[i] = T.rell[i] ? 1 : -1;
    F.push(...feat(g, sol(COL.rell, 170)));
    // límite del cálculo (25 km del puerto por el río y 5 km del cauce), en rayas
    if (T.zonas) { if (!T.fZonas) { const g2 = G(); for (let i = 0; i < T.n; i++) g2[i] = T.zona[i] === 0 ? 1 : -1; T.fZonas = lineas(g2, {zb: 1}, TODO()); }
      F.push(...T.fZonas, ...cortes(nivelTope()).F); }
    return {type: 'FeatureCollection', features: F};
  };
  // rayado (zona baja sin conexión directa con el río): un patrón por color, diagonales finas sobre un tono claro
  const patron = (id, c) => { if (!map || map.hasImage(id)) return; const k = 8, cv = document.createElement('canvas'); cv.width = cv.height = k;
    const x = cv.getContext('2d'); x.fillStyle = `rgba(${c[0]},${c[1]},${c[2]},.18)`; x.fillRect(0, 0, k, k);
    x.strokeStyle = `rgba(${c[0]},${c[1]},${c[2]},.95)`; x.lineWidth = 1.6; x.beginPath(); x.moveTo(-1, k + 1); x.lineTo(k + 1, -1); x.moveTo(-1, 1); x.lineTo(1, -1); x.moveTo(k - 1, k + 1); x.lineTo(k + 1, k - 1); x.stroke();
    map.addImage(id, {width: k, height: k, data: x.getImageData(0, 0, k, k).data}, {pixelRatio: 1}); };
  let map = null, listo = false, vista = null;
  let pendiente = false;   // al arrastrar el nivel llegan muchos eventos: se calcula una vez por cuadro de pantalla
  const actualizar = () => { if (pendiente) return; pendiente = true; requestAnimationFrame(() => { pendiente = false; actualizarYa(); }); };
  const actualizarYa = () => {
    agregarRadar();
    if (!listo) return; const fc = construir(); if (!fc) return;
    for (const f of fc.features) if (f.properties.pat) patron(f.properties.pat, f.properties.pat.slice(4).split('-').map(Number));
    const s = map.getSource('agua'); if (s) s.setData(fc);
  };

  // agua observada por radar (Sentinel-1, 12/12/2026): se dibuja una vez, cuando están el mapa y el archivo
  const agregarRadar = () => {
    if (!map || !listo || map.getSource('radar')) return;
    const rd = dash.data('radar_s1'); if (rd.status !== 'ok' || !rd.data || !rd.data.agua_b64) return;
    const primerTexto = (map.getStyle().layers.find(l => l.type === 'symbol') || {}).id;
    const R0 = rd.data, b = atob(R0.agua_b64), rc = document.createElement('canvas'); rc.width = R0.ancho; rc.height = R0.alto;
    const rx = rc.getContext('2d'), ri = rx.createImageData(R0.ancho, R0.alto), rp = new Uint32Array(ri.data.buffer);
    for (let i = 0; i < R0.ancho * R0.alto; i++) if ((b.charCodeAt(i >> 3) >> (i & 7)) & 1) rp[i] = (215 << 24) | (237 << 16) | (58 << 8) | 124;   // #7c3aed
    rx.putImageData(ri, 0, 0);
    map.addSource('radar', {type: 'canvas', canvas: rc, animate: false, coordinates: [[R0.oeste, R0.norte], [R0.este, R0.norte], [R0.este, R0.sur], [R0.oeste, R0.sur]]});
    map.addLayer({id: 'radar', type: 'raster', source: 'radar', layout: {visibility: window.__radar ? 'visible' : 'none'},
      paint: {'raster-resampling': 'nearest', 'raster-opacity': 0.75, 'raster-fade-duration': 0}}, primerTexto);
  };

  // ---------- consulta de un punto ----------
  const ERR = 'el modelo original tiene un error de ±1,7 m en terreno abierto (9 de cada 10 puntos); FABDEM le quita edificios y vegetación con un método estadístico y puede quedar bajo de más en algunos puntos';
  const consulta = ll => {
    if (!terreno()) return null;
    const x = Math.floor((ll.lng - T.W) / (T.E - T.W) * T.nx), y = Math.floor((T.N - ll.lat) / (T.N - T.S) * T.ny);
    if (x < 0 || y < 0 || x >= T.nx || y >= T.ny) return null;
    const i = y*T.nx + x, q = T.q[i], h = H(i), rel = h - T.cero;
    const div = document.createElement('div'), linea = (t, b) => { const p = document.createElement(b ? 'b' : 'p'); p.textContent = t; div.append(p); };
    if (T.fuera[i]) { linea('Fuera del área calculada', true); linea(`Más de ${T.radio} km del puerto: lejos del puerto el río tiene otra altura y el cálculo con el nivel del puerto no sirve.`); return div; }
    if (T.zona[i] === 2) { linea('Fuera del área calculada: solo relieve', true); linea(`Unos ${f2(rel)} m sobre el cero del puerto (${f2(h)} m s.n.m.). Está a más de 25 km del puerto por el río, o a más de 5 km del cauce (tierra adentro): no se calcula el agua.`); return div; }
    if (T.rell[i]) { linea('Relleno posterior al terreno (2011–2012): sin datos', true); linea('Esta zona se rellenó (avenidas costaneras, bahía) después de las tomas del modelo de terreno; el modelo no tiene su altura actual, así que no se calcula el agua acá.'); return div; }
    if (T.cauce[i]) { linea('Cauce del río o laguna', true); linea('En el modelo de terreno la superficie del agua está aplanada: no hay altura del suelo para este punto.'); return div; }
    if (q >= 255) { linea('Terreno alto', true); linea('Más de 21 m sobre el cero del puerto (más de 75,5 m s.n.m.).'); return div; }
    linea(`Unos ${f2(rel)} m sobre el cero del puerto`, true);
    linea(`(${f2(h)} m s.n.m.; ${ERR}.) Celda de ~30 m: no es la altura de una casa en particular.`);
    const dz = T.des[i] / 100;   // superficie del agua acá respecto del puerto (m), por la pendiente del río
    if (T.pend) linea(`Acá el agua está unos ${f2(Math.abs(dz))} m ${dz >= 0 ? 'más alta' : 'más baja'} que en el puerto, según la pendiente del río.`);
    if (window.__mapModo === 'nivel') {
      const v = mapLevel(); if (v != null) { const r = (T.qe[i] - Math.floor((T.cero + v - 50) * 100 + 1e-6)) / 100;
        if (r > 0) linea(`Con el río en ${f2(v)} m, este punto queda ${f2(r)} m por encima del agua según el terreno.`);
        else linea(`Con el río en ${f2(v)} m, quedaría ${f2(-r)} m por debajo del nivel del agua según el terreno` + (conectado(T.cero + v)[i] ? '.' : ', pero sin conexión directa con el río (zona baja rayada).')); }
    } else linea(`Según el terreno, el agua llegaría acá con el río en unos ${f2(rel - dz)} m en el puerto.`);
    if (T.pend) linea('El nivel se estima con la pendiente del río (cotas de los ceros, FIUNA 1996); lejos del puerto no está medido.');
    return div;
  };

  // ---------- carga diferida de MapLibre ----------
  const cargar = () => new Promise((ok, mal) => {
    if (window.maplibregl) return ok();
    const l = document.createElement('link'); l.rel = 'stylesheet'; l.href = VERS + '.css'; document.head.append(l);
    const s = document.createElement('script'); s.src = VERS + '.min.js'; s.onload = ok; s.onerror = mal; document.head.append(s);
  });
  const aviso = (el, t) => { const p = document.createElement('p'); p.className = 'err mapa-err'; p.textContent = t; el.append(p); };
  const iniciar = async el => {
    try { await cargar(); } catch (e) { aviso(el, 'No se pudo cargar el mapa interactivo.'); return; }
    if (!terreno()) return;                      // se reintenta cuando llegue el terreno (update)
    if (map) return;
    try {
      map = new maplibregl.Map({container: el, style: ESTILO, bounds: [[-57.70, -25.37], [-57.54, -25.22]], fitBoundsOptions: {padding: 8},
        maxBounds: T.amp ? [[T.amp.oeste - 0.1, T.amp.sur - 0.1], [T.amp.este + 0.1, T.amp.norte + 0.1]] : [[T.W - 0.15, T.S - 0.15], [T.E + 0.15, T.N + 0.15]], minZoom: T.amp ? 9.5 : 10, maxZoom: ZMAX,
        cooperativeGestures: true, attributionControl: false, dragRotate: false, pitchWithRotate: false, touchPitch: false, locale: {
          'CooperativeGesturesHandler.WindowsHelpText': 'Usá Ctrl + rueda del mouse para acercar o alejar el mapa',
          'CooperativeGesturesHandler.MacHelpText': 'Usá ⌘ + rueda del mouse para acercar o alejar el mapa',
          'CooperativeGesturesHandler.MobileHelpText': 'Usá dos dedos para mover el mapa',
          'NavigationControl.ZoomIn': 'Acercar', 'NavigationControl.ZoomOut': 'Alejar',
          'GeolocateControl.FindMyLocation': 'Mi ubicación', 'GeolocateControl.LocationNotAvailable': 'Ubicación no disponible',
          'AttributionControl.ToggleAttribution': 'Fuentes del mapa', 'Popup.Close': 'Cerrar'}});
    } catch (e) { aviso(el, 'Tu navegador no puede mostrar el mapa interactivo (necesita WebGL).'); return; }
    map.touchZoomRotate.disableRotation();
    // si el contenedor cambia de tamaño después de crear el mapa (la página termina de acomodarse, rota el celular, cambia
    // el ancho de la columna), MapLibre tiene que volver a medir; si no, dibuja solo una parte y deja el resto gris
    const ajustar = () => { if (!map) return; map.resize(); if (listo) actualizar(); };
    if (window.ResizeObserver) new ResizeObserver(() => requestAnimationFrame(ajustar)).observe(el);
    window.addEventListener('load', ajustar); map.once('idle', ajustar);
    map.addControl(new maplibregl.NavigationControl({showCompass: false}), 'top-right');
    // "Mi ubicación": usa la ubicación del navegador y solo centra el mapa; no se envía a ningún servidor de este sitio
    map.addControl(new maplibregl.GeolocateControl({positionOptions: {enableHighAccuracy: false, timeout: 10000}, trackUserLocation: false,
      showAccuracyCircle: true, fitBoundsOptions: {maxZoom: 15}}), 'top-right');
    map.addControl(new maplibregl.ScaleControl({unit: 'metric', maxWidth: 90}), 'bottom-left');
    map.addControl(new maplibregl.AttributionControl({compact: true,
      customAttribution: 'Terreno: FABDEM (Univ. de Bristol / Fathom), CC BY-NC-SA 4.0, derivado de Copernicus GLO-30 © DLR e.V. 2010-2014 y © Airbus 2014-2018, ESA/UE (ver Método)'}), 'bottom-right');
    // la atribución arranca cerrada (botón ⓘ): abierta tapa medio mapa en el celular
    const cerrarAtrib = () => el.querySelectorAll('.maplibregl-ctrl-attrib.maplibregl-compact-show').forEach(n => n.classList.remove('maplibregl-compact-show'));
    map.once('idle', cerrarAtrib);
    map.on('load', () => {
      // nombres en castellano cuando existen; si no, el nombre local (el estilo usa el inglés primero)
      for (const l of map.getStyle().layers) if (l.type === 'symbol' && map.getLayoutProperty(l.id, 'text-field'))
        map.setLayoutProperty(l.id, 'text-field', ['coalesce', ['get', 'name:es'], ['get', 'name']]);
      // agua del mapa base en un gris azulado apagado, para que no se confunda con el agua calculada (azul #2b6cb0)
      for (const l of map.getStyle().layers) {
        if (l.id === 'water') map.setPaintProperty(l.id, 'fill-color', '#d3dde6');
        else if (/^waterway/.test(l.id) && l.type === 'line') map.setPaintProperty(l.id, 'line-color', '#c3d0db');
        else if (/^(water_name|waterway_line_label)/.test(l.id)) map.setPaintProperty(l.id, 'text-color', '#5b6b7c');
        else if (/shield/.test(l.id)) map.setLayoutProperty(l.id, 'visibility', 'none'); }   // placas de ruta: salen vacías y tapan nombres de calles
      map.addSource('agua', {type: 'geojson', data: {type: 'FeatureCollection', features: []}, tolerance: 0.3});
      const primerTexto = (map.getStyle().layers.find(l => l.type === 'symbol') || {}).id;
      const pol = ['==', ['geometry-type'], 'Polygon'];
      map.addLayer({id: 'agua', type: 'fill', source: 'agua', filter: ['all', pol, ['!', ['has', 'pat']]],
        paint: {'fill-color': ['get', 'col'], 'fill-opacity': opExpr(), 'fill-antialias': true}}, primerTexto);
      map.addLayer({id: 'agua-ray', type: 'fill', source: 'agua', filter: ['all', pol, ['has', 'pat']],
        paint: {'fill-pattern': ['get', 'pat'], 'fill-opacity': opExpr()}}, primerTexto);
      map.addLayer({id: 'zona-borde', type: 'line', source: 'agua', filter: ['all', ['==', ['geometry-type'], 'LineString'], ['has', 'zb']],
        paint: {'line-color': '#3d4b59', 'line-width': 1.4, 'line-dasharray': [3, 2]}}, primerTexto);
      map.addLayer({id: 'agua-borde', type: 'line', source: 'agua', filter: ['all', ['==', ['geometry-type'], 'LineString'], ['!', ['has', 'zb']], ['!', ['has', 'zc']]],
        paint: {'line-color': ['get', 'col'], 'line-width': 2}}, primerTexto);
      // límite donde el agua llega a los dos lados: azul oscuro, encima de las rayas
      map.addLayer({id: 'zona-corte', type: 'line', source: 'agua', filter: ['all', ['==', ['geometry-type'], 'LineString'], ['has', 'zc']],
        layout: {'line-cap': 'round', 'line-join': 'round'}, paint: {'line-color': '#12417a', 'line-width': 3.5}}, primerTexto);
      listo = true; actualizar();
      agregarRadar();
      // límite del área calculada: afuera no hay dato (no quiere decir que no se inunde)
      const borde = T.radio ? d3.range(0, 361, 3).map(a => { const r = a * Math.PI / 180, [lo, la] = T.centro;
          return [lo + T.radio / (111.32 * Math.cos(la * Math.PI / 180)) * Math.cos(r), la + T.radio / 111.32 * Math.sin(r)]; })
        : [[T.W, T.N], [T.E, T.N], [T.E, T.S], [T.W, T.S], [T.W, T.N]];
      if (!T.zonas) map.addSource('area', {type: 'geojson', data: {type: 'Feature', properties: {}, geometry: {type: 'LineString', coordinates: borde}}});
      if (!T.zonas) map.addLayer({id: 'area', type: 'line', source: 'area', paint: {'line-color': '#5f5d57', 'line-width': 1.2, 'line-dasharray': [3, 2]}});
      // hidrómetro como capa del mapa (así los nombres de la ciudad se acomodan y no quedan tapados)
      map.addSource('puerto', {type: 'geojson', data: {type: 'Feature', properties: {t: 'Puerto (hidrómetro)'}, geometry: {type: 'Point', coordinates: PUERTO}}});
      map.addLayer({id: 'puerto-p', type: 'circle', source: 'puerto', paint: {'circle-radius': 4.5, 'circle-color': '#0b3a6e', 'circle-stroke-color': '#fff', 'circle-stroke-width': 1.5}});
      map.addLayer({id: 'puerto-t', type: 'symbol', source: 'puerto', layout: {'text-field': ['get', 't'], 'text-font': ['Noto Sans Bold'],
        'text-size': 11, 'text-anchor': 'left', 'text-offset': [0.7, 0], 'text-allow-overlap': false},
        paint: {'text-color': '#0b3a6e', 'text-halo-color': 'rgba(255,255,255,.9)', 'text-halo-width': 1.5}});
      el.dataset.listo = '1';
    });
    map.on('error', e => { if (!el.dataset.avisado && e && e.error && /style|tiles|Failed to fetch/i.test(String(e.error.message || ''))) { el.dataset.avisado = '1'; aviso(el.parentElement, 'No se pudo cargar el mapa de calles (OpenFreeMap). La capa de agua puede verse sin calles de fondo.'); } });
    // área ampliada: se baja recién cuando el mapa muestra algo fuera del recorte inicial
    if (T.amp) { const zw = map.cameraForBounds([[T.W, (T.S + T.N) / 2], [T.E, (T.S + T.N) / 2]]).zoom, zh = map.cameraForBounds([[(T.W + T.E) / 2, T.S], [(T.W + T.E) / 2, T.N]]).zoom;
      map.jumpTo({center: [(T.W + T.E) / 2, (T.S + T.N) / 2], zoom: Math.max(zw, zh) + 0.05}); }
    map.__z0 = map.getZoom();
    map.on('moveend', async () => { if (!T || !T.amp || window.__terrAmp || map.__bajando) return;
      // se baja cuando la vista muestra algo fuera del recorte (más de ~300 m) o el usuario se aleja: el encuadre inicial entra completo
      // en el recorte, así que al entrar no se baja
      const b = map.getBounds(), d = 0.003, fuera = b.getWest() < T.W - d || b.getEast() > T.E + d || b.getSouth() < T.S - d || b.getNorth() > T.N + d;
      if (!fuera && (map.__z0 == null || map.getZoom() > map.__z0 - 0.3)) return;   // si la vista ya sale del recorte, no espera nada más
      map.__bajando = true; const t0 = performance.now();
      try { const r = await fetch('data/' + T.amp.archivo); window.__terrAmp = await r.json(); window.__terrAmpMs = Math.round(performance.now() - t0); T = null;
        // el recorte inicial ya no se usa: se sueltan sus textos codificados (el ampliado trae las mismas celdas)
        { const ti = dash.data('terreno'); if (ti && ti.data) for (const k of ['alturas_b64', 'clases_b64', 'relleno_b64', 'zona_b64', 'desnivel_b64']) delete ti.data[k]; } actualizar(); for (const n of ['mapa-km2']) dash.draw(n); }
      catch (e) { map.__bajando = false; } });
    map.on('click', e => { const c = consulta(e.lngLat); if (c) new maplibregl.Popup({maxWidth: '270px', className: 'mpop'}).setLngLat(e.lngLat).setDOMContent(c).addTo(map); });
    window.__mapa = map;
  };

  dash.draw('mapa', {
    mount: el => {
      el.setAttribute('aria-label', 'Mapa interactivo de Asunción con las zonas bajas cercanas al río coloreadas según el nivel');
      const obs = new IntersectionObserver(es => { if (es.some(e => e.isIntersecting)) { obs.disconnect(); vista = el; iniciar(el); } }, {rootMargin: '800px 0px'});
      obs.observe(el);
      return {};
    },
    update: el => { if (vista && !map) iniciar(el); else actualizar(); }
  });
})();
