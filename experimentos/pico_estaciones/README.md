# Pico de temporada con estaciones de aguas arriba (13/12/2026)

**Resultado: ninguna estación mejora la probabilidad de superar 6 m o 7 m entre diciembre y julio.** Las ocho combinaciones
empeoran el Brier del modelo base (El Niño + nivel de Asunción al 9/12) entre 1,4% y 5,4%. En 4 de 8 el intervalo de la
diferencia queda entero del lado "peor"; en las otras 4 incluye el cero. Ya se había corrido fuera del repo; esta es la
repetición documentada, dejando afuera una temporada por vez.

| Estación (nivel al 5–8/12) | Temporadas | Umbral | Superaron | Brier base | Con la estación | Cambio | IC 95% (estación − base) |
|---|---|---|---|---|---|---|---|
| Ladário (Pantanal) | 122 (1904–) | 6 m | 28 | 0,1526 | 0,1552 | 1,7% peor | [−0,0018; +0,0077] |
| Ladário | 122 | 7 m | 14 | 0,0842 | 0,0877 | 4,2% peor | [−0,0061; +0,0152] |
| Cáceres (cabecera norte) | 60 (1966–) | 6 m | 14 | 0,1582 | 0,1637 | 3,5% peor | [+0,0026; +0,0094] |
| Cáceres | 60 | 7 m | 9 | 0,1075 | 0,1133 | 5,4% peor | [−0,0010; +0,0158] |
| Miranda (afluentes del sur) | 59 (1965–) | 6 m | 14 | 0,1516 | 0,1538 | 1,4% peor | [−0,0054; +0,0097] |
| Miranda | 59 | 7 m | 9 | 0,1025 | 0,1053 | 2,8% peor | [+0,0014; +0,0046] |
| Porto Murtinho | 86 (1939–) | 6 m | 20 | 0,1720 | 0,1757 | 2,2% peor | [+0,0019; +0,0061] |
| Porto Murtinho | 86 | 7 m | 9 | 0,0773 | 0,0810 | 4,8% peor | [−0,0033; +0,0139] |

Con 9 a 28 temporadas sobre el umbral la muestra es chica: alcanza para decir que no hay señal visible, no para decir que
las estaciones no sirvan. El nivel de Asunción al 9/12 ya resume buena parte de lo que traen.

Bahía Negra y Fuerte Olimpo no se usaron porque sus series tienen un cambio de escala (`experimentos/cuenca_escalas/`).

```
PYTHONPATH=scripts .venv/bin/python experimentos/pico_estaciones/pico_estaciones.py experimentos/pico_estaciones/resultados
```
