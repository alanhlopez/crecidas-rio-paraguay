# marcar.py — después de subir al artefacto, registra qué se subió (sha256 y URL /_blob) en data/artefacto_sync.json,
# para que la próxima sincronización suba solo lo que cambió.
# Uso: python -m artefacto.marcar subidos.json   con {"datasets": {"<id>": "/_blob/<id>"}, "files": ["index.html", ...]}
import json
import sys

from artefacto.construir import ESTADO_SYNC, OUT


def main(path):
    sub = json.load(open(path)); man = json.load(open(OUT / 'manifiesto.json'))
    st = json.load(open(ESTADO_SYNC)) if ESTADO_SYNC.exists() else {'datasets': {}, 'files': {}}
    by = {d['dataset']: d for d in man['datasets']}
    for k, url in sub.get('datasets', {}).items():
        st['datasets'][k] = {'sha256': by[k]['sha256'], 'url': url}
    fb = {f['nombre']: f for f in man['files']}
    for n in sub.get('files', []):
        st['files'][n] = {'sha256': fb[n]['sha256']}
    json.dump(st, open(ESTADO_SYNC, 'w'), ensure_ascii=False, indent=1, sort_keys=True)
    print(f"artefacto: registrados {len(sub.get('datasets', {}))} datos y {len(sub.get('files', []))} archivos de página")


if __name__ == '__main__':
    main(sys.argv[1])
