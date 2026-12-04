# Monza 2024 · Comparación de estrategias

Se dirige a Carlos Sainz, cuarto en la carrera oficial. El plan A programa duros al final de V15. El B programa duros en V16 y V38. Ambos pueden responder a la lluvia. Cada par comparte los sorteos de sus 20 coches. NC vale 21 al puntuar la estrategia. Los puestos de la carrera real proceden de la conciliación 4A.

| Superficie inicial | Plan | Victorias | Mejora frente a P4 | Puesto medio |
|---|---|---:|---:|---:|
| seco | A | 0.0% | 6.2% | 6.14 |
| seco | B | 0.0% | 0.0% | 6.58 |
| variable | A | 20.3% | 25.0% | 6.20 |
| variable | B | 14.1% | 21.9% | 7.88 |

## Resultados emparejados

64 futuros por escenario, desde la salida. Los intervalos expresan el error de muestreo con parámetros fijos.

- Seco. A ganó 28 pares, B ganó 1 y hubo 35 empates. Diferencia media A − B de -0.44 puestos (intervalo Monte Carlo aproximado del 95 % de -0.59 a -0.28).
- Variable. A ganó 31 pares, B ganó 12 y hubo 21 empates. Diferencia media A − B de -1.67 puestos (intervalo Monte Carlo aproximado del 95 % de -2.63 a -0.71).

## Errores y validación

En tandas completas reservadas, el error absoluto medio de ritmo fue de 0.0962, 0.1636 y 0.1610 s por sector, y 0.3354 s por vuelta. La referencia por compuesto obtuvo 0.9692 s por vuelta.

Tráfico. En V2–39 hubo 21 alcances próximos previstos en la muestra de ajuste. En V40–53 se reservaron 14 y se observaron 4 inversiones, frente a 7.59 esperadas. Brier 0.2214. La muestra es pequeña y el modelo sobreestima los pases en reserva.

Tras un alcance sin inversión, la mediana de brecha en reserva fue 256 ms. El margen de seguimiento del ajuste es 544 ms. Con el calendario real de paradas, las sanciones de 4A, el retiro histórico y semilla 2024, la corrida de control da un error absoluto medio de brecha de 3.982 s entre los 13 coches con brechas y distancias comparables. En V40–53 se observaron 11 inversiones en pista y 5 en sectores de pits. El control produjo 16 y 7, respectivamente. El CSV adjunto conserva los 20 puestos y distancias.

Fiabilidad. Se mantuvieron fijas las estimaciones de las rondas 1–15. El número esperado usa la exposición observada de cada inscripción posterior multiplicada por su tasa previa. Los DNS aportan cero. Se omite la exposición desconocida en los DSQ sin vueltas publicadas. F1DB codifica el retiro de Tsunoda en Italia como sobrecalentamiento.

| GP reservado | Averías observadas | Esperadas | Exposiciones ausentes |
|---|---:|---:|---:|
| 16-italy | 1 | 0.552 | 0 |
| 17-azerbaijan | 1 | 0.535 | 0 |
| 18-singapore | 1 | 0.645 | 0 |
| 19-united-states | 0 | 0.540 | 0 |
| 20-mexico | 1 | 0.723 | 0 |
| 21-sao-paulo | 0 | 0.689 | 1 |
| 22-las-vegas | 2 | 0.482 | 0 |
| 23-qatar | 1 | 0.538 | 0 |
| 24-abu-dhabi | 2 | 0.562 | 0 |
| Total | 9 | 5.267 | 1 |

Los sectores de Monza se calibraron en seco. El efecto del agua, la frecuencia y gravedad de incidentes, los tiempos de servicio, los recargos de tráfico y el horizonte de estrategia son supuestos de escenario. Las tasas proceden de nueve averías previas y subestiman el total posterior. Las frecuencias de victoria y mejora son resultados del simulador con estas hipótesis.

Desde la raíz, ejecutar `python -m backend.pitwall.entrega_monza`. Los JSON contienen los parámetros, los resultados por piloto y las semillas futuras. Los archivos Turtle guardan la información disponible en V15 del plan A.

[Resultados oficiales de Monza](https://www.formula1.com/en/results/2024/races/1244/italy/race-result) · [F1DB, revisión de los datos](https://github.com/f1db/f1db/tree/39e0fdecb216a5104e3ebaa58ad51acb57509784/src/data/seasons/2024/races)
