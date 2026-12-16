# estado.py — fechas de actualización y verificación de las frases escritas a mano en web/index.html.
# Salida: data/processed/estado.json (lo lee la página: completa fechas y marca como desactualizada la frase que dejó de ser cierta).
# Cada frase con un juicio sobre los datos lleva en el HTML data-afirma="<id>"; acá está la condición que la hace cierta.
# Si una deja de cumplirse, se imprime "AVISO:" (la automatización lo muestra) y hay que reescribir la frase a mano.
import json
import re
from datetime import datetime, timezone

import pandas as pd

from pipeline.rutas import ASU, PROC, WEB, estacion

NORTE = ['66010000', '66070004', '66120000', '66600000']  # Barra do Bugres, Cáceres, Porto Conceição, São Jerônimo
ALTO, BAJO = 75, 25  # mismos umbrales que los colores de cuenca.js (la franja "normal" es la mitad central de los años)
MESES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre']


def epoca_hoy(raw):
    """Control de la frase calculada de "¿Es normal este nivel para la época del año?" (epoca_hoy.json, pipeline/epoca.py), con
    un cálculo aparte: último dato contra el mismo día y mes de 1904 al 31/8/2026. Tiene que nombrar el nivel, el puesto correcto
    y el máximo con su año, y no decir "récord histórico"."""
    s = raw.dropna(); f, v = s.index[-1], round(float(s.iloc[-1]), 2)
    try:
        h = json.load(open(PROC / 'epoca_hoy.json'))['rows'][0]
    except Exception as e:   # nunca frena la cadena: la frase queda marcada y se avisa
        return False, f'no se pudo leer epoca_hoy.json ({type(e).__name__}: {e})'
    if h.get('fecha') != f'{f:%Y-%m-%d}':
        return False, f"epoca_hoy.json es del {h.get('fecha')} y el último dato de Asunción es del {f.date()} (epoca.py no corrió o falló)"
    b = s[(s.index <= '2026-08-31') & (s.index.month == f.month) & (s.index.day == f.day)].round(2)
    if b.empty: return h.get('frase') is None, f'{f.date()}: sin base para esta fecha'
    mx, am = float(b.max()), int(b.idxmax().year); puesto = int((b > v).sum()) + 1
    num = lambda x: f'{x:.2f}'.replace('.', ',')
    fr = h.get('frase') or ''
    ok = (h['fecha'] == f'{f:%Y-%m-%d}' and f'{num(v)} m' in fr and f'{num(mx)} m, en {am}' in fr and 'récord' not in fr.lower()
          and ((puesto == 1 and 'más alto para esta fecha' in fr and f'{puesto + 1}.º' not in fr) or (puesto > 1 and f'{puesto}.º nivel más alto para esta fecha' in fr)))
    return ok, f'{f.date()}: {v} m, puesto {puesto} de {len(b) + 1}, máximo de la base {mx} m en {am}; frase: {fr}'


def main():
    raw = pd.read_csv(ASU, parse_dates=['fecha']).set_index('fecha').nivel_m
    raw = raw[~raw.index.duplicated(keep='last')].sort_index()
    serie = raw.asfreq('D')
    C = pd.read_csv(PROC / 'crecidas.csv'); cur = C[C.estado == 'en curso']
    cu = pd.read_csv(PROC / 'cuenca_estado.csv', dtype={'codigo': str}).set_index('codigo')
    pct = lambda c: int(cu.loc[c, 'percentil'])
    T = pd.read_csv(PROC / 'trayectorias.csv')
    ahora_py = pd.Timestamp.now(tz='America/Asuncion')

    maximo = serie.idxmax()
    try: ep_ok, ep_det = epoca_hoy(raw)
    except Exception as e: ep_ok, ep_det = False, f'control epoca-hoy falló ({type(e).__name__}: {e})'
    af = {
        'epoca-hoy': (ep_ok, ep_det),
        'crecida-en-curso': (len(cur) == 1, f'crecidas en curso: {len(cur)}'),
        'crecida-actual-2026': ('2026 (actual)' in set(T.crecida), 'core.js y charts.js usan la etiqueta "2026 (actual)"'),
        'critico-alcanzado': (len(cur) == 1 and float(cur.pico_m.iloc[0]) >= 5.5, f'pico de la crecida en curso: {cur.pico_m.iloc[0] if len(cur) else "—"} m'),
        'record-1983': (maximo.year == 1983 and round(float(serie.max()), 2) == 9.01, f'máximo de la serie: {serie.max():.2f} m el {maximo.date()}'),
        'cuenca-sur': (pct('66910000') >= ALTO and pct('67100000') >= ALTO, f'percentil Miranda {pct("66910000")}, Porto Murtinho {pct("67100000")} (alto: ≥{ALTO})'),
        'cuenca-concepcion': (pct('67400000') == 100, f'percentil Concepción {pct("67400000")} (la frase dice: por encima de todos los años)'),
        'cuenca-norte': (all(pct(c) < 50 for c in NORTE), 'percentiles cabecera norte ' + ', '.join(f'{c}: {pct(c)}' for c in NORTE)
                         + ' (la frase dice: las cuatro por debajo de la mitad de los años, < 50)'),
        'cuenca-parana': (pct('68100000') >= ALTO, f'percentil Corrientes {pct("68100000")} (alto: ≥{ALTO})'),
    }
    # Toda frase marcada en el HTML tiene que tener su condición acá, y al revés
    html = (WEB / 'index.html').read_text()
    en_html = set(re.findall(r'data-afirma="([^"]+)"', html))
    faltan = (en_html - set(af)) | {k for k in af if k not in en_html and k != 'crecida-actual-2026'}
    if faltan: raise ValueError(f'estado.py: afirmaciones sin condición o sin frase en el HTML: {sorted(faltan)}')

    from pipeline.descargar_ana import ESTACIONES as ANA_EST
    ana = [pd.read_csv(estacion(c)).fecha.max() for c in ANA_EST]  # las 9 estaciones que se descargan (y usa el modelo)
    cruce = cur.fecha_cruce_4_5m.iloc[0] if len(cur) else None
    out = dict(
        actualizado_utc=datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
        actualizado_texto=f'{ahora_py.day} de {MESES[ahora_py.month - 1]} de {ahora_py.year}',
        dmh_asuncion_hasta=f'{raw.dropna().index.max():%Y-%m-%d}',
        ana_hasta=min(ana),
        primer_anio=int(serie.index.min().year), ultimo_anio=int(raw.dropna().index.max().year),
        dias_sin_dato=int(serie.isna().sum()),
        cruce_alerta_crecida_actual=cruce,
        afirmaciones=[dict(id=k, ok=bool(ok), detalle=det) for k, (ok, det) in af.items()],
    )
    # La fecha de actualización cambia solo si cambió algo más (si no, cada corrida sin datos nuevos generaría un commit)
    previo = PROC / 'estado.json'
    if previo.exists():
        p = json.load(open(previo)); p = p['rows'][0] if 'rows' in p else p
        sin_fecha = lambda d: {k: v for k, v in d.items() if not k.startswith('actualizado') and k != 'afirmaciones'}
        p_af = pd.read_csv(PROC / 'afirmaciones.csv').to_dict(orient='records') if (PROC / 'afirmaciones.csv').exists() else None
        if sin_fecha(p) == sin_fecha(out) and p_af == out['afirmaciones']:
            out['actualizado_utc'], out['actualizado_texto'] = p['actualizado_utc'], p['actualizado_texto']
    # Formato {rows, meta}: el tipo Dashboard de Claude y dash-shim.js lo leen como una fila
    fila = {k: v for k, v in out.items() if k != 'afirmaciones'}
    json.dump({'rows': [fila], 'meta': [{'label': 'estado.py', 'value': open(__file__).read(), 'type': 'code', 'lang': 'python'}]},
              open(previo, 'w'), ensure_ascii=False, indent=1)
    pd.DataFrame(out['afirmaciones']).to_csv(PROC / 'afirmaciones.csv', index=False)
    malas = [a for a in out['afirmaciones'] if not a['ok']]
    for a in malas: print(f"AVISO: la frase '{a['id']}' de index.html dejó de ser cierta ({a['detalle']}). Hay que reescribirla.")
    if not malas: print(f'estado: {len(af)} frases verificadas, todas siguen siendo ciertas')
    return out


if __name__ == '__main__':
    main()
