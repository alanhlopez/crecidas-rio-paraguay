"""¿Llega el agua calculada al límite de la zona (25 km por el río / 5 km del cauce) a 10, 11 y 12 m? (23/12/2026, evaluación; no
cambia el mapa). Mismo cálculo que la página: superficie con pendiente (desnivel por bloques), celdas bajo esa superficie conectadas
al cauce por vecinas en cruz, en TODO el archivo ampliado. Se cuenta:
  - borde cortado: km de límite donde hay agua a los dos lados (la página la corta ahí);
  - agua más allá: km² de agua conectada fuera de la zona (zona 2) que toca el agua de adentro, por sector;
  - si esa agua llega al borde del archivo (entonces el valor es un mínimo).
Fuera de la zona el nivel con pendiente es una extrapolación: es una cota de lo que se estaría dejando afuera, no un cálculo válido."""
import base64, json, math
from pathlib import Path
import numpy as np
from scipy import ndimage
A = json.load(open(Path(__file__).parent / 'terreno_ampliado.json')); nx, ny = A['ancho'], A['alto']
d = lambda s: np.frombuffer(base64.b64decode(s), 'uint8')
q = d(A['alturas_b64']).reshape(ny, nx).astype(np.int32); p = d(A['clases_b64'])
cl = np.stack([(p >> (2 * k)) & 3 for k in range(4)], 1).ravel()[:nx * ny].reshape(ny, nx); cauce = (cl & 1).astype(bool); asu = (cl >> 1).astype(bool)
z = d(A['zona_b64']); zona = np.stack([(z >> (2 * k)) & 3 for k in range(4)], 1).ravel()[:nx * ny].reshape(ny, nx)
B = A['desnivel_bloque']; des = np.repeat(np.repeat(np.frombuffer(base64.b64decode(A['desnivel_b64']), 'int8').reshape(-(-ny // B), -(-nx // B)), B, 0), B, 1)[:ny, :nx].astype(np.int32)
qe = np.where(q >= 255, 32000, 10 * q - des); km2 = A['celda_m2'] / 1e6
W, E, N, S = A['oeste'], A['este'], A['norte'], A['sur']; lat = N - (np.arange(ny) + .5) * (N - S) / ny; lon = W + (np.arange(nx) + .5) * (E - W) / nx
LON, LAT = np.meshgrid(lon, lat); PUERTO = (-57.64137, -25.27590)
cel_km = (E - W) / nx * 111.32 * math.cos(math.radians((N + S) / 2))
dentro = zona == 0
for v in (10, 11, 12):
    L = int(math.floor((A['cero_hidrometrico_msnm'] + v - 50) * 100 + 1e-6))
    bajo = qe <= L; lab, _ = ndimage.label(bajo); ok = np.unique(lab[bajo & cauce]); agua = np.isin(lab, ok[ok > 0]) & bajo & ~cauce
    a_in = agua & dentro
    # agua de afuera que toca (por componente) el agua de adentro
    lab2, _ = ndimage.label(agua); toca = np.unique(lab2[a_in]); afuera = np.isin(lab2, toca[toca > 0]) & ~dentro
    # borde cortado: pares de vecinas (adentro con agua, afuera con agua)
    corte = (a_in[:, :-1] & afuera[:, 1:]) | (afuera[:, :-1] & a_in[:, 1:]); corte_v = (a_in[:-1, :] & afuera[1:, :]) | (afuera[:-1, :] & a_in[1:, :])
    km_corte = (corte.sum() + corte_v.sum()) * cel_km
    al_borde = afuera[0, :].any() or afuera[-1, :].any() or afuera[:, 0].any() or afuera[:, -1].any()
    sector = np.where(LAT > PUERTO[1] + 0.02, 'norte (río arriba)', np.where(LAT < PUERTO[1] - 0.02, 'sur (río abajo)', 'frente al puerto'))
    print(f"\n{v} m: agua dentro de la zona {a_in.sum() * km2:.0f} km² (Asunción {(a_in & asu).sum() * km2:.0f}, Chaco {(a_in & ~asu).sum() * km2:.0f}); "
          f"límite cortado con agua a los dos lados: {km_corte:.1f} km; agua que seguiría afuera: {afuera.sum() * km2:.0f} km²" + (' (llega al borde del archivo: es un mínimo)' if al_borde else ''))
    for sec in ('norte (río arriba)', 'frente al puerto', 'sur (río abajo)'):
        for lado, m in (('Chaco', ~asu), ('Asunción', asu)):
            k = (afuera & m & (sector == sec)).sum() * km2
            if k >= 0.5: print(f"   {sec:20} lado {lado:9}: {k:6.0f} km²")
