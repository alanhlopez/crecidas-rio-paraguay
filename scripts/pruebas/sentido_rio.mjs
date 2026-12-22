// Prueba fija del sentido río arriba / río abajo del mapa publicado (23/12/2026). Lee los terrenos de web/data y el desnivel de la
// superficie del agua respecto del puerto (desnivel_b64, cm por bloque): Mariano Roque Alonso y Limpio (río arriba) tienen que dar el
// agua MÁS ALTA que el puerto; Lambaré y Villa Elisa (río abajo), MÁS BAJA. Donde un punto cae en los dos terrenos (inicial y
// ampliado), los dos tienen que dar el mismo valor. Sale con código 1 si algo falla. Uso: node sentido_rio.mjs [carpeta web/data]
import fs from 'fs'; import path from 'path';
const dir = process.argv[2] || path.join(path.dirname(new URL(import.meta.url).pathname), '../../web/data');
const LUG = {'Mariano Roque Alonso': [-57.532, -25.208, +1], 'Limpio': [-57.486, -25.166, +1], 'Lambaré': [-57.606, -25.346, -1], 'Villa Elisa': [-57.592, -25.368, -1]};
const T = ['terreno_inicial.json', 'terreno_ampliado.json'].map(f => [f, JSON.parse(fs.readFileSync(path.join(dir, f), 'utf8'))]);
const des = (t, lo, la) => { const nx = t.ancho, ny = t.alto, x = Math.floor((lo - t.oeste) / (t.este - t.oeste) * nx), y = Math.floor((t.norte - la) / (t.norte - t.sur) * ny);
  if (x < 0 || y < 0 || x >= nx || y >= ny || !t.desnivel_b64) return null;
  const b = Buffer.from(t.desnivel_b64, 'base64'), B = t.desnivel_bloque, bw = Math.ceil(nx / B); return new Int8Array(b.buffer, b.byteOffset, b.length)[Math.floor(y / B) * bw + Math.floor(x / B)]; };
const fallas = [];
for (const [nom, [lo, la, signo]] of Object.entries(LUG)) {
  const v = T.map(([f, t]) => [f, des(t, lo, la)]).filter(([, d]) => d !== null);
  if (!v.length) { fallas.push(`${nom}: no cae en ningún terreno`); continue; }
  for (const [f, d] of v) if (Math.sign(d) !== signo) fallas.push(`${nom} (${f}): el agua da ${d > 0 ? '+' : ''}${d} cm respecto del puerto; tendría que ser ${signo > 0 ? 'MÁS ALTA' : 'MÁS BAJA'}`);
  if (v.length === 2 && v[0][1] !== v[1][1]) fallas.push(`${nom}: el inicial da ${v[0][1]} cm y el ampliado ${v[1][1]} cm`);
  console.log(`${nom.padEnd(21)} ${v.map(([f, d]) => `${f.replace('terreno_', '').replace('.json', '')} ${d > 0 ? '+' : ''}${d} cm`).join(' · ')}`);
}
if (fallas.length) { console.log('FALLA (sentido del río):\n  ' + fallas.join('\n  ')); process.exit(1); }
console.log('OK: río arriba el agua da más alta que en el puerto y río abajo más baja.');
