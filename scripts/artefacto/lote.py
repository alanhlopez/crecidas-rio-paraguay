# lote.py — arma las escrituras (ArtifactData batch) para actualizar el artefacto después de subir los archivos de datos.
# Uso: python -m artefacto.lote subidos.json versiones.json
#   subidos.json   {"datasets": {"<id>": "/_blob/<id>"}}  (resultado de subir cada archivo que cambió)
#   versiones.json {"datasets": {"<id>": n}, "files": {"<nombre>": n}}  (versiones leídas recién del artefacto)
# Escribe build/artefacto/lote/*.json (un documento por escritura) y build/artefacto/lote.json (la lista de writes).
import json
import sys
from datetime import datetime, timezone

from artefacto.construir import OUT


def main(subidos, versiones):
    sub = json.load(open(subidos)); ver = json.load(open(versiones)); man = json.load(open(OUT / 'manifiesto.json'))
    d = OUT / 'lote'; d.mkdir(exist_ok=True)
    ahora = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    writes = []
    for ds in man['datasets']:
        k = ds['dataset']
        if k not in sub['datasets']: continue
        doc = {'source': {'url': sub['datasets'][k]}, 'updated': {'at': ahora, 'by': 'Claude'}}
        if ds.get('schedule'): doc.update(schedule=ds['schedule'], staleAfterHours=ds['staleAfterHours'])
        if k in ver['datasets']:
            if ds.get('descripcion') and not ds.get('nuevo'): doc['description'] = ds['descripcion']
            w = dict(op='update', collection='datasets', doc_id=k, if_version=ver['datasets'][k])
        else:
            doc.update(title=ds['titulo'], description=ds['descripcion'], fixed=True,
                       source={'kind': 'file', 'url': sub['datasets'][k], 'name': ds['nombre'], 'format': ds['formato']})
            w = dict(op='set', collection='datasets', doc_id=k)
        p = d / f'ds_{k}.json'; json.dump(doc, open(p, 'w'), ensure_ascii=False); w['file_path'] = str(p); writes.append(w)
    for f in man['files']:
        if not f['cambio']: continue
        p = d / f'f_{f["nombre"]}.json'; json.dump({'text': (OUT / 'files' / f['nombre']).read_text()}, open(p, 'w'), ensure_ascii=False)
        w = dict(op='update', collection='files', doc_id=f['nombre'], file_path=str(p))
        if f['nombre'] in ver['files']: w['if_version'] = ver['files'][f['nombre']]
        else: w['op'] = 'set'
        writes.append(w)
    json.dump(writes, open(OUT / 'lote.json', 'w'), ensure_ascii=False, indent=1)
    print(f'artefacto: {len(writes)} escrituras en {OUT / "lote.json"}')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
