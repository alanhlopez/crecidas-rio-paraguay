"""Pendiente media de la superficie del agua con los ceros publicados (22/12/2026, evaluación interna; no cambia el mapa).
Fuente de los ceros (único origen con valores para estas estaciones): tabla "Cotas de los ceros de las escalas hidrométricas", FIUNA,
"Zonificación de áreas inundables del río Paraguay", convenio FONPLATA OCT/RC/PAR-4/96, reproducida en el Informe de avance del
proyecto CONACYT 14-INV-280 (UC, 30/3/2017), anexo 3, pp. 44–45: columna ADOPTADO, referida al IGM paraguayo; km = kilometraje fluvial
de la misma tabla. Alberdi no tiene cota en la tabla (no se usa). Asunción: 54,04 (la medición CEMIT-UNA/DMH/FIUNA de 2024 da 54,107).
Advertencia del propio informe: las cotas no están referidas a un mismo origen en todo el río; en el tramo Apa–Pilcomayo y aguas
abajo (estaciones paraguayas), al IGM paraguayo. Los ceros pueden haber cambiado desde 1996 (no verificado)."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT / 'scripts'))
import pandas as pd
from pipeline.rutas import ASU
from pipeline.ciudades import CIUDADES, serie
CERO = {'concepcion': (64.42, 700), 'asuncion': (54.04, 390), 'villeta': (52.86, 353), 'pilar': (46.46, 89)}
a = pd.read_csv(ASU, parse_dates=['fecha']).groupby('fecha').nivel_m.last()
S = {'asuncion': a, 'concepcion': serie(CIUDADES['concepcion']), 'pilar': serie(CIUDADES['pilar']),
     'villeta': pd.read_csv(ROOT / 'data/raw/estaciones/67700000_Villeta.csv', parse_dates=['fecha']).groupby('fecha').nivel_cm.mean() / 100}
def tramo(arriba, abajo):
    (z1, k1), (z2, k2) = CERO[arriba], CERO[abajo]
    d = pd.DataFrame({'h1': S[arriba], 'h2': S[abajo], 'asu': a}).dropna()
    d['cm_km'] = 100 * ((z1 + d.h1) - (z2 + d.h2)) / (k1 - k2)
    return d, k1 - k2
for arr, ab in [('concepcion', 'asuncion'), ('asuncion', 'villeta'), ('asuncion', 'pilar')]:
    d, km = tramo(arr, ab); al = d[d.asu > 7]
    print(f"\n{arr} → {ab} ({km} km por el río): {len(d)} días con las dos lecturas")
    print('  por nivel en Asunción (mediana cm/km):', d.groupby(pd.cut(d.asu, [-2, 2, 4, 6, 7, 8, 9.5]), observed=True).cm_km.median().round(1).to_dict())
    if len(al): print(f"  Asunción > 7 m: {len(al)} días, mediana {al.cm_km.median():.1f} cm/km (p10 {al.cm_km.quantile(.1):.1f}, p90 {al.cm_km.quantile(.9):.1f}); por año:",
                      al.groupby(al.index.year).cm_km.median().round(1).to_dict())
    print('  últimos días:', ', '.join(f"{i:%d/%m} {v:.1f}" for i, v in d.cm_km.tail(5).items()))
