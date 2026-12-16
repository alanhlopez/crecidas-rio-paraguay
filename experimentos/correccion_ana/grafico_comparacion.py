"""Gráfico: proyección diaria publicada (con las 9 estaciones de la ANA vacías) contra la recalculada con el arreglo, para
cada emisión del 10 al 15/12/2026, con el nivel observado. Solo para revisión interna (PNG en experimentos/capturas/aviso/).
Uso: python experimentos/correccion_ana/grafico_comparacion.py SALIDA_ESCRITORIO.png SALIDA_CELULAR.png
"""
import json, sys
from pathlib import Path
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt, matplotlib.dates as mdates, pandas as pd
ROOT = Path(__file__).resolve().parents[2]
obs = pd.read_csv(ROOT / 'data/raw/asuncion/nivel_rio_asuncion_1904_2026.csv', parse_dates=['fecha']).set_index('fecha').nivel_m
obs = obs[obs.index >= '2026-11-15']
fechas = ['2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-14', '2026-12-15']
def cargar(carpeta, f):
    d = json.load(open(ROOT / carpeta / f'{f}.json')); P = pd.DataFrame(d['proyeccion']); P['fecha'] = pd.to_datetime(P.fecha)
    t0 = pd.Timestamp(d['datos_hasta']); n0 = d['nivel_al_emitir_m']
    return pd.concat([pd.DataFrame([dict(fecha=t0, prediccion=n0, p05=n0, p95=n0)]), P[P.dia <= 30]])
def dibujar(salida, ancho, alto, ncols):
    nf = -(-len(fechas) // ncols)
    fig, axs = plt.subplots(nf, ncols, figsize=(ancho, alto), sharey=True, squeeze=False)
    for ax, f in zip(axs.flat, fechas):
        pub, rec = cargar('data/forecasts', f), cargar('data/forecasts_recalculadas', f)
        ax.plot(obs.index, obs.values, color='#c2410c', lw=2, label='Nivel registrado (DMH)')
        ax.fill_between(pub.fecha, pub.p05, pub.p95, color='#9ca3af', alpha=.25)
        ax.plot(pub.fecha, pub.prediccion, color='#6b7280', lw=1.8, ls='--', label='Publicada (sin estaciones de Brasil)')
        ax.fill_between(rec.fecha, rec.p05, rec.p95, color='#2f6fb0', alpha=.2)
        ax.plot(rec.fecha, rec.prediccion, color='#2f6fb0', lw=2, label='Recalculada (con estaciones de Brasil)')
        for d, c in [(pub, '#6b7280'), (rec, '#2f6fb0')]:
            r7 = d[d.fecha == pd.Timestamp(f) + pd.Timedelta(days=7)]
            if len(r7): ax.annotate(f"{r7.prediccion.iloc[0]:.2f}".replace('.', ','), (r7.fecha.iloc[0], r7.prediccion.iloc[0]), xytext=(4, 0), textcoords='offset points', color=c, fontsize=8, va='center')
        ax.axhline(8, color='#999', ls=':', lw=1); ax.axvline(pd.Timestamp(f), color='#555', ls=':', lw=1)
        ax.set_title(f'Emitida con datos al {pd.Timestamp(f):%d/%m}', fontsize=10); ax.grid(alpha=.3)
        ax.xaxis.set_major_formatter(mdates.DateFormatter('%d/%m')); ax.tick_params(labelsize=8)
    axs.flat[0].legend(fontsize=7, loc='upper left'); fig.supylabel('Nivel en Asunción (m)')
    fig.suptitle('Proyección diaria a 30 días: publicada vs recalculada' + ('\n' if ncols == 1 else ' ') + '(rango 5–95%; números: valor a 7 días)', fontsize=11 if ncols > 1 else 9)
    fig.tight_layout(); fig.savefig(salida, dpi=130); plt.close(fig)
dibujar(sys.argv[1], 14, 8, 3); dibujar(sys.argv[2], 4.2, 16, 1)
