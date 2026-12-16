# Proyección por ciudad (Concepción, Vallemí, Alberdi, Pilar) — regla fijada el 16/12/2026, ANTES de correr la prueba

**Ya hubo una prueba rápida previa** (anterior a esta regla, sin este diseño). Esta regla se escribe sabiéndolo y no se cambia
mirando los resultados. No hay "casi pasa". Nada de esto se publica sin OK de Alan; tampoco reemplaza nada de Asunción.

## Modelo
- LightGBM, un modelo por plazo (3, 7 y 15 días), mismos parámetros que el v2 de Asunción; predice el cambio de nivel de la ciudad.
- **Entradas:**
  - el nivel de la propia ciudad (mismas variables que el v2: nivel, cambios a 1–90 días, desvíos de medias, variabilidad,
    aceleración, época del año);
  - las estaciones de aguas arriba: las 9 de la ANA (Brasil), Fuerte Olimpo (DMH) y, según la ciudad, Vallemí y Concepción;
  - en **Alberdi y Pilar, también Asunción y Corrientes** (Paraná). Pilar suma Alberdi.
- **Atrasos:** cada estación entra con su atraso real (días entre su último dato y el de la ciudad, medido el 16/12/2026), el
  mismo al entrenar y al predecir. **Nunca vacías:**
  - una estación con más de 5 días de atraso o con variables vacías ese día se excluye, en el entrenamiento y en la predicción;
  - si queda alguna variable vacía, no se emite.
- **Datos:**
  - historia de la DMH más el dato diario;
  - fuera, los tramos dudosos: Concepción 1962 y Vallemí del 13/2 al 9/9/2011;
  - Bahía Negra no entra, por su cambio de escala desde 2021.

## Prueba
- Backtest por bloques de 5 años desde 1980 (Alberdi, desde 1995, porque su serie empieza en 1988). Cada bloque se entrena solo
  con fechas cuyo objetivo es anterior al bloque.
- **Corte de la regla:** al emitir, el río sobre el P90 de la ciudad (umbral de la DMH, informe del 1/12/2026) y subiendo más de
  0,5 m en 10 días.
- **Métrica:** error medio absoluto (MAE), modelo contra persistencia ("suponer que queda igual").
- **Intervalo:** del 95% de la diferencia MAE(modelo) − MAE(persistencia), por bootstrap de años (10.000 remuestreos, semilla
  fija).

## Se muestra un plazo de una ciudad solo si
- en ese corte el MAE del modelo es menor que el de la persistencia, **y**
- el intervalo del 95% por años de la diferencia no toca el cero (queda entero por debajo).
- Si no cumple, ese plazo no se muestra para esa ciudad.

## Rangos
- Cuantiles 5–95 (amplio) y 20–80 (central) de los errores fuera de muestra del backtest, por situación al emitir (subida:
  d10 > 0,5 m; resto).
- **Cobertura informada:** calibrados con los bloques anteriores a 2010 y medidos en 2010–2026. Se informa tal como salga.
