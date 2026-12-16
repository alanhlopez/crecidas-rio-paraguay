# Historia de niveles de la DMH (estaciones convencionales)

- **Fuente:** Dirección de Meteorología e Hidrología (DMH-DINAC), niveles de la ANNP y la Armada Nacional publicados en
  https://www.meteorologia.gov.py/nivel-rio/vermas_convencional.php?code=CÓDIGO (una página por cada tramo de fechas).
- **Bajada:** con `experimentos/dmh_historia/bajar_historia.py`, de noche y con pausas, del 13 al 15/12/2026. Una fila por
  lectura publicada: `pagina, fecha, texto (tal como lo muestra la DMH), nivel_m`.
- **Archivos en el repo:** Concepción (2000086134, desde 1909), Vallemí (2000086088, desde 1971), Pilar (2000086255, desde
  1932) y Fuerte Olimpo (2000086010, desde 1970). Los usan `scripts/pipeline/ciudades.py` (sección "Otras ciudades") y
  `scripts/modelo/ciudades_proy.py` (Fuerte Olimpo, como estación de aguas arriba).
- **Tramos dudosos** (no entran en la base de comparación de la página):
  - Concepción 1962: difiere ~1,67 m todo el año de la planilla FONPLATA (1996).
  - Vallemí del 13/2 al 9/9/2011: queda hasta 1,8 m por debajo de la ANA mientras las estaciones vecinas suben (control del 16/12/2026).
  - Fuerte Olimpo del 9/2 al 9/9/2011: lo mismo, hasta 2,3 m por debajo de la ANA.
- Cita: "niveles de ANNP y Armada Nacional, publicados por la DMH".
