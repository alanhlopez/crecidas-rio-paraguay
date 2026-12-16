# Lluvia: diagnóstico de fuentes (15/12/2026, nada integrado)

Antecedente: con CHIRPS observada (preliminar) el v2 no mejoró (experimentos/lluvia/README.md, 2 pruebas). Lo nuevo acá es el
**pronóstico** de lluvia, que no se probó.

| Fuente | Acceso | Actualización observada | Historia | Notas |
|---|---|---|---|---|
| CHIRPS3-GEFS (CHC, UCSB) | HTTP libre, GeoTIFF 0,05°: `data.chc.ucsb.edu/products/CHIRPS-GEFS/v3/` (10_day; daily/AAAA/MM/DD con 16 días) | emisión del día ~09:20 UTC (la del 15/12, 17:50) | pronósticos archivados 2001–2019 y 2021–hoy (2020 excluido); 2001–2019 son reforecasts GEFSv12 | GeoTIFF global de 61 MB sin tiles; la lectura parcial remota funciona (80×80 celdas en 5 s) |
| MERGE (CPTEC/INPE) | HTTP libre, GRIB2 0,1°: `ftp.cptec.inpe.br/modelos/tempo/MERGE/GPM/DAILY/AAAA/MM/` | provisorio durante el día D; definitivo ~02:25–02:39 UTC de D+1 (se usa solo el definitivo) | 1998–hoy | IMERG + pluviómetros; trae NEST (estaciones por celda): revisar cuántas hay en Paraguay. Día D = 13 UTC de D-1 a 12 UTC de D (ver Licencias) |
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

## Licencias (16/12/2026)
- **MERGE (CPTEC/INPE): se usa CC BY-SA 4.0.** Las dos fuentes oficiales del INPE no coinciden:
  - Registro del catálogo del INPE que cubre el producto diario: CC BY-SA 4.0 (Atribuição-CompartilhaIgual).
    https://data.inpe.br/geonetwork/srv/api/records/4422e3a1-67a3-41aa-8715-2d962eb8ae0d
  - Catálogo STAC del BDC/INPE, colección `prec_merge_daily-1`: CC BY 4.0.
    https://data.inpe.br/bdc/stac/v1/collections/prec_merge_daily-1
  - Se queda la más restrictiva (BY-SA): lo derivado de MERGE (`data/lluvia/merge_diaria.csv`) se comparte con la misma licencia.
  - La página STAC también documenta la ventana diaria: el día D acumula de 13 UTC de D-1 a 12 UTC de D.
  - Cita: Rozante, J. R., Moreira, D. S., Gonçalves, L. G. G. y Vila, D. A. (2010), Weather and Forecasting 25(3): 885–894,
    doi:10.1175/2010WAF2222325.1.
- **CHIRPS3-GEFS (CHC, UCSB): CC BY 4.0.** Cita: doi:10.15780/G2PH2M y Harrison et al. (2022), Scientific Data 9: 375.
