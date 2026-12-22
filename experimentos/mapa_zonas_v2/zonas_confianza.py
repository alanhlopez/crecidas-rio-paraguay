"""Zonas de confianza del mapa ampliado (opción 1 aprobada el 22/12/2026; rama mapa-confianza, sin publicar).
Agrega a terreno_ampliado.json (mismo FABDEM, otro recorte, de scripts/pipeline/build_mapa.py) el campo zona_b64, 2 bits por celda:
  0 = hasta 5 km del puerto por el río (y a menos de 5 km del cauce principal): agua calculada como hoy;
  1 = de 5 a 15 km por el río (y a menos de 5 km del cauce): agua calculada, marcada "calculado con el nivel del puerto; acá el
      nivel real puede ser distinto y no está medido";
  2 = más de 15 km por el río, o a más de 5 km del cauce principal (tierra adentro: Luque, San Lorenzo): solo relieve, sin agua.
Distancia por el río: camino más corto dentro del cauce principal (componente del cauce permanente que toca el puerto) desde la celda
de cauce más cercana al puerto; cada celda toma la de la celda de cauce principal más cercana. Argentina NO se enmascara.
Uso: python zonas_confianza.py  (con rasterio/scipy no hace falta: solo numpy y scipy)"""
import base64, heapq, json, math
from pathlib import Path
import numpy as np
from scipy import ndimage
P = Path(__file__).parent / 'terreno_ampliado.json'
T = json.load(open(P)); nx, ny = T['ancho'], T['alto']; W, E, N, S = T['oeste'], T['este'], T['norte'], T['sur']
dec = lambda s: np.frombuffer(base64.b64decode(s), 'uint8')
p = dec(T['clases_b64']); cl = np.stack([(p >> (2 * k)) & 3 for k in range(4)], 1).ravel()[:nx * ny].reshape(ny, nx); cauce = (cl & 1).astype(bool)
dx = (E - W) / nx * 111320 * math.cos(math.radians((N + S) / 2)); dy = (N - S) / ny * 110570
lab, _ = ndimage.label(cauce, structure=np.ones((3, 3)))
PUERTO = (-57.64137, -25.27590); r0, c0 = int((N - PUERTO[1]) / (N - S) * ny), int((PUERTO[0] - W) / (E - W) * nx)
idx = np.argwhere(cauce); j = ((idx[:, 0] - r0) ** 2 + (idx[:, 1] - c0) ** 2).argmin(); s0 = tuple(idx[j]); principal = lab == lab[s0]
dist = np.full((ny, nx), np.inf); dist[s0] = 0; h = [(0.0, s0)]
pasos = [(a, b, math.hypot(a * dy, b * dx)) for a in (-1, 0, 1) for b in (-1, 0, 1) if a or b]
while h:
    d, (r, c) = heapq.heappop(h)
    if d > dist[r, c]: continue
    for a, b, w in pasos:
        rr, cc = r + a, c + b
        if 0 <= rr < ny and 0 <= cc < nx and principal[rr, cc] and d + w < dist[rr, cc]: dist[rr, cc] = d + w; heapq.heappush(h, (d + w, (rr, cc)))
edt, (ri, ci) = ndimage.distance_transform_edt(~principal, sampling=(dy, dx), return_indices=True)
km_rio = dist[ri, ci] / 1000; km_cauce = edt / 1000
zona = np.where((km_rio <= 5) & (km_cauce <= 5), 0, np.where((km_rio <= 15) & (km_cauce <= 5), 1, 2)).astype('uint8')
flat = np.concatenate([zona.ravel(), np.zeros((-zona.size) % 4, 'uint8')]).reshape(-1, 4)
T['zona_b64'] = base64.b64encode((flat[:, 0] | (flat[:, 1] << 2) | (flat[:, 2] << 4) | (flat[:, 3] << 6)).astype('uint8').tobytes()).decode()
T['meta'].append({"label": "Zonas de confianza", "value": "Hasta 5 km del puerto por el río: agua calculada con el nivel del puerto. De 5 a 15 km: también, pero acá el nivel real puede ser distinto y no está medido. Más lejos, o a más de 5 km del cauce principal: solo relieve. La distancia es por el cauce principal (camino más corto) desde el puerto."})
json.dump(T, open(P, 'w'), ensure_ascii=False)
print('celdas por zona:', {k: int((zona == k).sum()) for k in (0, 1, 2)}, '· km² por zona:', {k: round(float((zona == k).sum()) * T['celda_m2'] / 1e6) for k in (0, 1, 2)})
for nom, (lo, la) in {'Villa Hayes': (-57.523, -25.093), 'Mariano Roque Alonso': (-57.532, -25.208), 'Lambaré': (-57.606, -25.346), 'Villa Elisa': (-57.592, -25.368), 'Luque': (-57.487, -25.270), 'San Lorenzo': (-57.509, -25.340), 'Villeta': (-57.563, -25.505), 'Chacarita': (-57.640, -25.280)}.items():
    r, c = int((N - la) / (N - S) * ny), int((lo - W) / (E - W) * nx); print(f'  {nom}: zona {zona[r, c]}, {km_rio[r, c]:.1f} km por el río, {km_cauce[r, c]:.1f} km del cauce')
