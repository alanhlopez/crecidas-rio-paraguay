"""Distancia a lo largo del río desde el puerto de Asunción hasta la orilla más cercana a cada localidad de Gran Asunción, y cuánto
cambiaría el nivel del agua con distintas pendientes. Cauce: máscara de agua del Copernicus GLO-30 (WBM = 3, misma grilla que el
terreno del mapa). Solo para decidir cómo tratar la pendiente; no cambia el mapa.
Coordenadas de las localidades: centro aproximado (para elegir el tramo de río más cercano), no límites municipales."""
import heapq, json, math
import numpy as np, rasterio
from rasterio.windows import from_bounds
W, S, E, N = -57.80, -25.56, -57.38, -25.04
WBM = 'https://copernicus-dem-30m.s3.amazonaws.com/Copernicus_DSM_COG_10_S26_00_W058_00_DEM/AUXFILES/Copernicus_DSM_COG_10_S26_00_W058_00_WBM.tif'
with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR', AWS_NO_SIGN_REQUEST='YES'):
    with rasterio.open(WBM) as s:
        win = from_bounds(W, S, E, N, s.transform); m = s.read(1, window=win) == 3; tr = s.window_transform(win)
ny, nx = m.shape; dx = abs(tr.a) * 111320 * math.cos(math.radians((N + S) / 2)); dy = abs(tr.e) * 110570
rc = lambda lon, lat: (int((lat - tr.f) / tr.e), int((lon - tr.c) / tr.a))
# el cauce principal: la componente de agua más grande conectada al puerto
PUERTO = (-57.64137, -25.27590)
idx = np.argwhere(m); r0, c0 = rc(*PUERTO)
d2 = (idx[:, 0] - r0) ** 2 + (idx[:, 1] - c0) ** 2; s0 = tuple(idx[d2.argmin()])
dist = np.full(m.shape, np.inf); dist[s0] = 0; h = [(0.0, s0)]
pasos = [(a, b, math.hypot(a * dy, b * dx)) for a in (-1, 0, 1) for b in (-1, 0, 1) if a or b]
while h:
    d, (r, c) = heapq.heappop(h)
    if d > dist[r, c]: continue
    for a, b, w in pasos:
        rr, cc = r + a, c + b
        if 0 <= rr < ny and 0 <= cc < nx and m[rr, cc] and d + w < dist[rr, cc]: dist[rr, cc] = d + w; heapq.heappush(h, (d + w, (rr, cc)))
ok = np.isfinite(dist); pts = np.argwhere(ok)
LOC = {'Villa Hayes': (-57.523, -25.093), 'Limpio': (-57.486, -25.166), 'Mariano Roque Alonso': (-57.532, -25.208), 'Luque': (-57.487, -25.270),
       'San Lorenzo': (-57.509, -25.340), 'Lambaré': (-57.606, -25.346), 'Villa Elisa': (-57.592, -25.368), 'Ñemby': (-57.535, -25.394),
       'San Antonio': (-57.547, -25.421), 'Villeta': (-57.563, -25.505)}
out = {}
for k, (lon, lat) in LOC.items():
    r, c = rc(lon, lat); dd = np.hypot((pts[:, 0] - r) * dy, (pts[:, 1] - c) * dx); j = dd.argmin(); rr, cc = pts[j]
    # signo: río arriba (norte del puerto) positivo
    lat_o = tr.f + (rr + .5) * tr.e; sgn = 1 if lat_o > PUERTO[1] else -1
    out[k] = dict(km_rio=round(sgn * dist[rr, cc] / 1000, 1), km_a_la_orilla=round(dd[j] / 1000, 1))
print(f'cauce conectado al puerto: {ok.sum()} celdas')
print(f"{'localidad':22} {'km por el río':>13} {'km a la orilla':>14} {'Δ a 2,7':>8} {'Δ a 9,3':>8} {'Δ a 16,6 cm/km':>15}")
for k, v in sorted(out.items(), key=lambda x: -x[1]['km_rio']):
    print(f"{k:22} {v['km_rio']:>13} {v['km_a_la_orilla']:>14} " + ' '.join(f"{v['km_rio'] * p / 100:>+8.2f}" for p in (2.7, 9.3)) + f" {v['km_rio'] * 16.6 / 100:>+15.2f}")
json.dump(out, open(__file__.replace('.py', '.json'), 'w'), ensure_ascii=False, indent=1)
