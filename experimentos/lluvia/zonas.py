"""Arma las 7 zonas de lluvia con HydroBASINS nivel 7 (Sudamérica) y el contorno de Paraguay (Natural Earth 1:50m).

Zonas (cada unidad de HydroBASINS va a una sola zona):
  norte     cabecera norte: aguas arriba de Cáceres (alto Paraguay), de Cuiabá y del São Lourenço en Rondonópolis
  sur       afluentes del sur del Pantanal: Taquari aguas arriba de Coxim, Miranda y Aquidauana aguas arriba de esas ciudades
  pantanal  resto de la cuenca aguas arriba de Porto Murtinho (planicie del Pantanal, incluida la parte boliviana)
  chaco     margen derecha del río Paraguay dentro de Paraguay (todo el Chaco paraguayo)
  oriental_arriba  margen izquierda de Porto Murtinho a Asunción (Apa, Aquidabán, Ypané, Jejuí, Manduvirá)
  oriental_abajo   margen izquierda de Asunción a la confluencia (Tebicuary…): se calcula pero no entra al modelo de Asunción
  parana    Paraná aguas arriba de Corrientes sin la cuenca del Paraguay
Queda afuera: la parte argentina y boliviana del Pilcomayo y el Bermejo (Andes y Chaco argentino).
La división entre margen derecha e izquierda aguas abajo de Porto Murtinho usa una línea del río por puntos conocidos
(alcanza a la escala de la grilla de 0,25°).

Uso: python experimentos/lluvia/zonas.py HYBAS_LEV07.shp NE_COUNTRIES.shp SALIDA.geojson [MAPA.png]
"""
import sys
import geopandas as gpd
from shapely.geometry import Point, Polygon
from shapely.ops import unary_union

PUNTOS = {'caceres': (-57.68, -16.07), 'cuiaba': (-56.10, -15.61), 'rondonopolis': (-54.64, -16.47),
          'coxim': (-54.76, -18.50), 'miranda': (-56.38, -20.24), 'aquidauana': (-55.79, -20.47),
          'murtinho': (-57.89, -21.70), 'asuncion': (-57.64, -25.28), 'humaita': (-58.52, -27.03), 'itati': (-58.24, -27.27), 'corrientes': (-58.83, -27.47)}
# río Paraguay de Porto Murtinho a la confluencia (norte → sur)
RIO = [(-57.89, -13.0), (-57.89, -21.70), (-57.95, -22.15), (-57.43, -23.41), (-57.13, -24.45), (-57.64, -25.28),
       (-57.56, -25.51), (-58.15, -26.19), (-58.30, -26.86), (-58.52, -27.03), (-58.60, -27.29), (-58.60, -28.6)]
ORDEN = ['norte', 'sur', 'pantanal', 'chaco', 'oriental_arriba', 'oriental_abajo', 'parana']
NOMBRES = {'norte': 'Cabecera norte', 'sur': 'Afluentes del sur del Pantanal', 'pantanal': 'Pantanal',
           'chaco': 'Chaco paraguayo', 'oriental_arriba': 'Paraguay oriental (aguas arriba de Asunción)',
           'oriental_abajo': 'Paraguay oriental (aguas abajo de Asunción)', 'parana': 'Paraná alto hasta Corrientes'}


def main(hb, ne, salida, mapa=None):
    g = gpd.read_file(hb).set_index('HYBAS_ID')
    abajo = g.NEXT_DOWN.to_dict()
    arriba = {}
    for u, d in abajo.items():
        arriba.setdefault(d, []).append(u)

    def aguas_arriba(u):
        res, pila = set(), [u]
        while pila:
            x = pila.pop()
            res.add(x)
            pila += arriba.get(x, [])
        return res

    def unidad(k):
        return g.index[g.contains(Point(*PUNTOS[k]))][0]

    ua = {k: aguas_arriba(unidad(k)) for k in PUNTOS}
    total = ua['corrientes']
    parana = ua['itati']  # Paraná justo aguas arriba de la confluencia
    paraguay = total - parana  # todo lo demás que llega a Corrientes: cuenca del Paraguay (con el Bermejo)
    cuencas = g.loc[sorted(total)]
    norte = ua['caceres'] | ua['cuiaba'] | ua['rondonopolis']
    sur = ua['coxim'] | ua['miranda'] | ua['aquidauana']
    py = gpd.read_file(ne)
    py = py[py.ADM0_A3 == 'PRY'].geometry.union_all()
    oeste = Polygon(RIO + [(-70, -28.6), (-70, -13.0)])
    geo = lambda ids: unary_union(list(cuencas.loc[sorted(ids)].geometry.buffer(0)))
    g_par = geo(paraguay)
    g_norte, g_sur = geo(norte), geo(sur)
    g_chaco = g_par.intersection(oeste).intersection(py)
    g_pant = geo(ua['murtinho'] - norte - sur).difference(g_chaco)
    g_bajo = geo(paraguay - ua['murtinho'])
    g_orient = g_bajo.difference(oeste)
    g_or_arr = geo(ua['asuncion'] - ua['murtinho']).difference(oeste)
    g_or_aba = g_orient.difference(g_or_arr)
    g_parana = geo(parana)
    zonas = gpd.GeoDataFrame({'zona': ORDEN, 'nombre': [NOMBRES[z] for z in ORDEN]},
                             geometry=[g_norte, g_sur, g_pant, g_chaco, g_or_arr, g_or_aba, g_parana], crs=g.crs)
    zonas['geometry'] = zonas.geometry.simplify(0.01)
    km2 = zonas.to_crs('ESRI:102033').area / 1e6  # Albers Sudamérica
    zonas['area_km2'] = km2.round(-2).astype(int)
    fuera = g_par.difference(unary_union([g_norte, g_sur, g_pant, g_chaco, g_orient]))
    print(zonas.drop(columns='geometry').to_string(index=False))
    print('cuenca del Paraguay (hasta la confluencia): %.0f km²; fuera de las zonas: %.0f km²' % (
        gpd.GeoSeries([g_par], crs=g.crs).to_crs('ESRI:102033').area.iloc[0] / 1e6,
        gpd.GeoSeries([fuera], crs=g.crs).to_crs('ESRI:102033').area.iloc[0] / 1e6))
    zonas.to_file(salida, driver='GeoJSON', COORDINATE_PRECISION=4)
    if mapa:
        dibujar(zonas, gpd.read_file(ne), fuera, mapa)


def dibujar(zonas, paises, fuera, mapa):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    colores = ['#4e79a7', '#59a14f', '#76b7b2', '#edc948', '#e15759', '#f28e2b', '#b07aa1']
    fig, ax = plt.subplots(figsize=(8, 7.5), dpi=130)
    for (_, z), c in zip(zonas.iterrows(), colores):
        gpd.GeoSeries([z.geometry]).plot(ax=ax, color=c, alpha=.75, edgecolor='white', linewidth=.4)
        p = z.geometry.representative_point()
        ax.annotate(f'{z.nombre}\n{z.area_km2/1000:,.0f} mil km²', (p.x, p.y), ha='center', fontsize=7.5,
                    bbox=dict(boxstyle='round,pad=.2', fc='white', ec='none', alpha=.85))
    gpd.GeoSeries([fuera]).plot(ax=ax, color='#bbbbbb', alpha=.6, hatch='///', edgecolor='#999999', linewidth=.3)
    paises.boundary.plot(ax=ax, color='#333333', linewidth=.5)
    ax.plot(*zip(*RIO[2:-1]), color='#08306b', linewidth=1)
    for k, (x, y) in PUNTOS.items():
        ax.plot(x, y, 'k.', ms=4)
        ax.annotate(k.capitalize(), (x, y), xytext=(3, 3), textcoords='offset points', fontsize=6.5)
    ax.plot(-57.64, -25.28, 'r*', ms=9)
    ax.annotate('Asunción', (-57.64, -25.28), xytext=(4, -9), textcoords='offset points', fontsize=7.5, color='r')
    ax.set_xlim(-68, -43); ax.set_ylim(-28.5, -13.5); ax.set_aspect(1 / 0.92)
    ax.set_title('Zonas de lluvia (gris rayado: Pilcomayo y Bermejo fuera de Paraguay, no se usa)', fontsize=9)
    fig.tight_layout(); fig.savefig(mapa)


if __name__ == '__main__':
    main(*sys.argv[1:])
