"""Arma las subcuencas de lluvia (una vez; 15/12/2026). HydroBASINS v1c nivel 9 (Sudamérica) — Lehner y Grill (2013), licencia
HydroSHEDS (uso libre con cita). La salida sí va al repo: data/lluvia/subcuencas.geojson.
  alta              aguas arriba de Porto Murtinho (unidad 6090737970)
  incremental_este  de Porto Murtinho a Asunción (unidad 6090790160), margen izquierda: Paraguay oriental + lado brasileño del Apa
  incremental_oeste de Porto Murtinho a Asunción, margen derecha: Chaco (Paraguay y Bolivia)
El Pilcomayo entra aguas abajo de la unidad de Asunción (unidad 6090792440), así que no está en ninguna.
Margen: punto representativo de cada unidad al este u oeste de una línea del río por puntos conocidos.
Uso: python scripts/lluvia/armar_subcuencas.py hybas_sa_lev09_v1c.shp data/lluvia/subcuencas.geojson
"""
import sys
import geopandas as gpd
import numpy as np

MURTINHO, ASUNCION = 6090737970, 6090790160
RIO = [(-57.89, -21.70), (-57.95, -22.15), (-57.43, -23.41), (-57.13, -24.45), (-57.64, -25.28)]
NOMBRES = {'alta': 'Cuenca alta (aguas arriba de Porto Murtinho)',
           'incremental_este': 'Incremental Porto Murtinho → Asunción, margen izquierda (Paraguay oriental y Apa)',
           'incremental_oeste': 'Incremental Porto Murtinho → Asunción, margen derecha (Chaco)'}


def main(shp, salida):
    g = gpd.read_file(shp).set_index('HYBAS_ID'); g = g.cx[-68:-50, -30:-12]
    arr = {}
    for u, d in g.NEXT_DOWN.items(): arr.setdefault(d, []).append(u)
    def up(u):
        r, p = set(), [u]
        while p: x = p.pop(); r.add(x); p += arr.get(x, [])
        return r
    A, M = up(ASUNCION), up(MURTINHO); inc = g.loc[sorted(A - M)]
    pt = inc.representative_point(); ys = [-y for x, y in RIO]; xs = [x for x, y in RIO]
    este = np.array([p.x > np.interp(-p.y, ys, xs) for p in pt])
    partes = {'alta': g.loc[sorted(M)], 'incremental_este': inc[este], 'incremental_oeste': inc[~este]}
    filas = []
    for k, d in partes.items():
        geom = d.geometry.union_all().simplify(0.005)
        filas.append(dict(subcuenca=k, nombre=NOMBRES[k], area_km2=round(float(d.SUB_AREA.sum())), unidades=len(d), geometry=geom))
    G = gpd.GeoDataFrame(filas, crs='EPSG:4326'); G.to_file(salida, driver='GeoJSON')
    print(G.drop(columns='geometry').to_string(index=False))


if __name__ == '__main__':
    main(*sys.argv[1:3])
