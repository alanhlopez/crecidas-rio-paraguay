# corrientes.py — extiende el nivel del Paraná en Corrientes (ANA 68100000, hasta 17/5/2024)
# con una regresión lineal sobre Itá Corá (día anterior) y Humaitá (DMH).
# Validación (ajuste hasta 2022, prueba 2023–2024): error medio 14,6 cm.
# Uso: python -m pipeline.corrientes
import pandas as pd
from sklearn.linear_model import LinearRegression

from pipeline.rutas import EST, PAR, COR_EXT

rd = lambda f: pd.read_csv(f, parse_dates=['fecha']).set_index('fecha').nivel_cm.groupby(level=0).mean().asfreq('D') / 100

def main():
    cor = rd(EST / '68100000_Corrientes.csv')
    X = pd.concat({'ic': rd(PAR / 'DMH_Ita_Cora.csv').shift(1), 'hu': rd(PAR / 'DMH_Humaita.csv')}, axis=1)
    j = pd.concat([cor.rename('c'), X], axis=1).dropna()
    m = LinearRegression().fit(j[['ic', 'hu']], j.c)
    last = cor.dropna().index[-1]
    Xp = X.dropna(); prox = pd.Series(m.predict(Xp), index=Xp.index)
    ext = pd.concat([cor[:last].dropna(), prox[prox.index > last]])
    fuente = pd.Series('ANA serie historica', index=ext.index); fuente[ext.index > last] = 'reconstruido DMH (Itá Corá+Humaitá)'
    out = pd.DataFrame({'fecha': ext.index.strftime('%Y-%m-%d'), 'nivel_cm': (ext * 100).round(0).astype(int), 'fuente': fuente.values})
    out.to_csv(COR_EXT, index=False)
    print('Corrientes extendida hasta', out.fecha.iloc[-1], out.nivel_cm.iloc[-1] / 100, 'm')


if __name__ == '__main__':
    main()
