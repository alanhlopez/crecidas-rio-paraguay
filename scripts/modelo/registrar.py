# registrar.py — registro diario de proyecciones del modelo v2 y su evaluación contra lo que después marcó el río.
#
#   data/forecasts/AAAA-MM-DD.json   una proyección por cada fecha de dato de Asunción (AAAA-MM-DD = último dato usado).
#                                     Se escribe una sola vez y nunca se sobrescribe, aunque después la DMH corrija datos.
#   data/processed/corto_ultima.json  la proyección más reciente, en el formato de corto_proyeccion.json, con 'observado'
#                                     completado a medida que llegan datos (para el gráfico "actualizada cada día").
#   data/processed/registro_eval.csv  cada proyección registrada (y la publicada del 8/12) contra el nivel real, por horizonte.
#   data/processed/registro_resumen.csv  error medio acumulado por horizonte, con persistencia y backtest como referencia.
#
# El método es el del backtest y la proyección congelada (emitir_v2.py), sin cambios. Mirar estos resultados NO es motivo para
# ajustar el modelo sin repetir el backtest.
# Uso: python -m modelo.registrar
import json
import platform
import subprocess
import sys
from datetime import datetime, timezone

import lightgbm
import numpy as np
import pandas as pd

from modelo.emitir_v2 import EntradasIncompletas, emitir, errores_backtest, meta_v2
from pipeline.entradas import archivos_v2, huella
from pipeline.rutas import ASU, FORECASTS, PROC, ROOT

HZ_EVAL = [1, 3, 7, 15, 30]


def entorno():
    try:
        commit = subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=ROOT, capture_output=True, text=True).stdout.strip() or None
    except OSError:
        commit = None
    return dict(plataforma=f'{platform.system()} {platform.machine()}', python=platform.python_version(), lightgbm=lightgbm.__version__,
                pandas=pd.__version__, numpy=np.__version__, commit=commit)


def asuncion():
    raw = pd.read_csv(ASU, parse_dates=['fecha']).set_index('fecha').nivel_m
    return raw[~raw.index.duplicated(keep='last')].dropna().sort_index()


def emitir_si_corresponde():
    """Emite y guarda la proyección del último dato de Asunción si todavía no está registrada. Devuelve la ruta o None."""
    raw = asuncion(); D = raw.index.max()
    f = FORECASTS / f'{D:%Y-%m-%d}.json'
    if f.exists():
        print(f'registrar: ya existe la proyección con datos al {D.date()}, no se toca'); return None
    eb = errores_backtest()
    try:
        r = emitir(None, eb)
    except EntradasIncompletas as e:   # control: nunca emitir con variables de la ANA vacías; la cadena sigue
        print(f'registrar: AVISO no se emite la proyección con datos al {D.date()}: {e}'); return None
    assert r['t0'] == D, f"el modelo tomó {r['t0'].date()} como último dato y Asunción termina el {D.date()}"
    fut = [x for x in r['rows'] if x['dia'] > 0]
    doc = dict(modelo='v2 (LightGBM directo, Asunción + 9 estaciones ANA aguas arriba)', experimental=True,
               aviso='Proyección experimental. No es un pronóstico oficial de la DMH.',
               datos_hasta=f'{D:%Y-%m-%d}', nivel_al_emitir_m=round(r['nivel0'], 2),
               emitida_utc=datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), entorno=entorno(),
               estaciones_aguas_arriba=r['entradas'], aviso_entradas=r['aviso_entradas'],
               version_ana='atraso medido por estación (corrección del 16/12/2026)',
               archivos_entrada=huella(archivos_v2()),  # sha256 de cada archivo usado: reproducir exacto
               proyeccion=[{k: x[k] for k in ('fecha', 'dia', 'prediccion', 'p05', 'p20', 'p80', 'p95')} for x in fut],
               indicadores=r['IND'].to_dict(orient='records'))
    FORECASTS.mkdir(parents=True, exist_ok=True)
    with open(f, 'x') as fh:  # 'x': falla si el archivo apareció mientras tanto; nunca sobrescribe
        json.dump(doc, fh, ensure_ascii=False, indent=1)
    atrasadas = [f"{e['estacion']} ({e['dias_de_atraso']} d)" for e in r['entradas'] if e['dias_de_atraso'] > 0]
    if r['aviso_entradas']: print(f"registrar: AVISO {r['aviso_entradas']}")
    print(f'registrar: proyección con datos al {D.date()} guardada en {f.relative_to(ROOT)}; '
          + ', '.join(f"{x['dia']} d: {x['prediccion']:.2f} m" for x in fut if x['dia'] in (3, 7, 15, 30))
          + (f' | estaciones ANA atrasadas: {", ".join(atrasadas)}' if atrasadas else ''))
    return f


def proyecciones():
    """Todas las proyecciones a evaluar: la publicada (congelada, 8/12) y las del registro diario."""
    out = []
    C = json.load(open(PROC / 'corto_proyeccion.json'))
    e = next(x for x in C['rows'] if x['dia'] == 0)
    out.append(dict(emision=e['fecha'], tipo='publicada (congelada)', nivel0=e['observado'], filas=[x for x in C['rows'] if x['dia'] > 0]))
    for f in sorted(FORECASTS.glob('*.json')):
        d = json.load(open(f))
        out.append(dict(emision=d['datos_hasta'], tipo='registro diario', nivel0=d['nivel_al_emitir_m'], filas=d['proyeccion']))
    return out


def evaluar():
    raw = asuncion(); P = proyecciones()
    rows = []
    for p in P:
        for x in p['filas']:
            v = raw.get(pd.Timestamp(x['fecha']))
            obs = None if v is None or pd.isna(v) else round(float(v), 2)
            rows.append(dict(emision=p['emision'], tipo=p['tipo'], horizonte_dias=x['dia'], fecha_objetivo=x['fecha'], nivel_al_emitir_m=p['nivel0'],
                             prediccion_m=x['prediccion'], p05=x['p05'], p20=x['p20'], p80=x['p80'], p95=x['p95'], observado_m=obs,
                             error_m=None if obs is None else round(x['prediccion'] - obs, 2),
                             error_persistencia_m=None if obs is None else round(p['nivel0'] - obs, 2),
                             dentro_20_80=None if obs is None else bool(x['p20'] <= obs <= x['p80']),
                             dentro_05_95=None if obs is None else bool(x['p05'] <= obs <= x['p95'])))
    E = pd.DataFrame(rows)
    E.to_csv(PROC / 'registro_eval.csv', index=False)
    MET = pd.read_csv(PROC / 'corto_metricas.csv')
    bt = MET[(MET.regimen == 'subida rápida (>1 m en 10 días)')].pivot(index='horizonte_dias', columns='modelo', values='mae_m')
    res = []
    for h in HZ_EVAL:
        s = E[(E.horizonte_dias == h) & E.observado_m.notna()]
        n = len(s)
        res.append(dict(horizonte_dias=h, proyecciones_evaluadas=n,
                        proyecciones_pendientes=int(((E.horizonte_dias == h) & E.observado_m.isna()).sum()),
                        error_medio_m=round(float(s.error_m.abs().mean()), 2) if n else None,
                        sesgo_m=round(float(s.error_m.mean()), 2) if n else None,
                        error_medio_persistencia_m=round(float(s.error_persistencia_m.abs().mean()), 2) if n else None,
                        pct_dentro_20_80=round(100 * float(s.dentro_20_80.astype(bool).mean())) if n else None,
                        pct_dentro_05_95=round(100 * float(s.dentro_05_95.astype(bool).mean())) if n else None,
                        error_medio_backtest_subidas_m=round(float(bt.loc[h, 'lgbm_aguas_arriba']), 2) if h in bt.index else None))
    R = pd.DataFrame(res); R.to_csv(PROC / 'registro_resumen.csv', index=False)
    print('registrar: evaluación ' + ', '.join(f"{r.horizonte_dias} d: n={r.proyecciones_evaluadas}" + (f" error {r.error_medio_m:.2f} m" if r.proyecciones_evaluadas else '')
                                              for r in R.itertuples()))
    return E, R


def ultima():
    """corto_ultima.json: la proyección registrada más reciente con el nivel observado alrededor, como corto_proyeccion.json."""
    fs = sorted(FORECASTS.glob('*.json'))
    if not fs: return None
    d = json.load(open(fs[-1])); raw = asuncion(); t0 = pd.Timestamp(d['datos_hasta'])
    obs = lambda t: (None if pd.isna(raw.get(t, np.nan)) else round(float(raw[t]), 2))
    rows = [dict(fecha=f'{t0 + pd.Timedelta(days=k):%Y-%m-%d}', dia=k, observado=obs(t0 + pd.Timedelta(days=k)),
                 prediccion=None, p05=None, p20=None, p80=None, p95=None) for k in range(-90, 1)]
    rows[-1].update(observado=d['nivel_al_emitir_m'], **{k: d['nivel_al_emitir_m'] for k in ('prediccion', 'p05', 'p20', 'p80', 'p95')})
    for x in d['proyeccion']: rows.append(dict(x, observado=obs(pd.Timestamp(x['fecha']))))
    meta = meta_v2(t0, d['estaciones_aguas_arriba'])
    meta.insert(0, {"label": "Emisión", "value": f"Proyección emitida automáticamente con datos hasta el {t0.day}/{t0.month}/{t0.year} ({d['emitida_utc']}). Se emite una por cada día con dato nuevo de la DMH y queda guardada sin cambios en data/forecasts/."})
    atr = [e for e in d['estaciones_aguas_arriba'] if e['dias_de_atraso'] > 0]
    if atr:
        por_fecha = {}
        for e in atr: por_fecha.setdefault(e['ultimo_dato'], []).append(e['estacion'])
        dm = lambda f: f'{int(f[8:])}/{int(f[5:7])}'
        txt = '; '.join((f'las {len(n)}' if len(n) == len(d['estaciones_aguas_arriba']) else ', '.join(n)) + f' hasta el {dm(f)}' for f, n in sorted(por_fecha.items()))
        meta.insert(1, {"label": "Estaciones atrasadas", "value": txt})
    if d.get('aviso_entradas'): meta.insert(1, {"label": "Aviso de entradas", "value": d['aviso_entradas']})
    json.dump({"rows": rows, "meta": meta, "indicadores": d['indicadores'], "version_ana": d.get('version_ana')}, open(PROC / 'corto_ultima.json', 'w'), ensure_ascii=False)
    return fs[-1]


def main():
    emitir_si_corresponde()
    ultima()
    evaluar()


if __name__ == '__main__':
    sys.exit(main())
