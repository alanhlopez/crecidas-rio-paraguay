# Lluvia: diagnóstico de fuentes (15/12/2026, nada integrado)

Antecedente: con CHIRPS observada (preliminar) el v2 no mejoró (experimentos/lluvia/README.md, 2 pruebas). Lo nuevo acá es el
**pronóstico** de lluvia, que no se probó.

| Fuente | Acceso | Actualización observada | Historia | Notas |
|---|---|---|---|---|
| CHIRPS3-GEFS (CHC, UCSB) | HTTP libre, GeoTIFF 0,05°: `data.chc.ucsb.edu/products/CHIRPS-GEFS/v3/` (10_day; daily/AAAA/MM/DD con 16 días) | emisión del día ~09:20 UTC (la del 15/12, 17:50) | pronósticos archivados 2001–2019 y 2021–hoy (2020 excluido); 2001–2019 son reforecasts GEFSv12 | GeoTIFF global de 61 MB sin tiles; la lectura parcial remota funciona (80×80 celdas en 5 s) |
| MERGE (CPTEC/INPE) | HTTP libre, GRIB2 0,1°: `ftp.cptec.inpe.br/modelos/tempo/MERGE/GPM/DAILY/AAAA/MM/` | día D sale ~02:30 UTC de D+1 (el 15/12 salió 16:19 UTC del mismo día) | 1998–hoy | IMERG Early + pluviómetros; trae NEST (estaciones por celda): revisar cuántas hay en Paraguay. Rotulado 12Z: convención del acumulado a confirmar |
| IMERG Late V07 (NASA) | GES DISC, cuenta Earthdata (gratis; la crea el usuario) | latencia nominal ~14 h según NASA (no medida) | 2000–hoy | — |
| DMH, estaciones automáticas | JSON público `meteorologia.gov.py/precipitacion-automatica/data.php?fecha=AAAA-MM-DD` | durante el día | responde fechas pasadas (probadas 2023-01-10 y 2025-12-15) | 23–65 estaciones por día: parece listar solo las que registraron lluvia, así que un faltante no distingue 0 mm de estación caída. Sin coordenadas (solo departamento). La DMH aclara que es "orientativa, no documentación oficial" |

## Propuesta (no ejecutada)
- Cuenca incremental Porto Murtinho → Asunción: HydroBASINS nivel 8, todo lo aguas arriba de Asunción menos lo aguas arriba de
  Porto Murtinho (Apa, Aquidabán, Ypané, Jejuí, Chaco que drena al Paraguay; sin Pilcomayo). Promedio ponderado por fracción de
  celda y cos(lat), como `medias_zonas.py`.
- Acumulado 7 y 14 días: MERGE (menor latencia, con pluviómetros); CHIRPS v2 como respaldo e historia 1981+. Percentil contra
  la misma ventana 1991–2020 de la misma fuente (no mezclar).
- Pronóstico 10 días: CHIRPS3-GEFS `10_day` del día, mismo promedio por cuenca, contra CHIRPS3 1991–2020 de esas fechas.
- Prueba en el modelo (si se pide): regla fijada antes; solo 2001–2019 y 2021–2026, con el pronóstico archivado de cada emisión.
