# comparar_fabdem.py — % de cada zona que el mapa pinta bajo el agua (conectada al río, sin cauce ni rellenos), GLO-30 vs FABDEM.
# Uso: python -I comparar_fabdem.py terreno_glo30.json terreno_fabdem.json barrios_geo.json   (barrios: OSM admin_level=10)
import json, sys, base64
import numpy as np
from scipy import ndimage
from rasterio.features import rasterize
from rasterio.transform import from_bounds
ZONAS = {'Chacarita (Ricardo Brugada)': ['Ricardo Brugada'],
         # Banco San Miguel y Bañado Tacumbú no tienen límite en OSM (la relación solo trae el punto central): no entran
         'Bañado Norte (Tablada Nueva, Santa Rosa, Zeballos Cué)': ['Tablada Nueva', 'Santa Rosa', 'Zeballos Cué'],
         'Tablada Nueva': ['Tablada Nueva'],
         'Bañado Sur (Republicano, Tacumbú, Itá Pytã Punta, Santa Ana)': ['Republicano', 'Tacumbú', 'Itá Pytã Punta', 'Santa Ana'],
         'Control: Catedral + Villa Morra': ['La Catedral', 'Villa Morra'], 'Control: La Encarnación': ['La Encarnación']}
NIVELES = [6.08, 7.88]
def cargar(p):
    t = json.load(open(p)); nx, ny = t['ancho'], t['alto']; n = nx * ny
    dec = lambda s: np.frombuffer(base64.b64decode(s), 'uint8')
    h = 50 + dec(t['alturas_b64']).astype(float).reshape(ny, nx) / 10
    c = dec(t['clases_b64']); cl = np.stack([(c >> (2 * k)) & 3 for k in range(4)], 1).ravel()[:n].reshape(ny, nx)
    r = np.unpackbits(dec(t['relleno_b64']), bitorder='little')[:n].reshape(ny, nx).astype(bool)
    return t, h, (cl & 1).astype(bool), r
def agua(h, cauce, lim):
    bajo = h <= lim + 1e-6; lab, _ = ndimage.label(bajo)   # vecinas en cruz, como en mapa.js
    ok = np.unique(lab[cauce & bajo]); return np.isin(lab, ok[ok > 0]) & bajo
glo, fab, bar = sys.argv[1:4]
B = json.load(open(bar)); res = {}
for nombre, p in [('GLO-30', glo), ('FABDEM', fab)]:
    t, h, cauce, rell = cargar(p); ny, nx = h.shape; cero = t['cero_hidrometrico_msnm']
    tr = from_bounds(t['oeste'], t['sur'], t['este'], t['norte'], nx, ny)
    for v in NIVELES:
        m = agua(h, cauce, cero + v) & ~cauce & ~rell
        for z, bs in ZONAS.items():
            mz = rasterize([(B[b], 1) for b in bs], out_shape=(ny, nx), transform=tr).astype(bool)
            res[(z, v, nombre)] = 100 * (m & mz).sum() / mz.sum()
print(f"cero {cero} m (EGM2008)\n| Zona | 6,08 m GLO-30 / FABDEM | 7,88 m GLO-30 / FABDEM |\n|---|---|---|")
for z in ZONAS:
    print(f"| {z} | " + ' | '.join(f"{res[(z,v,'GLO-30')]:.0f}% / {res[(z,v,'FABDEM')]:.0f}%" for v in NIVELES) + ' |')
