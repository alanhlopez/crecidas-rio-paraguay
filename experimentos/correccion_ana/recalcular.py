"""Recalcula las emisiones diarias del 10 al 15/12/2026 con el arreglo de la ANA (atraso medido por estación) y la ANA que
había cada día (último dato de cada estación según la proyección guardada). Escribe data/forecasts_recalculadas/AAAA-MM-DD.json,
marcadas recalculada=True. NO toca data/forecasts/ (las originales quedan como salieron) y registrar.py no las lee: no entran
en el seguimiento. Los rangos son los publicados desde el 14/12 (rangos_v2.csv, calibrados alrededor del v2 con la ANA del
mismo día); su cobertura con la línea corregida está en el backtest de esta carpeta.
Uso: PYTHONPATH=scripts python experimentos/correccion_ana/recalcular.py
"""
import json, sys
from datetime import datetime, timezone
from pathlib import Path
import pandas as pd
ROOT = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT / 'scripts'))
from modelo.emitir_v2 import emitir, errores_backtest
from modelo.registrar import entorno
DEST = ROOT / 'data' / 'forecasts_recalculadas'; DEST.mkdir(parents=True, exist_ok=True)
eb = errores_backtest()
for f in sorted((ROOT / 'data/forecasts').glob('2026-12-1*.json')):
    o = json.load(open(f)); t0 = o['datos_hasta']; dst = DEST / f.name
    if dst.exists(): print('ya existe', dst.name); continue
    ana_hasta = max(e['ultimo_dato'] for e in o['estaciones_aguas_arriba'])
    r = emitir(t0, eb, ana_hasta=ana_hasta)
    fut = [x for x in r['rows'] if x['dia'] > 0]
    doc = dict(recalculada=True, no_entra_en_seguimiento=True, original=f'data/forecasts/{f.name}',
               motivo='La emisión original se calculó con las 9 estaciones de la ANA vacías (NaN) por su atraso de 1–2 días. '
                      'Recalculada el 16/12/2026 con el atraso medido de cada estación, igual al entrenar y al predecir.',
               modelo='v2 con la ANA atrasada según el atraso medido al emitir', datos_hasta=t0, ana_hasta=ana_hasta,
               nivel_al_emitir_m=round(r['nivel0'], 2), recalculada_utc=datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
               entorno=entorno(), estaciones_aguas_arriba=r['entradas'], aviso_entradas=r['aviso_entradas'],
               proyeccion=[{k: x[k] for k in ('fecha', 'dia', 'prediccion', 'p05', 'p20', 'p80', 'p95')} for x in fut],
               indicadores=r['IND'].to_dict(orient='records'))
    with open(dst, 'x') as fh: json.dump(doc, fh, ensure_ascii=False, indent=1)
    print(dst.name, {h: round(r['pred'][h], 2) for h in (3, 7, 15, 30)}, '| original:', {i['horizonte_dias']: i['nivel_proyectado_m'] for i in o['indicadores']}, flush=True)
