# corrientes.py — serie del Paraná en Corrientes para la sección de la cuenca (data/raw/parana/68100000_Corrientes_extendida.csv).
#   - hasta el 17/5/2024: ANA 68100000 (serie histórica, desde 1901), con los días que le faltan completados con el INA
#     (2.090 días, casi todo 2008–2012); fuente = 'ana' o 'ina';
#   - desde el 18/5/2024: Prefectura Naval Argentina vía INA (fuente 'ina') (data/raw/ina/19_Corrientes.csv; misma escala que la ANA:
#     en 42.939 días comunes 1901–2024, mediana de la diferencia 0 cm, 97% de los días a 1 cm o menos;
#     ver experimentos/corrientes/README.md);
#   - respaldo: la regresión sobre Itá Corá (día anterior) y Humaitá (DMH) rellena SOLO días pasados que le faltan al INA,
#     nunca después del último dato del INA (si el INA todavía no cargó el día, se usa su último día y la página lo dice).
#     Fuente marcada "reconstruido ...". Contra la Prefectura erró en promedio 31 cm (918 días, 2024–2026; máx. 1,02 m).
# Hasta el 11/12/2026 todo lo posterior a mayo de 2024 salía de la reconstrucción.
# Uso: python -m pipeline.corrientes
import pandas as pd
from sklearn.linear_model import LinearRegression

from pipeline.rutas import COR_EXT, EST, PAR, RAW

INA = RAW / 'ina' / '19_Corrientes.csv'
FIN_ANA = pd.Timestamp('2024-05-17')
rd = lambda f: pd.read_csv(f, parse_dates=['fecha']).set_index('fecha').nivel_cm.groupby(level=0).mean().asfreq('D') / 100


def reconstruccion(cor):
    X = pd.concat({'ic': rd(PAR / 'DMH_Ita_Cora.csv').shift(1), 'hu': rd(PAR / 'DMH_Humaita.csv')}, axis=1)
    j = pd.concat([cor.rename('c'), X], axis=1).dropna()
    m = LinearRegression().fit(j[['ic', 'hu']], j.c)
    Xp = X.dropna()
    return pd.Series(m.predict(Xp), index=Xp.index)


def main():
    cor = rd(EST / '68100000_Corrientes.csv')[:FIN_ANA].dropna()
    partes = [(cor, 'ana')]
    ina = pd.Series(dtype=float)
    if INA.exists():
        todo = pd.read_csv(INA, parse_dates=['fecha']).set_index('fecha').nivel_m
        partes.append((todo[(todo.index <= FIN_ANA) & ~todo.index.isin(cor.index)], 'ina'))   # huecos de la ANA
        ina = todo[todo.index > FIN_ANA]
        partes.append((ina, 'ina'))
    hasta = ina.index.max() if len(ina) else None            # sin INA (no descargado aún): la reconstrucción cubre todo
    rec = reconstruccion(rd(EST / '68100000_Corrientes.csv'))
    rec = rec[(rec.index > FIN_ANA) & ~rec.index.isin(ina.index)]
    if hasta is not None:
        rec = rec[rec.index < hasta]
    partes.append((rec, 'reconstruido (Itá Corá+Humaitá)'))
    ext = pd.concat([s.rename('n') for s, _ in partes]).sort_index()
    fuente = pd.concat([pd.Series(f, index=s.index) for s, f in partes]).sort_index()
    out = pd.DataFrame({'fecha': ext.index.strftime('%Y-%m-%d'), 'nivel_cm': (ext * 100).round(0).astype(int), 'fuente': fuente.values})
    out.to_csv(COR_EXT, index=False)
    print(f'Corrientes hasta {out.fecha.iloc[-1]} ({out.fuente.iloc[-1]}): {out.nivel_cm.iloc[-1] / 100} m; días por fuente: '
          + ', '.join(f'{k} {v}' for k, v in out.fuente.value_counts().items()))


if __name__ == '__main__':
    main()
