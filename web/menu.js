// menu.js — barra de secciones: marca la sección en pantalla y hace que los links directos (#mapa, #cuenca, ...) lleguen
// bien aunque los gráficos de arriba se dibujen después y cambien la altura de la página.
// #proyeccion=<vista> (corto.js) cuenta como la sección Proyección.
(function(){
  const menu = document.getElementById('menu'); if (!menu) return;
  const links = [...menu.querySelectorAll('a[href^="#"]')];
  const secs = links.map(a => document.getElementById(a.getAttribute('href').slice(1))).filter(Boolean);
  const alto = () => menu.offsetHeight + 12;

  // Sección actual: la última cuyo comienzo ya pasó por debajo de la barra
  let actual = null;
  const marcar = () => {
    const y = alto(); let s = secs[0];
    for (const x of secs) if (x.getBoundingClientRect().top <= y) s = x;
    if (window.innerHeight + scrollY >= document.documentElement.scrollHeight - 2) s = secs[secs.length - 1];
    if (s === actual) return; actual = s;
    for (const a of links) {
      const on = a.getAttribute('href') === '#' + s.id;
      if (on) a.setAttribute('aria-current', 'true'); else a.removeAttribute('aria-current');
      if (on) {   // en el celular, que el link activo quede a la vista dentro de la barra (sin mover la página)
        const ul = a.parentElement.parentElement, l = a.offsetLeft, r = l + a.offsetWidth;
        if (l < ul.scrollLeft || r > ul.scrollLeft + ul.clientWidth) ul.scrollTo({left: l - 16, behavior: 'smooth'});
      }
    }
  };
  let pend = false;
  addEventListener('scroll', () => { if (!pend) { pend = true; requestAnimationFrame(() => { pend = false; marcar(); }); } }, {passive: true});
  addEventListener('resize', marcar);

  // Link directo: mientras los gráficos se dibujan, la sección se corre; se vuelve a llevar a su lugar hasta que la
  // persona toque la página o pasen 10 s.
  const destino = () => {
    const h = decodeURIComponent(location.hash.slice(1)); if (!h) return null;
    const id = h.startsWith('proyeccion=') ? 'proyeccion' : h;
    return secs.find(x => x.id === id) || null;
  };
  let seguir = null;
  const ir = (el) => {
    clearInterval(seguir); if (!el) return;
    const fin = Date.now() + 10000;
    const ubicar = () => { const d = el.getBoundingClientRect().top - (parseFloat(getComputedStyle(el).scrollMarginTop) || 0);
      if (Math.abs(d) > 2) window.scrollTo({top: scrollY + d, behavior: 'instant'}); };
    ubicar();
    seguir = setInterval(() => { if (Date.now() > fin) return clearInterval(seguir); ubicar(); }, 250);
  };
  const soltar = () => clearInterval(seguir);
  for (const ev of ['wheel', 'touchstart', 'keydown', 'pointerdown']) addEventListener(ev, soltar, {passive: true});
  // Click en el menú: el navegador baja solo (scroll-margin-top); solo se corta el seguimiento de un link anterior
  menu.addEventListener('click', soltar);
  if (destino()) { if ('scrollRestoration' in history) history.scrollRestoration = 'manual'; ir(destino()); }
  marcar();
})();
