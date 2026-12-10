# Prompt para Claude Code

Copiá todo lo que está debajo de la línea y pegalo en Claude Code, abierto en esta carpeta
(`cd ~/Documents/scripts/gobierno/crecidas-rio-paraguay && claude`).

---

Estás en `~/Documents/scripts/gobierno/crecidas-rio-paraguay`, un proyecto que migro desde un dashboard de Claude.ai. Es un dashboard público de las crecidas del río Paraguay en Asunción (ya compartido en X), hecho con datos de la DMH de Paraguay y la ANA de Brasil. Leé primero `README.md`, `docs/` y por encima `scripts/` y `web/`. Hablame en español y no seas complaciente: si algo de lo que pido es mala idea o no funciona, decímelo.

## Objetivo

Que el dashboard se actualice solo todos los días y quede publicado en un link estable, sin depender de Claude.ai, y que la proyección experimental se pueda evaluar contra la realidad día a día.

## Estado actual (no lo rompas)

- `web/` es una página estática que ya funciona (`cd web && python3 -m http.server`). Usa d3 v7 y `dash-shim.js`, un reemplazo mínimo de la API del dashboard de Claude (`dash.data`, `dash.draw`, `dash.calc`, `dash.colors`). Los datos que lee están en `web/data/` según `web/datasets.json`. No reescribas los gráficos salvo que haga falta; si cambiás el formato de un archivo, ajustá el código que lo lee.
- Datos al 9/12/2026. Asunción marcó 5,73 m ese día.
- La proyección experimental (LightGBM, `scripts/modelo/proy_corto_v2.py`) se emitió el 8/12/2026 con datos hasta ese día y está CONGELADA en `data/processed/corto_proyeccion.json`: cada día nuevo solo se completa el campo `observado` de esa fecha, y el gráfico dibuja el real encima de la proyección. El 9/12 proyectaba 5,65 m (rango central 5,62–5,68) y el real fue 5,73.
- Decisiones ya tomadas, con su prueba en `scripts/notebook/log.md` y `data/processed/bt_v2.csv`/`bt_v3.csv`:
  - Modelo elegido: LightGBM directo por horizonte (1–30 días), con Asunción + 9 estaciones ANA aguas arriba. ONI (El Niño) y los niveles aguas abajo (Pilar, Corrientes) se probaron y NO mejoran el error: no los agregues sin repetir el backtest.
  - Bandas de incertidumbre: cuantiles 5–95 y 20–80 de los errores fuera de muestra en subidas rápidas (d10 > 1 m).
  - Umbrales: 4,5 m alerta amarilla, 5,5 m nivel crítico, 8 m evacuación. No uses colores de alerta para 5,5 m (las fuentes no coinciden).
  - Años de El Niño: Trenberth 1997 / CPTEC hasta 2015-16 y NOAA después (ver `scripts/pipeline/enso.py`).
  - Corrientes (ANA 68100000) termina en mayo de 2024; desde ahí se reconstruye con Itá Corá (día anterior) + Humaitá (`scripts/pipeline/corrientes.py`, error ~15 cm). Encarnación queda afuera (es el embalse de Yacyretá).
- Trampas conocidas:
  - `prep.py` reescribe `crecidas.csv` y `trayectorias.csv` SIN las columnas `estado`/`el_nino` (crecidas) y `el_nino` (trayectorias), que la página necesita. Hoy se agregan a mano después. Arreglalo en el script.
  - `ev.py` detecta un evento el 1904-01-01 que no se usa (no tiene `estado`): excluilo.
  - Los scripts de `scripts/pipeline/` se escribieron para correr en una carpeta plana con los CSV al lado (`nivel_rio_asuncion_1904_2026.csv`, `eventos.csv`...). Adaptalos a la estructura `data/raw` / `data/processed`.

## Tareas, en este orden (mostrame un plan breve antes de empezar y frená en cada punto marcado con ⏸)

1. **Ordenar el proyecto.** `git init`, `.gitignore`, entorno con `uv` o `venv` y `requirements.txt` (pandas, numpy, scikit-learn, lightgbm, requests). Adaptar las rutas de los scripts. Un comando que corra toda la cadena: `python -m pipeline.actualizar` (o similar), y que deje `web/data/` al día. Verificá que con los datos actuales reproduce los mismos archivos de `data/processed/` (comparalos).
2. **Descarga DMH** (`descargar_dmh.py`). Páginas `https://www.meteorologia.gov.py/nivel-rio/vermas_convencional.php?code=<código>&page=<n>`, 15 filas por página, la más reciente primero. Cada fila: `<span>DD-MM-AAAA</span></td><td ...><span>N.NNm`. Descarga incremental: leer páginas hasta llegar a fechas que ya tenemos. Códigos: Asunción 2000086218, Bahía Negra 2000086033, Fuerte Olimpo 2000086010, Vallemí 2000086088, Concepción 2000086134, Pilar 2000086255, Alberdi 2000086254, Humaitá 2000086252, Ayolas 2000086261, Itá Corá 2000086288, Paso de Patria 2000086258. La DMH publica a horarios irregulares (a veces de noche) y a veces corrige días anteriores: tolerá días sin dato nuevo y sobrescribí los últimos ~7 días con lo que publique. ⏸ Probá primero si la DMH responde desde tu entorno y decime qué pasa.
3. **Descarga ANA** (`descargar_ana.py`) para Barra do Bugres 66010000, Cáceres 66070004, Porto Conceição 66120000, São Jerônimo 66600000, Ladário 66825000, Coxim 66870000, Miranda 66910000, Porto Esperança 66960008, Porto Murtinho 67100000, desde `https://telemetriaws1.ana.gov.br/ServiceANA.asmx` (DadosHidrometeorologicos para lo reciente, promedio diario). Columna `fuente` igual que en los CSV actuales.
4. **Registro de proyecciones.** Cada día, además de completar la proyección congelada del 8/12, correr el modelo v2 con los datos del día y guardar la proyección en `data/forecasts/AAAA-MM-DD.json` (sin sobrescribir las anteriores). Agregar a la página una sección chica que muestre, para cada fecha ya pasada, lo que se había proyectado a 3/7/15 días vs el real, y el error medio acumulado. Esa es la prueba real del modelo; no ajustes el modelo mirando estos resultados sin decírmelo.
5. **Automatización.** ⏸ Antes de elegir, decime si la DMH y la ANA responden desde GitHub Actions (probalo con un workflow manual). Si responden: workflow diario con cron (dos corridas, ~10:00 y ~22:00 de Paraguay, UTC−3) que corre la cadena y hace commit de los datos solo si cambiaron. Si la DMH bloquea a GitHub: proponeme un `launchd` en mi Mac (macOS, Apple Silicon) que corra la cadena y haga push.
6. **Publicación.** ⏸ Proponeme Vercel o GitHub Pages para servir `web/` con link estable. El dashboard viejo de Claude.ai queda como está; voy a cambiar el link del hilo cuando este funcione. Vendorizá d3 (copia local) en vez del CDN.
7. **Cuidado con el texto que depende de los datos.** Hay frases en `web/index.html` escritas a mano que pueden quedar viejas: la fecha de "Dashboard actualizado el…", "Concepción … por encima de todos los años con registro", "pasó la alerta amarilla … el 3 de diciembre", el día de emisión "8/12" de la proyección congelada. Generalas desde los datos o hacé que la cadena me avise cuando dejan de ser ciertas.

## Reglas

- No inventes datos, umbrales ni probabilidades. Si falta un dato, mostralo como faltante.
- Todo lo que sea modelo queda rotulado como experimental y "no es pronóstico oficial".
- Si cambiás un método (análogos, modelo, bandas), primero corré el backtest y mostrame el antes/después.
- No publiques nada ni hagas push a un remoto sin preguntarme.
