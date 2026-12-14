"""Control de la planilla de la ANNP (data/raw/annp/niveles.csv), 14/12/2026. Compara cada lectura con la fecha de su
'última actualización' (no la de la planilla).
1. Estaciones de Brasil contra la ANA (promedio diario; la ANNP es una lectura de la mañana → se esperan ~2 cm).
2. Estaciones de la ANNP contra Lumajava en los días que coinciden (Lumajava solo tiene sep–dic 2026).
3. Coherencia interna: |nivel − nivel del día anterior en la planilla| contra la variación que publica la misma planilla
   (sin signo). Es la única prueba posible para las filas [raw] (jul–sep 2025) de estaciones sin otra fuente.
Se informa por estación y separando filas [raw] de las normales. Uso: python experimentos/annp_control/control.py
"""
import glob
import unicodedata

import pandas as pd

A = pd.read_csv('data/raw/annp/niveles.csv', dtype=str)
A = A[A.nivel_m != ''].copy(); A['nivel'] = A.nivel_m.astype(float)
A['f'] = pd.to_datetime(A.ultima_actualizacion, format='%d/%m/%Y', errors='coerce'); A['raw'] = A.texto.str.endswith('[raw]')
norm = lambda t: unicodedata.normalize('NFKD', t).encode('ascii', 'ignore').decode().upper()
A['est'] = A.estacion.map(norm)
out = []


def comparar(nombre, filtro, serie, fuente, tol):
    T = A[filtro].copy(); T['otra'] = [serie.get(f) for f in T.f]; T = T.dropna(subset=['otra'])
    T['dif'] = (T.nivel - T.otra).round(2)
    for raw, g in T.groupby('raw'):
        out.append(dict(control=fuente, estacion=nombre, filas='[raw]' if raw else 'normales', n=len(g), mediana_dif_cm=round(g.dif.median() * 100),
                        pct_dentro_tol=round(100 * (g.dif.abs() <= tol).mean(), 1), tolerancia_cm=round(tol * 100), max_abs_cm=round(g.dif.abs().max() * 100)))


ana = lambda c: pd.read_csv(glob.glob(f'data/raw/estaciones/{c}_*.csv')[0], parse_dates=['fecha']).groupby('fecha').nivel_cm.mean() / 100
for nm, pat, c in [('Cáceres', 'CACERES', '66070004'), ('Ladário', 'LADARIO', '66825000'), ('Porto Murtinho', 'MURTINHO', '67100000'), ('Coímbra', 'COIMBRA', '66970000')]:
    comparar(nm, A.est.str.contains(pat), ana(c), 'ANA', 0.03)
L = pd.read_csv('data/raw/lumajava/estaciones.csv', dtype=str)
for slug in ['antequera', 'rosario', 'villeta', 'ita-enramada', 'isla-margarita', 'ciudad-del-este', 'encarnacion', 'coratei', 'panchito-lopez', 'ita-piru', 'yguazu', 'villa-florida']:
    s = pd.read_csv(f'data/raw/lumajava/{slug}.csv', parse_dates=['fecha']).groupby('fecha').nivel_m.mean()
    pat = norm(slug.replace('-', ' ')).replace('ITA ', 'ITA ')
    comparar(slug, A.est.str.replace('PUERTO ', '').str.contains(pat.split()[0]) & A.est.str.contains(pat.split()[-1]), s, 'Lumajava', 0.02)
# 3. coherencia interna con la variación publicada
A = A.sort_values(['est', 'f']); A['ant'] = A.groupby('est').nivel.shift(1); A['f_ant'] = A.groupby('est').f.shift(1)
C = A[(A.f - A.f_ant).dt.days.eq(1) & (A.variacion_cm_sin_signo != '')].copy()
C['salto_cm'] = ((C.nivel - C.ant).abs() * 100).round(); C['var'] = C.variacion_cm_sin_signo.astype(float)
C['ok'] = (C.salto_cm - C['var']).abs() <= 2
for (e, raw), g in C.groupby(['estacion', 'raw']):
    out.append(dict(control='variación publicada', estacion=e, filas='[raw]' if raw else 'normales', n=len(g), pct_dentro_tol=round(100 * g.ok.mean(), 1), tolerancia_cm=2))
R = pd.DataFrame(out); R.to_csv('experimentos/annp_control/control.csv', index=False)
pd.set_option('display.width', 200); print(R.to_string(index=False))

# 4. Filas dudosas (revisadas a mano el 14/12/2026). No se usan para nada hasta revisarlas; el dato crudo no se toca.
DUDOSAS = [
    ('COÍMBRA', None, 'no coincide con la ANA (Forte Coimbra 66970000): en jun–jul 2025 la ANNP marca 0,5–1,2 m más y en ago 2025 0,5 m menos; '
                      'la diferencia cambia de a poco, no es un error de lectura del PDF. Puede ser otra regla u otra fuente.'),
    ('PUERTO CÁCERES', '2026-01-27', '61,7 m: error de tipeo probable (ANA ese día: 1,78 m)'),
    ('PUERTO MURTINHO', '2026-11-23', '2,39 m con variación 49 cm; ANA ese día: 3,51 m'),
    ('ITA PIRU', '2026-11-20', '4,15 m; DMH ese día: 7,15 m (Lumajava también 7,15)'),
]
B = pd.read_csv('data/raw/annp/niveles.csv', dtype=str)
D = []
for est, f, motivo in DUDOSAS:
    m = (B.estacion == est) & ((B.fecha_planilla == f) if f else True)
    D += [dict(fecha_planilla=x, estacion=est, calidad='dudosa', motivo=motivo) for x in B[m].fecha_planilla]
pd.DataFrame(D).to_csv('data/raw/annp/calidad.csv', index=False)
print(f'\ncalidad.csv: {len(D)} filas dudosas')
