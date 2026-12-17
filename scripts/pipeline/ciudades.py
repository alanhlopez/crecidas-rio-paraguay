# ciudades.py — sección "Otras ciudades" (Concepción, Vallemí, Alberdi, Pilar). Paso NO bloqueante de la cadena diaria.
# Fuentes, todas de la DMH ("niveles de ANNP y Armada Nacional, publicados por la DMH"):
#   - historia larga de https://www.meteorologia.gov.py/nivel-rio/vermas_convencional.php (data/raw/dmh_historia/, bajada con
#     experimentos/dmh_historia/bajar_historia.py): Concepción desde 1909, Vallemí desde 1971, Pilar desde 1932;
#   - Alberdi: data/raw/parana/DMH_Alberdi.csv (desde 1988);
#   - dato diario de la cadena (data/raw/estaciones/, fuente DMH) para los días posteriores a la historia.
# Tramos dudosos que NO entran en la base de comparación (se dicen en la página):
#   - Concepción 1962: difiere ~1,67 m todo el año de la planilla FONPLATA (1996), que acompaña mejor a Asunción;
#   - Vallemí del 13/2 al 9/9/2011: queda hasta 1,8 m por debajo de la ANA mientras las vecinas suben, y el 10/9 salta al valor
#     de la ANA (control del 16/12/2026).
# Umbrales y categorías: informe de crecidas de la DMH del 1/12/2026 (datos al 30/11), percentiles P85/P90/P95/P99:
#   Normal < P85 ≤ Vigilancia < P90 ≤ Advertencia < P95 ≤ Crítico < P99 ≤ Desastre. Son estadísticos, no órdenes de evacuación.
# Perspectivas: IV Foro Hidroclimático (DMH, 10–11/12, tabla 1) y Mesa Técnica Hidroclimática (RCC, 16/12; sin fecha de pico).
# Época del año: igual que pipeline/epoca.py (base hasta el 31/8/2026, eje septiembre–agosto, sin 29/2, sin rellenar días).
# Salida: data/processed/ciudades.json. Cada puerto tiene su propio cero: los niveles de ciudades distintas no se comparan.
import json

import numpy as np
import pandas as pd

from pipeline.epoca import EJE, FIN_BASE, POS, frase_hoy, temporada
from pipeline.rutas import PROC, ROOT

INFORME = dict(fuente='informe de crecidas de la DMH (publicado el 1/12/2026, datos al 30/11/2026)',
               archivo='data/raw/dmh_pronosticos/pdf/Informe_Hidrologico_Crecidas_Rio_Paraguay_01Dic2026-1.pdf')
IV_FORO = dict(fuente='DMH, IV Foro Hidroclimático (10–11/12/2026), informe final, tabla 1',
               url='https://www.meteorologia.gov.py/wp-content/uploads/2026/12/INFORME_FINAL_IV_FORO_HIDROCLIMATICO_LUQUE2026-1.pdf')
MESA = dict(fuente='Mesa Técnica Hidroclimática, según RCC (16/12/2026)',
            url='https://rcc.com.py/nacionales/rio-paraguay-podria-alcanzar-los-890-metros-en-asuncion-el-27-de-diciembre/',
            cita='de mantenerse las condiciones hidrometeorológicas actuales', fecha=None)
CIUDADES = {
    'concepcion': dict(nombre='Concepción', historia='2000086134_Concepcion.csv', diario='67400000_Concepcion.csv',
                       umbrales=[4.82, 5.22, 5.88, 7.13], iv_foro=[7.50, 7.80], iv_foro_al_10_12=7.18, mesa=9.0,
                       excluir=[('1962-01-01', '1962-12-31', 'Concepción 1962: difiere ~1,67 m todo el año de la planilla FONPLATA (1996)')]),
    'vallemi': dict(nombre='Vallemí', historia='2000086088_Vallemi.csv', diario='67120000_Puerto_Vallemi.csv',
                    umbrales=[4.82, 5.20, 5.86, 7.24], iv_foro=[6.20, 6.40], iv_foro_al_10_12=6.15, mesa=None,
                    excluir=[('2011-02-13', '2011-09-09', 'Vallemí del 13/2 al 9/9/2011: hasta 1,8 m por debajo de la ANA mientras las estaciones vecinas suben')]),
    'alberdi': dict(nombre='Alberdi', historia=None, diario_parana='DMH_Alberdi.csv',
                    umbrales=[6.51, 7.04, 7.83, 9.23], iv_foro=[9.20, 9.60], iv_foro_al_10_12=6.62, mesa=10.0, excluir=[]),
    'pilar': dict(nombre='Pilar', historia='2000086255_Pilar.csv', diario='67900000_Pilar.csv',
                  umbrales=[5.82, 6.25, 6.89, 8.23], iv_foro=[8.80, 9.20], iv_foro_al_10_12=6.50, mesa=9.0, excluir=[]),
}
CATEG = ['Normal', 'Vigilancia', 'Alerta', 'Crítico', 'Desastre']   # desde el boletín del 17/12/2026 la DMH dice "Alerta" (antes "Advertencia")
# Umbrales que se MUESTRAN: los del último boletín de la DMH que pasó los controles (pipeline/boletin_dmh.py); si no hay, los del
# informe del 1/12. Los del 1/12 (CIUDADES[k]['umbrales']) quedan como referencia y su P90 es el de la regla de la proyección por
# ciudad (experimentos/ciudades_proy/REGLA.md), que NO cambia.


def serie(c):
    """Serie diaria (m) de la DMH: historia larga + dato diario para los días que la historia todavía no tiene."""
    partes = []
    if c.get('historia'):
        h = pd.read_csv(ROOT / 'data/raw/dmh_historia' / c['historia'], parse_dates=['fecha']).dropna(subset=['nivel_m'])
        partes.append(h.groupby('fecha').nivel_m.first())
    if c.get('diario'):
        d = pd.read_csv(ROOT / 'data/raw/estaciones' / c['diario'], parse_dates=['fecha']); d = d[d.fuente == 'DMH']
        partes.append(d.groupby('fecha').nivel_cm.mean() / 100)
    if c.get('diario_parana'):
        d = pd.read_csv(ROOT / 'data/raw/parana' / c['diario_parana'], parse_dates=['fecha'])
        partes.append(d.groupby('fecha').nivel_cm.mean() / 100)
    s = partes[0]
    for p in partes[1:]: s = s.combine_first(p)   # la historia manda; el diario completa los días nuevos
    return s.sort_index().round(2)


def categoria(v, u):
    """u: [P85, P90, P95, P99], alguno puede faltar (None). Si falta un umbral que hace falta para decidir, devuelve None:
    no se estima."""
    for i in (3, 2, 1, 0):
        if u[i] is None: return None
        if v >= u[i]: return CATEG[i + 1]
    return CATEG[0]


def boletin():
    f = PROC / 'dmh_boletin.json'
    return json.load(open(f)) if f.exists() else None


def ciudad(k, c, B=None):
    s = serie(c)
    base = s[s.index <= FIN_BASE]
    for a, b, _ in c['excluir']: base = base[(base.index < a) | (base.index > b)]
    base = base[~((base.index.month == 2) & (base.index.day == 29))]
    g = base.groupby(base.index.strftime('%m-%d'))
    filas = []
    for md in EJE:
        v = g.get_group(md) if md in g.groups else pd.Series(dtype=float)
        filas.append(dict(pos=POS[md], md=md, n=len(v), p10=round(v.quantile(.1), 2) if len(v) else None, p50=round(v.median(), 2) if len(v) else None,
                          p90=round(v.quantile(.9), 2) if len(v) else None, max=round(v.max(), 2) if len(v) else None, max_anio=int(v.idxmax().year) if len(v) else None))
    # crecidas de referencia propias: las 3 temporadas (septiembre–agosto) completas de la base con el pico más alto
    temp = np.where(base.index.month >= 9, base.index.year, base.index.year - 1)   # temporada que empieza el 1/9
    picos = base.groupby(temp).agg(['max', 'size'])
    picos = picos[picos['size'] >= 300].sort_values('max', ascending=False)
    refs = [int(a) for a in picos.index[:3]]
    temporadas = {}
    for a in [2026] + refs:
        t = temporada(s, a); temporadas[f'{a}-{str(a + 1)[2:]}'] = {int(p): round(float(v), 2) for p, v in t.items()}
    hoy = frase_hoy(s, base)
    f, v = s.index[-1], float(s.iloc[-1])
    ayer = s.get(f - pd.Timedelta(days=1))
    dl = (s.asfreq('D').diff() * 100)
    ult60 = dl[dl.index > f - pd.Timedelta(days=60)]
    m7 = dl.rolling(7, min_periods=7).mean()
    sem = lambda t: None if pd.isna(m7.get(t)) else round(float(m7.get(t)), 1)
    # días sin dato de la temporada actual (desde el 1/9/2026 hasta el último dato), agrupados en tramos
    tt = s[s.index >= '2026-09-01'].asfreq('D'); vac = tt[tt.isna()].index; faltan = []
    for d in vac:
        if faltan and (d - pd.Timestamp(faltan[-1]['hasta'])).days == 1: faltan[-1]['hasta'] = d.strftime('%Y-%m-%d'); faltan[-1]['dias'] += 1
        else: faltan.append(dict(desde=d.strftime('%Y-%m-%d'), hasta=d.strftime('%Y-%m-%d'), dias=1))
    bp = B['puertos'].get(k) if B else None
    if bp: u = [bp['umbrales'][q] for q in ('P85', 'P90', 'P95', 'P99')]; ufuente = f"boletín de pronóstico de la DMH del {pd.Timestamp(B['emision']):%d/%m/%Y}"
    else: u = c['umbrales']; ufuente = INFORME['fuente']
    return dict(nombre=c['nombre'], fecha=f.strftime('%Y-%m-%d'), nivel_m=round(v, 2),
                cambio_diario_cm=None if ayer is None or pd.isna(ayer) else int(round((v - ayer) * 100)),
                categoria=categoria(v, u), umbrales=dict(zip(['P85', 'P90', 'P95', 'P99'], u)), umbrales_fuente=ufuente,
                umbrales_1_12=dict(zip(['P85', 'P90', 'P95', 'P99'], c['umbrales'])), categoria_con_umbrales_1_12=categoria(v, c['umbrales']),
                p90_regla=c['umbrales'][1],
                categoria_prevista=bp['categoria_prevista'] if bp else None, prevista_maximo_m=bp['maximo_m'] if bp else None,
                prevista_fecha_maximo=bp['fecha_maximo'] if bp else None, boletin_emision=B['emision'] if bp else None,
                desde=int(base.index.min().year), anios_por_fecha=[int(min(r['n'] for r in filas)), int(max(r['n'] for r in filas))],
                excluidos=[t for _, _, t in c['excluir']], frase=hoy.get('frase'), frase_fecha=hoy['fecha'],
                epoca=filas, temporadas=temporadas, referencias=[f'{a}-{str(a + 1)[2:]}' for a in refs],
                cambio=[dict(fecha=t.strftime('%Y-%m-%d'), cm=None if pd.isna(x) else int(round(x)), m7=sem(t),
                             nivel=None if pd.isna(s.get(t, np.nan)) else round(float(s.get(t)), 2)) for t, x in ult60.items()],
                faltan_2026_27=faltan,
                media7_cm=sem(f), media7_anterior_cm=sem(f - pd.Timedelta(days=7)),
                iv_foro=dict(min_m=c['iv_foro'][0], max_m=c['iv_foro'][1], nivel_al_10_12_m=c['iv_foro_al_10_12'],
                             maximo_desde_10_12_m=round(float(s[s.index >= '2026-12-10'].max()), 2),
                             superado=bool(s[s.index >= '2026-12-10'].max() > c['iv_foro'][1])),   # se recalcula cada día
                mesa_m=c['mesa'])


def main():
    B = boletin()
    out = dict(informe=INFORME, iv_foro=IV_FORO, mesa=MESA, categorias=CATEG, ciudades={k: ciudad(k, c, B) for k, c in CIUDADES.items()})
    json.dump(out, open(PROC / 'ciudades.json', 'w'), ensure_ascii=False, separators=(',', ':'))
    for k, c in out['ciudades'].items():
        print(f"ciudades: {c['nombre']} {c['fecha']} {c['nivel_m']} m ({c['categoria']}), refs {c['referencias']}, {c['anios_por_fecha']} años por fecha → {c['frase']}")


if __name__ == '__main__':
    main()
