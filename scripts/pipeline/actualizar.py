# actualizar.py — corre toda la cadena diaria y deja web/data/ al día.
# Uso: python -m pipeline.actualizar [--sin-descarga]
#
# Orden: descargar_dmh → descargar_ana → ina (Prefectura vía INA, 1 vez por día desde las 14:00, no bloquea)
#        → lumajava (fuente secundaria, 1 vez por día desde las 8:00, no bloquea; control cruzado)
#        → annp (planilla diaria de la ANNP, solo las nuevas, no bloquea; se guarda)
#        → dmh_pronosticos (boletines e informes de pronóstico de la DMH, 1 vez por día, no bloquea; uso interno)
#        → dmh_automaticas (última lectura de las estaciones automáticas de la DMH en cada corrida, no bloquea; solo se guarda) → corrientes → ev → prep → build_proy → cuenca → corto (observado de la proyección congelada)
#        → epoca (nivel contra la misma fecha de 1904–2026, sección Hoy; no bloquea: si falla, queda el archivo anterior)
#        → modelo.registrar (proyección del día si hay dato nuevo de Asunción + evaluación)
#        → estado (fechas y verificación de frases escritas a mano; imprime AVISO si alguna dejó de ser cierta)
#        → entradas (huella de los datos crudos en data/entradas/registro.jsonl, si cambiaron)
#        → modelo.candidato (modelo en paralelo, no bloquea; data/forecasts_candidato/, no va a la web) → copia a web/data/.
# Los pasos se importan recién al ejecutarse porque proy.py lee los datos al importarse.
# Archivos ESTÁTICOS (resultado de método; no se regeneran acá): backtest.csv, bandas_todas.csv, temporadas.csv, calibracion.csv,
# bt_v2.csv, bt_v3.csv, corto_indicadores.csv, corto_metricas.csv, corto_prueba.csv, terreno_asuncion.json,
# bt_v2_ana1.csv, corto_subidas_nuevas.csv (experimentos/correccion_ana/exportar_web.py), candidato_rangos.csv (experimentos/fase1/rangos_candidato.py).
import argparse
import importlib
import json
import shutil
import sys
import time

from pipeline.rutas import PROC, WEB, WEB_DATA

DESCARGAS = ['pipeline.descargar_dmh', 'pipeline.descargar_ana']
PASOS = ['pipeline.corrientes', 'pipeline.ev', 'pipeline.prep', 'pipeline.build_proy', 'pipeline.cuenca', 'pipeline.corto',
         'modelo.registrar', 'pipeline.estado', 'pipeline.entradas']


OPCIONALES = {'epoca.csv', 'epoca_hoy.json', 'lluvia_cuenca.json', 'ciudades.json', 'ciudades_proy.json', 'dmh_boletin.json'}   # salen de pasos no bloqueantes: si faltan, no frenan la copia


def copiar_web():
    cfg = json.load(open(WEB / 'datasets.json'))
    cambiados = []
    from pipeline.control_mapa import ARCH as TERRENO, verificar
    ctl = verificar()   # el terreno del mapa solo se publica si es el aprobado y da agua con el río alto
    if not ctl['ok']: print('mapa: AVISO no se publica el terreno nuevo, queda el anterior: ' + '; '.join(ctl['motivos']), file=sys.stderr)
    if not ctl.get('terrenos_web_ok', True): print('mapa: AVISO terrenos de la página: ' + '; '.join(ctl['terrenos_web_motivos']), file=sys.stderr)   # no frena: la cadena no los toca
    from pipeline.control_mapa import WEB_TERRENOS
    for f in sorted(set(cfg.values())):
        if f == TERRENO and not ctl['ok']: continue
        if f in WEB_TERRENOS: continue   # terrenos del mapa fijos en web/data (23/12/2026): no se generan ni copian; los vigila control_mapa
        src, dst = PROC / f, WEB_DATA / f
        if not src.exists():
            if f in OPCIONALES:   # de un paso no bloqueante: queda publicado el anterior
                print(f'web/data: AVISO falta {f} en data/processed (falló su paso); queda el publicado antes', file=sys.stderr); continue
            raise FileNotFoundError(f'datasets.json pide {f} y no está en data/processed')
        if not dst.exists() or src.read_bytes() != dst.read_bytes():
            shutil.copyfile(src, dst); cambiados.append(f)
    print('web/data: ' + (', '.join(cambiados) if cambiados else 'sin cambios'))
    return cambiados


def no_bloqueante(nombre, *mods):
    """Fuentes que bajan una vez por día (INA, Lumajava): si fallan, se informa y la cadena sigue igual."""
    t = time.time()
    try:
        for m in mods:
            importlib.import_module(m).main()
    except Exception as e:
        print(f'{nombre}: AVISO falló ({type(e).__name__}: {e}); la actualización sigue sin esa fuente')
    print(f'  [{nombre} {time.time() - t:.1f} s]')


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--sin-descarga', action='store_true', help='no descargar: recalcular con los datos que ya hay')
    a = ap.parse_args(argv)
    fallas = []
    if not a.sin_descarga:
        for nombre in DESCARGAS:
            r = importlib.import_module(nombre).main()
            fallas += r['fallas']
        no_bloqueante('ina', 'pipeline.descargar_ina')
        no_bloqueante('lumajava', 'pipeline.descargar_lumajava', 'pipeline.control_lumajava')
        no_bloqueante('dmh_automaticas', 'pipeline.descargar_dmh_automaticas')   # se guarda; no va al modelo ni a la web
        no_bloqueante('dmh_pronosticos', 'pipeline.descargar_dmh_pronosticos')   # 1 vez por día; no va a la web ni al modelo
        no_bloqueante('annp', 'pipeline.descargar_annp')   # planilla diaria de la ANNP (incluye Coímbra); se guarda, no se usa todavía
        no_bloqueante('lluvia', 'pipeline.lluvia')   # monitoreo (MERGE + CHIRPS3-GEFS); el modelo NO usa lluvia
    no_bloqueante('boletin_dmh', 'pipeline.boletin_dmh')   # boletín subestacional de la DMH: solo si pasa los controles; si no, queda el anterior
    no_bloqueante('epoca', 'pipeline.epoca')
    no_bloqueante('ciudades', 'pipeline.ciudades')   # Otras ciudades: si falla, queda el anterior y la cadena sigue   # "¿Es normal este nivel para la época del año?": si falla, queda el anterior y la cadena sigue
    for nombre in PASOS:
        t = time.time()
        mod = importlib.import_module(nombre)
        mod.main()
        print(f'  [{nombre} {time.time() - t:.1f} s]')
    no_bloqueante('ciudades_proy', 'modelo.ciudades_proy')   # proyección por ciudad (experimental): después de Asunción; si falla, no la toca
    no_bloqueante('candidato', 'modelo.candidato')   # modelo en paralelo: se guarda, no se publica; si falla, la cadena sigue
    copiar_web()
    if fallas:
        print('AVISO: estaciones sin descargar: ' + ', '.join(fallas), file=sys.stderr)


if __name__ == '__main__':
    sys.exit(main())
