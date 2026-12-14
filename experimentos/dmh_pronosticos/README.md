# Pronósticos de la DMH vs nuestra proyección vs lo observado (interno, desde el 14/12/2026)

No se muestra en la web. `pipeline/descargar_dmh_pronosticos.py` revisa Publicaciones de la DMH una vez por día y guarda
los PDF nuevos y su tabla en `data/raw/dmh_pronosticos/` (columna `revisado` vacía hasta revisarla a mano). `comparar.py`
cruza Asunción con nuestras emisiones ORIGINALES del mismo día y con lo observado → `comparacion_asuncion.csv`.

- **Boletín hidrológico semanal** (lunes): nivel a +7 y +14 días, "rango de incertidumbre ±20 cm", para Bahía Negra,
  Concepción, Asunción, Alberdi y Pilar. Archivados en Publicaciones solo los últimos (23/11, 30/11, 7/12 al 14/12/2026).
- **Informe de monitoreo y perspectivas hidrológicas** (ocasional): +7 días con rango y umbrales P85/P90/P95/P99. Es un
  "modelo estadístico de persistencia" sin pronóstico de lluvia (nota técnica del propio informe).
  Ojo: en el del 1/12, la tabla dice "Nivel actual (30/11/2026)" pero para Asunción trae 3,96 m, que es el dato del 1/12
  (el 30/11 fue 3,76 m, como dice el texto del mismo informe). `datos_al` queda como dice la tabla.

Al 14/12/2026 (Asunción): la DMH se quedó corta en las 5 comparaciones con dato observado: −1,51 y −3,23 m (boletín del
23/11, antes de la subida), −0,77 y −1,73 m (30/11), −0,79 m (informe 1/12, +8 días), −1,03 m (7/12, +7 días). Todavía no
hay emisiones nuestras del mismo día (el registro diario empezó el 10/12; los boletines salen los lunes): la primera
comparación pareja será con el boletín del 14/12.
