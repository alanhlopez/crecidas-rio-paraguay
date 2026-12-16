// mapa.js — mapa interactivo de zonas bajas de Asunción: MapLibre + mosaicos vectoriales de OpenFreeMap (datos de OpenStreetMap).
// La capa de agua se calcula en el navegador con el terreno (FABDEM, derivado de Copernicus GLO-30, celdas de ~30 m) y se dibuja SIN suavizar:
// cada celda es un cuadrado (remuestreo "nearest"). MapLibre se carga recién cuando la sección del mapa se acerca a la pantalla.
// Conexión con el río: una celda baja cuenta como "bajo el agua" solo si se llega a ella desde el cauce pasando por celdas
// también por debajo del nivel (vecinas en cruz). Las demás se dibujan rayadas: "zona baja sin conexión directa con el río".
(function(){
  const {f2} = window.RP;
  const sec = document.getElementById('mapa'); if (!sec) return;
  const Q = new URLSearchParams(location.search);
  const ZMAX = Math.min(18, Math.max(12, +Q.get('zmax') || 16));   // ?zmax=17 solo para comparar capturas
  const ESTILO = 'https://tiles.openfreemap.org/styles/positron';
  const PUERTO = [-57.64137, -25.27590];   // cero de la regla principal (CEMIT-UNA, DMH y FIUNA, 28/9/2024)
  const R = 3;                              // píxeles del lienzo por celda (permite el rayado)
  const COL = {agua:[43,108,176], c1:[192,57,43], c2:[230,126,34], c3:[241,196,15], c4:[247,231,161], rell:[128,128,128]};
  const VERS = 'vendor/maplibre-gl.4.7.1';

  // ---------- terreno ----------
  let T = null;
  const terreno = () => {
    const t = dash.data('terreno');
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
    T = {src: t.data.alturas_b64.length, q, nx, ny, n, cauce, asu, rell, fuera, radio, centro: t.data.centro_radio, cero: +t.data.cero_hidrometrico_msnm,
         W: +t.data.oeste, E: +t.data.este, N: +t.data.norte, S: +t.data.sur, km2: (+t.data.celda_m2 || 861) / 1e6, cache: new Map()};
    return T;
  };
  const H = i => 50 + T.q[i] / 10;
  // celdas bajo `lim` (m s.n.m.) conectadas al cauce; se guarda el resultado de los últimos niveles pedidos
  const conectado = lim => {
    const k = lim.toFixed(2); if (T.cache.has(k)) return T.cache.get(k);
    const {nx, ny, n, q, cauce} = T, m = new Uint8Array(n), pila = new Int32Array(n); let top = 0;
    const qlim = (lim - 50) * 10 + 1e-6;
    for (let i = 0; i < n; i++) if (cauce[i] && q[i] <= qlim) { m[i] = 1; pila[top++] = i; }
    while (top) { const i = pila[--top], x = i % nx;
      if (x > 0 && !m[i-1] && q[i-1] <= qlim) { m[i-1] = 1; pila[top++] = i-1; }
      if (x < nx-1 && !m[i+1] && q[i+1] <= qlim) { m[i+1] = 1; pila[top++] = i+1; }
      if (i >= nx && !m[i-nx] && q[i-nx] <= qlim) { m[i-nx] = 1; pila[top++] = i-nx; }
      if (i < n-nx && !m[i+nx] && q[i+nx] <= qlim) { m[i+nx] = 1; pila[top++] = i+nx; } }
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
  const setLevel = v => { window.__mapLvl = Math.round(v*100)/100; redibujar(); };
  document.querySelectorAll('#mapa-ctrl .mbtn').forEach(b => b.addEventListener('click', () => {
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
  if (opIn) opIn.addEventListener('input', () => { if (map && map.getLayer('agua')) map.setPaintProperty('agua', 'raster-opacity', opacidad()); });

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
    if (!terreno()) { el.textContent = ''; return; }
    const m = window.__mapModo, p = proyNiveles();
    const v = m === 'nivel' ? mapLevel() : (p ? p.hoy : null);
    if (v == null) { el.textContent = ''; return; }
    const lim = T.cero + v, con = conectado(lim), qlim = (lim - 50) * 10 + 1e-6;
    let a = 0, c = 0, ais = 0;
    for (let i = 0; i < T.n; i++) { if (T.cauce[i] || T.rell[i] || T.q[i] > qlim) continue; if (!con[i]) ais++; else if (T.asu[i]) a++; else c++; }
    el.textContent = `Con el río en ${f2(v)} m${m === 'nivel' ? '' : ' (último dato)'}, quedarían bajo el agua según el terreno, sin contar el cauce permanente: ${fkm(a*T.km2)} km² del lado de Asunción y ${fkm(c*T.km2)} km² del lado del Chaco${T.radio ? ' (incluye Clorinda, Argentina)' : ''}${T.radio ? `, hasta ${T.radio} km del puerto` : ''}. Zonas bajas sin conexión directa con el río (rayadas): ${fkm(ais*T.km2)} km².`;
  });

  // ---------- capa de agua (lienzo) ----------
  let cv = null, map = null, listo = false, vista = null;
  const pintar = () => {
    if (!terreno() || !cv) return false;
    const {nx, ny, n} = T, NX = nx*R, NY = ny*R;
    if (cv.width !== NX) { cv.width = NX; cv.height = NY; }
    const ctx = cv.getContext('2d'), im = ctx.createImageData(NX, NY), d = new Uint32Array(im.data.buffer);
    const px = (c, a) => (a << 24) | (c[2] << 16) | (c[1] << 8) | c[0];     // little-endian RGBA
    // relleno: lleno, o rayado (diagonales continuas: un píxel de cada R a color pleno, el resto muy claro)
    const put = (i, c, a, ray) => { const x0 = (i % nx) * R, y0 = ((i / nx) | 0) * R, lleno = px(c, a), raya = px(c, 235), claro = px(c, 45);
      for (let dy = 0; dy < R; dy++) { const fila = (y0 + dy) * NX; for (let dx = 0; dx < R; dx++) d[fila + x0 + dx] = !ray ? lleno : ((x0 + dx + y0 + dy) % R === 0 ? raya : claro); } };
    const modo = window.__mapModo;
    // los rellenos se pintan primero en gris y put() ya no los toca
    const put0 = put;
    for (let i = 0; i < n; i++) if (T.rell[i]) put0(i, COL.rell, 170, false);
    const putA = (i, c, a, ray) => { if (!T.rell[i]) put0(i, c, a, ray); };
    if (window.__relieve) {   // altura sobre el cero del puerto, en franjas ligadas a los niveles de la página
      const cortes = [4.5, 5.5, 8, 9, 12], C = [COL.agua, COL.c1, COL.c2, COL.c3, COL.c4], A = [170, 170, 160, 150, 140];
      for (let i = 0; i < n; i++) { if (T.cauce[i] || T.q[i] >= 255) continue; const r = H(i) - T.cero;
        const k = cortes.findIndex(c => r <= c); if (k >= 0) putA(i, C[k], A[k], false); }
    } else if (modo === 'proy') {
      const p = proyNiveles(); if (!p) return false;
      const Ls = [p.hoy, Math.max(p.p50, p.hoy), Math.max(p.p75, p.p50, p.hoy), Math.max(p.p90, p.p75, p.p50, p.hoy)].map(v => T.cero + v);
      const C = [COL.agua, COL.c1, COL.c2, COL.c3], A = [200, 200, 190, 180], M = Ls.map(conectado);
      for (let i = 0; i < n; i++) { const h = H(i);
        for (let k = 0; k < 4; k++) if (h <= Ls[k]) { putA(i, C[k], A[k], !M[k][i]); break; } }
    } else if (modo === 'hist') {
      const p = proyNiveles(), HN = histNiveles() || [], L0 = p ? T.cero + p.hoy : null, M0 = L0 != null ? conectado(L0) : null;
      const sel = HN.find(h => h.k === window.__histSel), cSel = sel ? resolverColor(colorMapa(sel.k)) : null;
      const Ls = sel ? T.cero + sel.nivel : null, Ms = sel ? conectado(Ls) : null;
      for (let i = 0; i < n; i++) { const h = H(i);
        if (L0 != null && h <= L0) putA(i, COL.agua, 200, !M0[i]);
        else if (sel && h <= Ls) putA(i, cSel, 120, !Ms[i]); }
      // borde de la zona conectada de cada crecida (de la más alta a la más baja, para que las bajas queden encima)
      for (const f of HN.slice().sort((a, b) => b.nivel - a.nivel)) {
        const M = conectado(T.cero + f.nivel), c = resolverColor(colorMapa(f.k));
        for (let y = 1; y < ny-1; y++) for (let x = 1; x < nx-1; x++) { const i = y*nx + x;
          if (M[i] && !T.cauce[i] && (!M[i-1] || !M[i+1] || !M[i-nx] || !M[i+nx])) putA(i, c, 255, false); }
      }
    } else {
      const v = mapLevel(); if (v == null) return false;
      const lim = T.cero + v, M = conectado(lim), B = [COL.c1, COL.c2, COL.c3, COL.c4], A = [190, 175, 160, 140];
      for (let i = 0; i < n; i++) { const r = H(i) - lim;
        if (r <= 0) putA(i, COL.agua, 200, !M[i]);
        else if (r < 4) { const k = Math.floor(r); putA(i, B[k], A[k], false); } }
    }
    ctx.putImageData(im, 0, 0);
    return true;
  };
  const actualizar = () => {
    agregarRadar();
    if (!pintar() || !listo) return;
    const s = map.getSource('agua'); if (!s) return;
    s.play(); map.once('render', () => s.pause()); map.triggerRepaint();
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
    if (T.rell[i]) { linea('Relleno posterior al terreno (2011–2012): sin datos', true); linea('Esta zona se rellenó (avenidas costaneras, bahía) después de las tomas del modelo de terreno; el modelo no tiene su altura actual, así que no se calcula el agua acá.'); return div; }
    if (T.cauce[i]) { linea('Cauce del río o laguna', true); linea('En el modelo de terreno la superficie del agua está aplanada: no hay altura del suelo para este punto.'); return div; }
    if (q >= 255) { linea('Terreno alto', true); linea('Más de 21 m sobre el cero del puerto (más de 75,5 m s.n.m.).'); return div; }
    linea(`Unos ${f2(rel)} m sobre el cero del puerto`, true);
    linea(`(${f2(h)} m s.n.m.; ${ERR}.) Celda de ~30 m: no es la altura de una casa en particular.`);
    if (window.__mapModo === 'nivel') {
      const v = mapLevel(); if (v != null) { const r = h - (T.cero + v);
        if (r > 0) linea(`Con el río en ${f2(v)} m, este punto queda ${f2(r)} m por encima del agua según el terreno.`);
        else linea(`Con el río en ${f2(v)} m, quedaría ${f2(-r)} m por debajo del nivel del agua según el terreno` + (conectado(T.cero + v)[i] ? '.' : ', pero sin conexión directa con el río (zona baja rayada).')); }
    } else linea(`Según el terreno, el agua llegaría acá con el río en unos ${f2(rel)} m en el puerto.`);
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
      map = new maplibregl.Map({container: el, style: ESTILO, bounds: [[T.W, T.S], [T.E, T.N]], fitBoundsOptions: {padding: 8},
        maxBounds: [[T.W - 0.15, T.S - 0.15], [T.E + 0.15, T.N + 0.15]], minZoom: 10, maxZoom: ZMAX,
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
      cv = cv || document.createElement('canvas'); pintar();
      map.addSource('agua', {type: 'canvas', canvas: cv, animate: false, coordinates: [[T.W, T.N], [T.E, T.N], [T.E, T.S], [T.W, T.S]]});
      const primerTexto = (map.getStyle().layers.find(l => l.type === 'symbol') || {}).id;
      map.addLayer({id: 'agua', type: 'raster', source: 'agua',
        paint: {'raster-resampling': 'nearest', 'raster-opacity': opacidad(), 'raster-fade-duration': 0}}, primerTexto);
      listo = true; actualizar();
      agregarRadar();
      // límite del área calculada: afuera no hay dato (no quiere decir que no se inunde)
      const borde = T.radio ? d3.range(0, 361, 3).map(a => { const r = a * Math.PI / 180, [lo, la] = T.centro;
          return [lo + T.radio / (111.32 * Math.cos(la * Math.PI / 180)) * Math.cos(r), la + T.radio / 111.32 * Math.sin(r)]; })
        : [[T.W, T.N], [T.E, T.N], [T.E, T.S], [T.W, T.S], [T.W, T.N]];
      map.addSource('area', {type: 'geojson', data: {type: 'Feature', properties: {}, geometry: {type: 'LineString', coordinates: borde}}});
      map.addLayer({id: 'area', type: 'line', source: 'area', paint: {'line-color': '#5f5d57', 'line-width': 1.2, 'line-dasharray': [3, 2]}});
      // hidrómetro como capa del mapa (así los nombres de la ciudad se acomodan y no quedan tapados)
      map.addSource('puerto', {type: 'geojson', data: {type: 'Feature', properties: {t: 'Puerto (hidrómetro)'}, geometry: {type: 'Point', coordinates: PUERTO}}});
      map.addLayer({id: 'puerto-p', type: 'circle', source: 'puerto', paint: {'circle-radius': 4.5, 'circle-color': '#0b3a6e', 'circle-stroke-color': '#fff', 'circle-stroke-width': 1.5}});
      map.addLayer({id: 'puerto-t', type: 'symbol', source: 'puerto', layout: {'text-field': ['get', 't'], 'text-font': ['Noto Sans Bold'],
        'text-size': 11, 'text-anchor': 'left', 'text-offset': [0.7, 0], 'text-allow-overlap': false},
        paint: {'text-color': '#0b3a6e', 'text-halo-color': 'rgba(255,255,255,.9)', 'text-halo-width': 1.5}});
      el.dataset.listo = '1';
    });
    map.on('error', e => { if (!el.dataset.avisado && e && e.error && /style|tiles|Failed to fetch/i.test(String(e.error.message || ''))) { el.dataset.avisado = '1'; aviso(el.parentElement, 'No se pudo cargar el mapa de calles (OpenFreeMap). La capa de agua puede verse sin calles de fondo.'); } });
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
