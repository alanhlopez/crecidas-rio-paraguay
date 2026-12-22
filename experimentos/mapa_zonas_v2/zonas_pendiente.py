"""Nivel con pendiente y zonas (regla fijada el 22/12/2026 ANTES de mirar resultados; rama mapa-confianza, sin publicar).
- Superficie del agua = nivel en el puerto + pendiente × distancia por el río al puerto: 3,2 cm/km río arriba y 2,6 cm/km río abajo
  (medianas con Asunción > 7 m, con las cotas de los ceros de FIUNA 1996: experimentos/mapa_zonas_v2/pendiente_con_ceros.py).
- Distancia por el río: camino más corto dentro del cauce principal (componente del cauce permanente que toca el puerto) desde la
  celda de cauce más cercana al puerto; una celda está río arriba si, por el río, queda más cerca de Villa Hayes que el puerto.
  Cada celda toma la distancia de la celda de cauce principal más cercana.
- zona 0: hasta 25 km por el río y hasta 5 km del cauce principal (agua calculada); zona 2: el resto (solo relieve).
Salidas (mismo FABDEM, mismos valores por celda en la zona común):
  terreno_ampliado.json  todo el recorte (se carga al alejarse en el mapa)
  terreno_inicial.json   el recorte de Asunción de siempre (−57,70 −25,37 −57,54 −25,22), lo que baja al entrar
Campos nuevos: zona_b64 (2 bits por celda) y desnivel_b64 (int8 por BLOQUE de desnivel_bloque × desnivel_bloque celdas, filas de norte a sur:
altura de la superficie del agua respecto del puerto, cm). El recorte inicial empieza en un borde de bloque (144 y 576 son múltiplos de 8)."""
import base64, heapq, json, math
from pathlib import Path
import numpy as np
from scipy import ndimage
D = Path(__file__).parent
SUBE, BAJA, KM_MAX, KM_CAUCE = 3.2, 2.6, 25, 5
T = json.load(open(D / 'terreno_ampliado.json')); T.pop('zona_b64', None); T['meta'] = [m for m in T['meta'] if m['label'] != 'Zonas de confianza']
nx, ny = T['ancho'], T['alto']; W, E, N, S = T['oeste'], T['este'], T['norte'], T['sur']
dec = lambda s: np.frombuffer(base64.b64decode(s), 'uint8')
p = dec(T['clases_b64']); cl = np.stack([(p >> (2 * k)) & 3 for k in range(4)], 1).ravel()[:nx * ny].reshape(ny, nx); cauce = (cl & 1).astype(bool)
dx = (E - W) / nx * 111320 * math.cos(math.radians((N + S) / 2)); dy = (N - S) / ny * 110570
lab, _ = ndimage.label(cauce, structure=np.ones((3, 3)))
PUERTO = (-57.64137, -25.27590); r0, c0 = int((N - PUERTO[1]) / (N - S) * ny), int((PUERTO[0] - W) / (E - W) * nx)
idx = np.argwhere(cauce); s0 = tuple(idx[((idx[:, 0] - r0) ** 2 + (idx[:, 1] - c0) ** 2).argmin()]); principal = lab == lab[s0]
pasos = [(a, b, math.hypot(a * dy, b * dx)) for a in (-1, 0, 1) for b in (-1, 0, 1) if a or b]
def dijkstra(s0):
    dist = np.full((ny, nx), np.inf); dist[s0] = 0; h = [(0.0, s0)]
    while h:
        d, (r, c) = heapq.heappop(h)
        if d > dist[r, c]: continue
        for a, b, w in pasos:
            rr, cc = r + a, c + b
            if 0 <= rr < ny and 0 <= cc < nx and principal[rr, cc] and d + w < dist[rr, cc]: dist[rr, cc] = d + w; heapq.heappush(h, (d + w, (rr, cc)))
    return dist
def cauce_cerca(lo, la):
    r, c = int((N - la) / (N - S) * ny), int((lo - W) / (E - W) * nx); ip = np.argwhere(principal); return tuple(ip[((ip[:, 0] - r) ** 2 + (ip[:, 1] - c) ** 2).argmin()])
dist = dijkstra(s0)
# río arriba / abajo: una celda está río arriba si, por el río, queda más cerca de Villa Hayes (marca aguas arriba) que el puerto
dU = dijkstra(cauce_cerca(-57.523, -25.093))
lado = np.where(dU < dU[s0], 1, -1).astype('int8')
edt, (ri, ci) = ndimage.distance_transform_edt(~principal, sampling=(dy, dx), return_indices=True)
km = dist[ri, ci] / 1000 * lado[ri, ci]; km_cauce = edt / 1000
desnivel = np.where(km >= 0, SUBE * km, BAJA * km)                      # cm
zona = np.where((np.abs(km) <= KM_MAX) & (km_cauce <= KM_CAUCE), 0, 2).astype('uint8')
des = np.clip(np.round(desnivel), -127, 127).astype('int8')
# el desnivel varía suave: se guarda en bloques de 8 × 8 celdas (~250 m; valor del centro del bloque, diferencia ≤ 1 cm dentro del bloque)
B = 8; by = np.minimum(np.arange(0, ny, B) + B // 2, ny - 1); bx = np.minimum(np.arange(0, nx, B) + B // 2, nx - 1); des8 = des[np.ix_(by, bx)]
def pack2(a):
    f = np.concatenate([a.ravel(), np.zeros((-a.size) % 4, 'uint8')]).reshape(-1, 4); return (f[:, 0] | (f[:, 1] << 2) | (f[:, 2] << 4) | (f[:, 3] << 6)).astype('uint8')
def escribir(nombre, ys, xs, recorte):
    U = dict(T); q = dec(T['alturas_b64']).reshape(ny, nx)[ys, xs]; cls = cl[ys, xs]
    rb = np.unpackbits(dec(T['relleno_b64']), bitorder='little')[:nx * ny].reshape(ny, nx)[ys, xs]
    U.update(ancho=q.shape[1], alto=q.shape[0], oeste=recorte[0], sur=recorte[1], este=recorte[2], norte=recorte[3],
             alturas_b64=base64.b64encode(np.ascontiguousarray(q).tobytes()).decode(), clases_b64=base64.b64encode(pack2(cls)).decode(),
             relleno_b64=base64.b64encode(np.packbits(np.concatenate([rb.ravel(), np.zeros((-rb.size) % 8, 'uint8')]), bitorder='little')).decode(),
             zona_b64=base64.b64encode(pack2(zona[ys, xs])).decode(), desnivel_bloque=B, desnivel_b64=base64.b64encode(np.ascontiguousarray(des8[ys.start // B if ys.start else 0:(-(-ys.stop // B) if ys.stop else None), xs.start // B if xs.start else 0:(-(-xs.stop // B) if xs.stop else None)]).tobytes()).decode(),
             pendiente={'sube_cm_km': SUBE, 'baja_cm_km': BAJA, 'km_max': KM_MAX, 'km_cauce': KM_CAUCE},
             meta=T['meta'] + [{"label": "Nivel con pendiente", "value": f"La superficie del agua se estima con la pendiente del río: {SUBE:g} cm/km río arriba y {BAJA:g} cm/km río abajo del puerto, según la distancia por el cauce principal (medianas con el río sobre 7 m en Asunción, con las cotas de los ceros de las escalas de FIUNA, «Zonificación de áreas inundables del río Paraguay», FONPLATA 1996). Lejos del puerto no está medido. Se calcula hasta {KM_MAX} km por el río y {KM_CAUCE} km del cauce; más allá, solo relieve."}])
    json.dump(U, open(D / nombre, 'w'), ensure_ascii=False); return U
A = escribir('terreno_ampliado.json', slice(None), slice(None), (W, S, E, N))
# recorte inicial: el de siempre (mismas celdas que el terreno publicado)
cw = (E - W) / nx; ch = (N - S) / ny; x0 = round((-57.70 - W) / cw); x1 = round((-57.54 - W) / cw); y0 = round((N - -25.22) / ch); y1 = round((N - -25.37) / ch)
I = escribir('terreno_inicial.json', slice(y0, y1), slice(x0, x1), (W + x0 * cw, N - y1 * ch, W + x1 * cw, N - y0 * ch))
print(f'inicial {I["ancho"]}x{I["alto"]} ({I["oeste"]:.4f} {I["sur"]:.4f} {I["este"]:.4f} {I["norte"]:.4f}); zona 0: {int((zona == 0).sum())} celdas ({(zona == 0).sum() * T["celda_m2"] / 1e6:.0f} km²)')
for nom, (lo, la) in {'Puerto': PUERTO, 'Villa Hayes': (-57.523, -25.093), 'Mariano Roque Alonso': (-57.532, -25.208), 'Limpio': (-57.486, -25.166), 'Lambaré': (-57.606, -25.346), 'Villa Elisa': (-57.592, -25.368), 'San Antonio': (-57.547, -25.421), 'Villeta': (-57.563, -25.505), 'Luque': (-57.487, -25.270), 'Chaco\'i': (-57.665, -25.265)}.items():
    r, c = int((N - la) / (N - S) * ny), int((lo - W) / (E - W) * nx); print(f'  {nom}: zona {zona[r, c]}, {km[r, c]:+.1f} km por el río, {km_cauce[r, c]:.1f} km del cauce, superficie del agua {des[r, c]:+d} cm')
