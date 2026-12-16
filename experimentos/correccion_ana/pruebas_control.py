"""Pruebas del arreglo de la ANA (16/12/2026), sin escribir nada en data/:
  1. emisión del 15/12 con la ANA que había ese día (hasta el 14/12): ninguna estación vacía.
  2. una estación (Coxim) con 7 días de atraso: se excluye y no hay aviso.
  3. Porto Murtinho con 7 días de atraso: se excluye y hay aviso de entradas.
  4. cuatro estaciones con 7 días de atraso: aviso.
  5. un hueco de 11 días en Miranda que deja vacío su cambio a 60 días: Miranda se excluye con el motivo.
  6. una variable vacía que llega al modelo sin estar excluida (se fuerza con un ana_atrasada roto): la emisión se frena.
Uso: PYTHONPATH=scripts python experimentos/correccion_ana/pruebas_control.py
"""
import sys
from pathlib import Path
import pandas as pd
ROOT = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT / 'scripts'))
import modelo.emitir_v2 as E, modelo.proy_corto_v2 as P

orig = P.serie_up
def con_cortes(cortes, huecos=None):
    def f(code, hasta=None):
        s = orig(code, hasta)
        if code in cortes: s = s[s.index <= cortes[code]]
        if huecos and code in huecos: s = s.drop(huecos[code], errors='ignore')
        return s
    return f

def probar(nombre, cortes={}, huecos=None):
    P.serie_up = E.serie_up = con_cortes(cortes, huecos)
    try:
        r = E.emitir('2026-12-15', ana_hasta='2026-12-14')
        exc = [f"{e['estacion']}: {e['motivo_exclusion']}" for e in r['entradas'] if e['excluida']]; vac = [e['estacion'] for e in r['entradas'] if e['sin_valor']]
        print(f"{nombre}: emitida | 7 d {r['pred'][7]:.2f} m | excluidas {exc} | vacías {vac} | aviso: {r['aviso_entradas']}")
    except E.EntradasIncompletas as e:
        print(f'{nombre}: FRENADA -> {str(e)[:160]}')
    finally:
        P.serie_up = E.serie_up = orig

t7 = pd.Timestamp('2026-12-08')
probar('1 normal')
probar('2 Coxim 7 días', {'66870000': t7})
probar('3 Porto Murtinho 7 días', {'67100000': t7})
probar('4 cuatro estaciones 7 días', {c: t7 for c in ['66010000', '66070004', '66120000', '66600000']})
probar('5 hueco en Miranda', huecos={'66910000': pd.date_range('2026-10-05', '2026-10-15')})
bueno = E.ana_atrasada
def roto(XU, atraso, t0=None):   # simula un error: deja pasar una variable vacía sin excluirla
    X, exc = bueno(XU, atraso, None); X = X.copy(); X.loc[t0, X.columns[0]] = float('nan'); return X, exc
E.ana_atrasada = roto; probar('6 variable vacía sin excluir'); E.ana_atrasada = bueno
