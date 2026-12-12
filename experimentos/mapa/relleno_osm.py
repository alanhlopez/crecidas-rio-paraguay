# relleno_osm.py — zonas de relleno posteriores al terreno (Copernicus GLO-30, tomas 2011-2012) a partir de OpenStreetMap.
# OSM no tiene un polígono "relleno": se arma con (a) las calzadas de las costaneras (líneas, highway=trunk) con un margen de
# 40 m a cada lado (calzada + banquina + ciclovía + talud) y (b) los parques/explanadas construidos sobre terreno ganado al río
# junto a la Costanera Norte y la Costanera Sur. Se corre una vez; el resultado queda en data/mapa/relleno_costaneras.geojson.
# Uso: python -I relleno_osm.py costanera.json   (respuesta guardada de UNA consulta a Overpass, ver README)
import json, sys
from shapely.geometry import LineString, Polygon, mapping
from shapely.ops import unary_union, transform
from pyproj import Transformer

CALLES = ('Costanera José Asunción Flores', 'Avenida Costanera', 'Costanera Doctora Serafina Dávalos',
          'Avenida Costanera Sur', 'Costanera Hermann Guggiari', 'Costanera General Patricio Escobar')
PARQUES = {391398116: 'Playa de la Costanera', 1100866224: 'Explanada Madre de Ciudades', 517713234: 'Parque de la Solidaridad',
           970749002: 'terreno baldío junto a la Costanera (landuse=brownfield)', 974844560: 'parque junto a la Costanera',
           801711281: 'césped junto a la Costanera', 130891952: 'Parque Bicentenario',
           1330713015: 'Parque Lineal de la Costanera Sur'}
MARGEN = 40.0
a_utm = Transformer.from_crs('EPSG:4326', 'EPSG:32721', always_xy=True).transform
a_geo = Transformer.from_crs('EPSG:32721', 'EPSG:4326', always_xy=True).transform
d = json.load(open(sys.argv[1]))
partes, usados = [], []
for e in d['elements']:
    t = e.get('tags', {}); g = e.get('geometry') or []
    if e['type'] != 'way' or not g: continue
    xy = [(p['lon'], p['lat']) for p in g]
    if t.get('highway') == 'trunk' and t.get('name') in CALLES:
        partes.append(transform(a_utm, LineString(xy)).buffer(MARGEN, cap_style='flat'))
        usados.append({'osm': f"way/{e['id']}", 'nombre': t['name'], 'tipo': 'calzada + 40 m'})
    elif e['id'] in PARQUES:
        partes.append(transform(a_utm, Polygon(xy)))
        usados.append({'osm': f"way/{e['id']}", 'nombre': t.get('name') or PARQUES[e['id']], 'tipo': 'polígono'})
u = transform(a_geo, unary_union(partes).buffer(0))
json.dump({'type': 'FeatureCollection', 'features': [{'type': 'Feature', 'geometry': mapping(u), 'properties': {
    'descripcion': 'Relleno posterior al terreno (Costanera Norte, Costanera Sur y bahía): sin datos de altura',
    'fuente': '© colaboradores de OpenStreetMap (ODbL), consulta del 11/12/2026', 'margen_calzada_m': MARGEN, 'elementos': usados}}]},
    open('data/mapa/relleno_costaneras.geojson', 'w'), ensure_ascii=False)
print(len(usados), 'elementos;', round(transform(a_utm, u).area / 1e6, 2), 'km²')
