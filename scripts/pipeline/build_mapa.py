# Construye los insumos del mapa de zonas bajas de Asunción a partir del DEM Copernicus GLO-30
import rasterio, numpy as np, json, base64
from rasterio.windows import from_bounds
from PIL import Image
import matplotlib.colors as mcolors
W,S,E,N = -57.70,-25.37,-57.54,-25.22
CERO = 54.04  # cota del cero hidrométrico del Puerto de Asunción (m s.n.m.)
src = rasterio.open('/mnt/user-data/uploads/copernicus_asuncion_dem.tif')
a = src.read(1, window=from_bounds(W,S,E,N,src.transform)).astype('float32')
ny, nx = a.shape
ls = mcolors.LightSource(315, 45)
hs = ls.hillshade(a, vert_exag=3)
Image.fromarray((40 + hs*200).clip(0,255).astype('uint8')).save('relieve.png')
q = np.clip(np.round((a - 50.0) * 10), 0, 255).astype('uint8')
meta = [{"label":"Fuente","value":"Copernicus DEM GLO-30 (ESA), tile S26 W058, modelo de superficie (incluye edificios y árboles)"},
        {"label":"Cero del hidrómetro","value":"54,04 m s.n.m. (CEMIT-UNA / DMH)"},
        {"label":"Codificación","value":"uint8 por celda, altura = 50 + valor/10 m s.n.m.; 255 = 75,5 m o más. Filas de norte a sur."},
        {"label":"build_mapa.py","value":open(__file__).read(),"type":"code","lang":"python"}]
json.dump({"ancho":nx,"alto":ny,"oeste":W,"sur":S,"este":E,"norte":N,"cero_hidrometrico_msnm":CERO,
           "alturas_b64":base64.b64encode(q.tobytes()).decode(),"meta":meta}, open('terreno_asuncion.json','w'), ensure_ascii=False)
print(nx, ny)
