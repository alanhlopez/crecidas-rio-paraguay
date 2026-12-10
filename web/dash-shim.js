// dash-shim.js — reemplazo mínimo de la API `dash` del dashboard de Claude ("Data"),
// para servir la página como sitio estático. Implementa solo lo que usan core.js, charts.js, corto.js y cuenca.js:
//   dash.data(id) -> {status, data}   dash.calc(id, {inputs, fn})   dash.draw(name, fn | {mount, update})   dash.colors
// Los datasets se declaran en datasets.json (id -> archivo dentro de data/). CSV: todas las celdas llegan como texto.
(function () {
  const reg = { draws: {}, calcs: {}, data: {}, made: new Map() };
  const PALETTE = ['#2f6fb0', '#c2410c', '#15803d', '#7c3aed', '#b45309', '#0e7490', '#be185d', '#4d7c0f'];

  function calcVal(id) {
    const s = reg.calcs[id];
    const ins = s.inputs.map(i => window.dash.data(i));
    if (ins.some(a => a.status === 'loading')) return { status: 'loading', data: null };
    if (ins.some(a => a.status !== 'ok')) return { status: 'error', data: null };
    try { return { status: 'ok', data: s.fn(...ins.map(a => a.data)) }; }
    catch (e) { console.error('calc', id, e); return { status: 'error', data: null, message: String(e) }; }
  }
  function renderOne(name) {
    const spec = reg.draws[name];
    document.querySelectorAll(`[data-draw="${name}"]`).forEach(el => {
      try {
        if (typeof spec === 'function') spec(el);
        else {
          let m = reg.made.get(el);
          if (!m) { m = (spec.mount && spec.mount(el)) || {}; reg.made.set(el, m); }
          if (spec.update) spec.update(el, m);
        }
      } catch (e) { console.error('draw', name, e); }
    });
  }
  const renderAll = () => Object.keys(reg.draws).forEach(renderOne);

  window.dash = {
    colors: PALETTE,
    data(id) { return reg.calcs[id] ? calcVal(id) : (reg.data[id] || { status: 'loading', data: [] }); },
    calc(id, spec) { reg.calcs[id] = spec; },
    // dash.draw(name, fn) registra y dibuja; dash.draw(name) sin función vuelve a dibujar (lo usan los botones)
    draw(name, spec) { if (spec !== undefined) reg.draws[name] = spec; if (reg.draws[name]) renderOne(name); },
    onData(fn) { fn(); },
    params() { return {}; }, setParams() {}, resetParams() {}, refresh() {}
  };

  async function load() {
    const cfg = await (await fetch('datasets.json', { cache: 'no-cache' })).json();
    await Promise.all(Object.entries(cfg).map(async ([id, file]) => {
      try {
        const r = await fetch('data/' + file, { cache: 'no-cache' });
        if (!r.ok) throw new Error('HTTP ' + r.status);
        const d = file.endsWith('.json') ? await r.json() : d3.csvParse(await r.text());
        // Un JSON {rows, meta, ...} llega como filas, con meta aparte y el JSON completo en .json (p. ej. indicadores)
        if (d && !Array.isArray(d) && Array.isArray(d.rows)) reg.data[id] = { status: 'ok', data: d.rows, meta: d.meta, json: d, columns: Object.keys(d.rows[0] || {}) };
        else reg.data[id] = { status: 'ok', data: d, columns: d.columns };
      } catch (e) { reg.data[id] = { status: 'error', data: [], message: String(e) }; console.error('dataset', id, e); }
    }));
    document.querySelectorAll('.dash-skeleton').forEach(el => el.classList.remove('dash-skeleton'));
    renderAll();
  }
  window.addEventListener('DOMContentLoaded', load);
  let t; window.addEventListener('resize', () => { clearTimeout(t); t = setTimeout(renderAll, 150); });
})();
