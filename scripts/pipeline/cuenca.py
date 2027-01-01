# cuenca.py — estado de 21 estaciones de la cuenca (últimas 2 semanas vs el mismo período de cada año)
# y series de los últimos 150 días con la franja p10–p90 de años anteriores (reconstruido=1: día de Corrientes sin dato oficial).
# Salidas: data/processed/cuenca_estado.csv, data/processed/cuenca_series.csv
# Uso: python -m pipeline.cuenca
import numpy as np, pandas as pd

from pipeline.rutas import ASU, PAR, PROC, estacion as G
INFO = [  # archivo, código, estación, río, zona, orden aguas abajo
 (G('66010000'),'66010000','Barra do Bugres','Paraguay','Cabecera norte (Mato Grosso)',1),
 (G('66070004'),'66070004','Cáceres','Paraguay','Cabecera norte (Mato Grosso)',2),
 (G('66120000'),'66120000','Porto Conceição','Paraguay','Cabecera norte (Mato Grosso)',3),
 (G('66600000'),'66600000','São Jerônimo','Piquiri','Cabecera norte (Mato Grosso)',4),
 (G('66870000'),'66870000','Coxim','Taquari','Afluentes del sur (Mato Grosso do Sul)',5),
 (G('66910000'),'66910000','Miranda','Miranda','Afluentes del sur (Mato Grosso do Sul)',6),
 (G('66825000'),'66825000','Ladário','Paraguay','Pantanal',7),
 (G('66960008'),'66960008','Porto Esperança','Paraguay','Pantanal',8),
 (G('67005000'),'67005000','Bahía Negra','Paraguay','Río Paraguay en Paraguay',9),
 (G('67024000'),'67024000','Fuerte Olimpo','Paraguay','Río Paraguay en Paraguay',10),
 (G('67100000'),'67100000','Porto Murtinho','Paraguay','Río Paraguay en Paraguay',11),
 (G('67120000'),'67120000','Vallemí','Paraguay','Río Paraguay en Paraguay',12),
 (G('67400000'),'67400000','Concepción','Paraguay','Río Paraguay en Paraguay',13),
 (ASU,'2000086218','Asunción (DMH)','Paraguay','Asunción y aguas abajo',14),
 (PAR / 'DMH_Alberdi.csv','2000086254','Alberdi','Paraguay','Asunción y aguas abajo',15),
 (G('67900000'),'67900000','Pilar','Paraguay','Asunción y aguas abajo',16),
 (PAR / 'DMH_Humaita.csv','2000086252','Humaitá','Paraguay','Confluencia con el Paraná',17),
 (PAR / 'DMH_Ayolas.csv','2000086261','Ayolas','Paraná','Río Paraná',18),
 (PAR / 'DMH_Ita_Cora.csv','2000086288','Itá Corá','Paraná','Río Paraná',19),
 (PAR / 'DMH_Paso_de_Patria.csv','2000086258','Paso de Patria','Paraná','Río Paraná',20),
 (PAR / '68100000_Corrientes_extendida.csv','68100000','Corrientes (Argentina)','Paraná','Confluencia con el Paraná',21)]

# Series con un cambio de escala (cero o control de la regla) sin resolver: no se calcula percentil ni franja histórica,
# porque mezclarían años medidos con escalas distintas. Prueba en experimentos/cuenca_escalas/ (13/12/2026).
ESCALA_NO_COMPARABLE = {
    '67005000': 'desde 2021 marca ~1,7–2 m más que antes para el mismo nivel en Porto Esperança',
    '2000086258': 'desde mediados de 2022 marca ~1,3–1,5 m más que antes para el mismo nivel en Corrientes',
}

def load(fn):
    d = pd.read_csv(fn, parse_dates=['fecha']).set_index('fecha')
    return (d.nivel_m * 100 if 'nivel_m' in d else d.nivel_cm).groupby(level=0).mean().asfreq('D')

est, ser = [], []
def stats(s, name, code, rio, zona, orden):
    last = s.dropna().index.max(); w0, w1 = last - pd.Timedelta(days=13), last; now = s[w0:w1].mean()
    # misma ventana de 14 días corrida k años (no replace(year=): si la ventana cruza el 1/1 queda al revés; error del 1/1/2027)
    corr = lambda k: (w0 - pd.DateOffset(years=k), w1 - pd.DateOffset(years=k))
    hist = pd.Series({last.year - k: s[slice(*corr(k))].mean() for k in range(1, last.year - 1900 + 1)}).dropna()
    prev = s.get(last - pd.Timedelta(days=14), np.nan)
    est.append(dict(codigo=code, estacion=name, rio=rio, zona=zona, orden=orden, ultimo_dato=last.strftime('%Y-%m-%d'),
        nivel_hoy_m=round(s[last]/100, 2), promedio_14d_m=round(now/100, 2), mediana_historica_m=round(hist.median()/100, 2),
        p10_m=round(hist.quantile(.1)/100, 2), p90_m=round(hist.quantile(.9)/100, 2), percentil=int(round((hist < now).mean()*100)),
        anios=len(hist), cambio_14d_m=None if np.isnan(prev) else round((s[last]-prev)/100, 2), escala_nota=ESCALA_NO_COMPARABLE.get(code, '')))
    if code in ESCALA_NO_COMPARABLE:
        est[-1].update(mediana_historica_m=None, p10_m=None, p90_m=None, percentil=None, anios=None)
    # franja: solo días de hace más de un año (con s.index.year < last.year, al pasar a enero entraba la crecida en curso)
    h = s[s.index <= last - pd.DateOffset(years=1)]; clim = h.groupby(h.index.dayofyear).quantile([.1, .5, .9]).unstack()
    for t in pd.date_range(last - pd.Timedelta(days=149), last):
        k = min(t.dayofyear, 365)
        if k not in clim.index: continue
        q = clim.loc[k]; nc = code in ESCALA_NO_COMPARABLE
        ser.append(dict(codigo=code, estacion=name, fecha=t.strftime('%Y-%m-%d'),
                        nivel_m=None if np.isnan(s.get(t, np.nan)) else round(s[t]/100, 2),
                        p10_m=None if nc else round(q[.1]/100, 2), mediana_m=None if nc else round(q[.5]/100, 2), p90_m=None if nc else round(q[.9]/100, 2)))

def main():
    est.clear(); ser.clear()
    for fn, code, name, rio, zona, orden in INFO: stats(load(fn), name, code, rio, zona, orden)
    E, S = pd.DataFrame(est), pd.DataFrame(ser)
    E[['percentil', 'anios']] = E[['percentil', 'anios']].astype('Int64')
    # Corrientes: días rellenados con la reconstrucción (respaldo) -> la página los dibuja punteados
    fu = pd.read_csv(PAR / '68100000_Corrientes_extendida.csv', usecols=['fecha', 'fuente']).set_index('fecha').fuente
    rec = set(fu[fu.str.startswith('reconstruido')].index)
    S['reconstruido'] = [1 if (c == '68100000' and f in rec) else '' for c, f in zip(S.codigo, S.fecha)]
    E.to_csv(PROC / 'cuenca_estado.csv', index=False); S.to_csv(PROC / 'cuenca_series.csv', index=False)
    print(E[['estacion', 'ultimo_dato', 'nivel_hoy_m', 'percentil', 'anios', 'escala_nota']].to_string(index=False))
    return E


if __name__ == '__main__':
    main()
