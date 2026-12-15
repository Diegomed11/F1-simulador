# PitWall · Simulador de estrategia de Fórmula 1

Proyecto de **Simulación Básica** de [Diegomed11](https://github.com/Diegomed11). La meta es dirigir a un piloto o equipo en una simulación del GP de Italia 2024 y medir cómo cambian sus posibilidades de ganar o mejorar su puesto real al decidir cuándo parar y qué compuesto montar.

## Relevo vigente entre PCs

| Dato | Estado al 15 de diciembre de 2026 |
|---|---|
| Etapa | Hitos 1–6 implementados. La carrera, Estrategias y Circuito muestran únicamente la maqueta de Blender en la vista aérea. La cámara de pista conserva el terreno fotográfico. El motor y los datos de carrera se mantienen. |
| Abrir la entrega | [Dirigir el GP](http://127.0.0.1:3000/) · [Maqueta en carrera](assets/vistas/directo-monza.png) · [Acercamiento a boxes](assets/vistas/boxes-aereos.png) · [Comparador](http://127.0.0.1:3000/monza/estrategias) · [Informe académico](ejemplos/entrega_monza/informe.md) · [Tomas de Blender](assets/vistas/monza-blender.mp4) · [Escena animada editable](assets/blender/carrera_monza.blend). |
| Vista y controles | Rueda o pinza para acercar hasta 80×, arrastre para desplazar y botón derecho para orbitar. El menú permite ir a una curva, al puente o a boxes, y seguir a un piloto. La clasificación queda a la izquierda y Dirección de Carrera a la derecha. |
| Archivos del bloque | [Maqueta y vista inicial](web/app/monza/maqueta.ts) · [Encuadre y controles](web/app/monza/explorar-monza.ts) · [Carrera](web/app/monza/repeticion.tsx) · [Circuito](web/app/monza/circuito.tsx) · [Alternativa 2D](web/app/monza/mapa-ligero.ts) · [Exportación](web/scripts/extraer-maqueta.mts). |
| Pruebas del 15 de diciembre | Desde la raíz pasaron las 41 pruebas de <code>.\.venv\Scripts\python.exe -m unittest discover -s backend/tests</code>, la compilación <code>npm.cmd --prefix web run build</code> y las 22 pruebas de <code>npm.cmd --prefix web run test:e2e</code>. Se comprobó la maqueta en escritorio y móvil, la carga lenta, la pérdida de WebGL y la transición a las cámaras de pista. |
| Primer paso en la otra PC | Sincronizar main con los pasos de «Cómo cambiar de PC». Seguir «Arrancar el muro de boxes» y abrir la portada en una pestaña nueva. Comparar **Todo Monza** con la [captura](assets/vistas/parque-monza.png), acercar a **Recta y boxes** y volver al circuito completo. Los modelos y las vistas previas ya están en el repositorio. |
| Pendientes | La vista aérea está terminada, sin bloqueos. El [vídeo web del 4 de diciembre](assets/vistas/monza-en-directo.mp4) conserva la vista anterior. Si se actualiza la presentación, repetir la grabación con el guion de «Reproducir los vídeos». Para consultar Estrategias durante una carrera, abrir otra pestaña. Recargar o salir de la carrera borra el progreso en directo. |
| Verificaciones anteriores | Las corridas largas, las mediciones de rendimiento y las verificaciones de Blender de las filas siguientes corresponden al 4 de diciembre, antes del cambio de vista. |
| Prueba de carrera | Semilla 42 con Leclerc. La lluvia llega al abrir la V2 a los 88.179 s. En una ejecución a velocidad real se dio la orden de intermedios en esa vuelta y el muro mantuvo los veinte coches hasta la bandera a cuadros tras 77 min 07 s de reloj de pared. En el ejemplo reproducible de la API, ordenar a los 89.179 s conserva los cruces previos y mejora el tiempo simulado de Leclerc de 4 581.098 a 4 553.764 s. |
| Carrera seca a 1× | Semilla 14, Ferrari. Sainz siguió en pista en V15 y montó duros en V21. Ganó 2.828 s respecto a su estrategia de partida y terminó P4, su puesto real de 2024. Leclerc terminó P3. Se registraron el choque de Tsunoda en V9 y el abandono de Hamilton por fallo de la unidad de potencia a los 19:05.578. El navegador llegó a meta tras 76 min 13 s de reloj de pared, sin errores de consola. |
| Comprobación adicional | En una tercera ejecución a 1×, semilla 15, el aviso de Pérez y el de Verstappen enfocaron al coche implicado. La lluvia llegó a los 8:45.382, Leclerc recibió la orden de intermedios y la cámara siguió el fallo de motor de Russell. La ejecución se cerró en V38 al publicar la entrega. |
| Pruebas y recursos | Pasaron 41 pruebas de Python y 21 de Playwright. Cubren sectores y abandono, órdenes en marcha, arranque mientras se descargan los modelos, zoom táctil, clasificación en meta y continuidad al perder WebGL. Se regeneraron los seis archivos de la entrega académica y coincidieron con las referencias. Blender abre la carrera de 109 239 fotogramas a 24 fps con seis cámaras, veinte coches, diez boxes y 24 imágenes empaquetadas. |
| Rendimiento y clon limpio | En Chromium, 1180 × 820 y 100 fotogramas en marcha, la RTX 3060 registró 16.7 ms de mediana y percentil 90 tanto en la vista completa como en persecución. Con SwiftShader, el mapa registró 16.7/33.4 ms y la persecución 50.0/66.7 ms (mediana/percentil 90). Un clon independiente de GitHub instaló las dependencias, pasó las 41 pruebas del motor y compiló la web en producción. |
| Límites de validación | Nueve averías observadas frente a 5.267 esperadas en las rondas 16–24. En los 14 alcances próximos reservados se observaron cuatro inversiones frente a 7.59 esperadas. La probabilidad de un escenario variable, la pérdida de ritmo en mojado y la duración del servicio son supuestos. La ortofoto y las trayectorias son de 2024. Las alturas, los coches y el mobiliario son aproximaciones visuales. |

**Para retomar en una sesión nueva**, abre la carpeta del repositorio y escribe «Retoma PitWall desde el relevo del README». El historial de Git permite consultar relevos anteriores.

## Reconstrucción oficial de las vueltas (4A)

Desde la raíz, con `uv` y acceso a internet, ejecutar `uv run --script backend/pitwall/datos/consolidar_monza_2024.py`. El importador descarga los datos de carrera de OpenF1 (9590), las tablas de Formula 1 y dos documentos FIA. Los CSV publicados se pueden usar sin conexión.

El archivo de vueltas contiene 1 008 pasos por meta y la vuelta 8 incompleta de Tsunoda, con reloj vacío. Conserva los tiempos y sectores originales de OpenF1. Para el reloj deportivo usa la primera vuelta de cada piloto publicada en el *Race History Chart* y las duraciones OpenF1 desde la vuelta 2. Por eso en la primera vuelta la suma de sectores OpenF1 puede diferir de `vuelta_reloj_s`. El acumulado se obtiene sumando las vueltas con aritmética decimal. El tiempo oficial final sólo interviene en la comprobación. [Historial FIA](https://www.fia.com/sites/default/files/2024_16_ita_f1_r0_timing_racehistorychart_v01.pdf) · [Clasificación definitiva, documento 63](https://www.fia.com/sites/default/files/decision-document/2024%20Italian%20Grand%20Prix%20-%20Final%20Race%20Classification%20.pdf)

| Piloto | En boxes (ya incluido en pista) | Diferencia al clasificar | Evidencia |
|---|---|---|---|
| Hülkenberg | 10 s en la segunda parada, V32 | 0 s | [Informe de Haas](https://www.haasf1team.com/news/italian-grand-prix-race-recap-6) |
| Magnussen | — | +10 s. Su brecha pasó de 58.302 a 68.302 s. | Historial FIA V53 y documento 63 |
| Ricciardo | 5 s en la única parada, V11. Los comisarios registraron la espera y sancionaron el contacto prematuro del mecánico. | +15 s observados. Cruzó a 78.452 s y figura a 93.452 s. El documento 56 impone 10 s adicionales. Quedan 5 s de diferencia respecto de esa decisión por sí sola. | [Decisión 56](https://www.fia.com/sites/default/files/decision-document/2024%20Italian%20Grand%20Prix%20-%20Infringement%20-%20Car%203%20-%20Failing%20to%20serve%20time%20penalty%20correctly.pdf) y documento 63 |

`sancion_en_parada_s` identifica los segundos nominales en la vuelta de entrada. El reloj por vuelta ya incluye el paso por boxes, aunque la parada física transcurra entre dos cruces. `ajuste_resultado_s` se aplica una vez al último cruce acreditado. Para reproducir el resultado histórico de Ricciardo se conserva el ajuste publicado de 15 s como excepción de esa carrera. El motivo administrativo de los 5 s de diferencia queda sin confirmar. Los seis doblados se comparan a 52 vueltas y Tsunoda a su último cruce acreditado, 10:36.669 en V7, con estado NC/DNF.

## Ritmo individual en seco (4B)

El [predictor](backend/pitwall/ritmo_seco.py) estima los segundos de S1, S2 y S3 para un piloto, compuesto, edad al comienzo de la vuelta y número de vuelta. Con NumPy instalado en el entorno de «Arrancar el muro de boxes», ejecutar desde la raíz:

```powershell
.\.venv\Scripts\python.exe -m backend.pitwall.ritmo_seco VER HARD 12 35 --semilla 42
.\.venv\Scripts\python.exe -m backend.pitwall.validar_ritmo
```

**Selección.** Se procesan las 1 009 filas del 4A. Se etiquetan la salida, las 30 entradas y 30 salidas de boxes, la vuelta incompleta, los parciales ausentes, las vueltas eliminadas y las banderas azules. Como aproximación al tráfico, se ordenan los cruces de todos los coches en cada línea (incluidos doblados). Si el coche anterior cruzó alguna línea como máximo 1.000 s antes, se etiqueta la vuelta del seguidor. Se omite la meta en entradas a pits y el primer intermedio en salidas de pits al buscar proximidad. El umbral es un supuesto y puede pasar por alto tráfico entre líneas. Hay 311 vueltas con proximidad y 23 con bandera azul. Las etiquetas pueden coincidir. Las 133 muestras meteorológicas indican cero lluvia y el registro de control carece de neutralizaciones generales. El extracto local se regenera con `python backend/pitwall/datos/control_monza_2024.py`. [Dirección de carrera](https://api.openf1.org/v1/race_control?session_key=9590) · [Meteorología](https://api.openf1.org/v1/weather?session_key=9590).

**Ajuste.** Cada sector tiene su propia regresión con fase de carrera, compuesto y pendiente por edad. Los efectos de equipo y los ajustes individuales de ritmo, compuesto y desgaste se regularizan hacia los de la parrilla. Se reduce el peso de vueltas con residuos grandes. Con escasos datos, el piloto hereda información del equipo y del conjunto. La edad y el avance de la carrera covarían dentro de cada tanda: la pendiente estimada sirve para predecir y por sí sola no identifica un desgaste físico. Para simular, se sortean juntos los tres residuos de una vuelta de entrenamiento, centrados en su grupo. Se busca piloto y compuesto, luego equipo y compuesto, luego compuesto de la parrilla. Con menos de cinco muestras en esos grupos se usa el conjunto completo. La simulación de pista libre usa su propio generador NumPy con semilla.

**Validación por tanda.** Se retira por turno cada una de las 50 tandas de un piloto antes de ajustar coeficientes, calcular la mediana de referencia o seleccionar residuos. Cada vuelta limpia recibe una predicción fuera de muestra. Las tandas sin vueltas limpias siguen en el inventario. Es una validación retrospectiva dentro de esta carrera, que permite entrenar con otras tandas posteriores. Para uso en el motor, `ajustar()` vuelve a entrenar con todas las vueltas limpias. En [vueltas.csv](ejemplos/ritmo_monza_2024/vueltas.csv) constan cada exclusión, la distancia temporal mínima, las muestras disponibles para el piloto y compuesto del caso y sus predicciones. [errores.csv](ejemplos/ritmo_monza_2024/errores.csv) informa MAE y sesgo (estimado menos real) por sector, MAE de vuelta, medianas y desviaciones de los tiempos reales y del ritmo esperado. La referencia usa las medianas por sector y compuesto del entrenamiento o las medianas de la parrilla si falta el compuesto.

| Muestra reservada | Vueltas limpias | MAE de vuelta | MAE de la referencia |
|---|---:|---:|---:|
| Toda la parrilla | 641 | 0.335 s | 0.969 s |
| Duro | 500 | 0.329 s | 0.990 s |
| Medio | 140 | 0.357 s | 0.887 s |
| Blando | 1 | 0.618 s | 2.332 s |

Los errores medios absolutos por sector son 0.096, 0.164 y 0.161 s. Verstappen registra 0.289 s de error por vuelta sobre 41 observaciones. Zhou llega a 0.487 s en 33 vueltas y el modelo subestima su S2 y S3. En Magnussen, la dispersión de las vueltas esperadas (0.333 s) es menor que la observada (0.731 s). La estimación central suaviza variación dentro de las tandas. Conviene revisar estos pilotos al incorporar tráfico. La única vuelta limpia de blando pertenece a Stroll: al reservar esa tanda se usa el efecto del medio. La estimación de Tsunoda utiliza el equipo y la parrilla; su historial no permite medir un error individual de pista libre.

## Monza 2024 · una parada frente a dos

En el muro, abrir [Monza 2024](http://127.0.0.1:3000/monza). El formulario compara 53 vueltas sobre seco y permite cambiar la vuelta de cada parada. El selector muestra tiempos de cada sector, compuesto y tiempo total de la vuelta para los dos pilotos y los dos planes.

| Piloto | Tandas observadas | Vueltas de entrada | Tiempo en carril |
|---|---|---|---|
| Charles Leclerc | Medio 1–15, duro 16–53 | 15 | 24.551 s |
| Oscar Piastri | Medio 1–16, duro 17–38, duro 39–53 | 16 y 38 | 23.793 y 24.670 s |

El medio era el C4 y el duro el C3. En la vuelta 30, Leclerc registró 27.361 / 28.259 / 27.739 s y Piastri 27.449 / 28.095 / 27.424 s. El CSV conserva las 53 vueltas de cada uno y las de los dos pilotos de calibración. Un campo vacío indica un parcial ausente en OpenF1 (S1 de Leclerc en la vuelta 52). La clasificación oficial da 1:14:40.727 para Leclerc y +2.664 s para Piastri. La pantalla toma esa diferencia de la clasificación oficial. Las sumas de vueltas del proveedor de telemetría difieren ligeramente.

**Fuentes.** OpenF1, sesión 9590, dorsales 16, 81, 55 y 4. El CSV cruza los recursos `laps` y `stints` por piloto y número de vuelta. Los tiempos de carril proceden del resumen oficial. Las paradas se numeran por la vuelta de entrada. [Parciales](https://api.openf1.org/v1/laps?session_key=9590&driver_number=16) · [Tandas](https://api.openf1.org/v1/stints?session_key=9590&driver_number=81) · [Paradas](https://www.formula1.com/en/results/2024/races/1244/italy/pit-stop-summary) · [Clasificación](https://www.formula1.com/en/results/2024/races/1244/italy/race-result) · [Compuestos Pirelli](https://press.pirelli.com/art-history-and-speed-monza-gets-ever-more-special/).

**Modelo.** En cada sector se ajustan por mínimos cuadrados el ritmo base, el avance de la carrera, el compuesto, la edad del juego en vueltas y una diferencia constante de piloto. El ajuste usa las vueltas de Sainz y Norris y excluye salida, entrada y vuelta posterior a pits. Para esos tres casos se añaden por sector las medianas de sus residuos en los ejemplos excluidos. El coste neto de una parada suma entrada y vuelta posterior (25.521 s estimados, incluye calentamiento y otras variaciones de ritmo). Los tiempos oficiales de carril se muestran por separado. Ambos planes usan el mismo coche promedio, sin tráfico explícito ni incidentes. Los cambios de estrategia son estimaciones deterministas. Tandas que excedan las edades observadas extrapolan la tendencia lineal.

**Validación.** Las estrategias históricas favorecen una parada por 7.305 s en el coche común. La ventaja observada entre los dos pilotos fue de 2.664 s. La diferencia entre esos márgenes es de 4.641 s. El error absoluto medio por vuelta en los pilotos reservados es 0.300 s para Leclerc y 0.411 s para Piastri. La comparación oficial incluye las diferencias de coche, piloto y tráfico. Una sola carrera no permite aislar el efecto causal ni estimar la probabilidad de ganar. El experimento de lluvia de la vuelta 18 usa otro circuito, compuestos y supuestos.

**Geometría.** La línea de carrera procede de las posiciones de Leclerc en la vuelta 30. Se interpolaron la meta y los parciales con los tiempos de esa vuelta, se cerró la pequeña discontinuidad de muestreo y se escaló la polilínea en planta a 5 793 m. La ruta de pits sigue su parada de las vueltas 15–16 con los extremos ajustados a la trazada. La altura, el ancho, los pianos y los garajes son esquemáticos. El GLB incluye `Ruta_S1`, `Ruta_S2`, `Ruta_S3` y `Ruta_Pits` con coordenadas ordenadas en `extras.puntos_gltf`, además de `Entrada_Pits`, `Servicio_Pits` y `Salida_Pits`. En Monza la salida está en el sector 1. [Posiciones de OpenF1](https://openf1.org/docs/#location) · [Ficha del circuito](https://www.formula1.com/en/racing/2024/italy).

## Arrancar el muro de boxes

Entorno comprobado en Windows con Python 3.14, Node.js 24 y npm 11. Desde la raíz del clon, instalar las dependencias la primera vez en esa PC. Si ya existe `.venv`, comenzar en el segundo comando para instalar las dependencias del motor y del grafo RDF.

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
npm.cmd --prefix web ci
```

Abrir dos terminales en la raíz del repositorio y mantener ambas en marcha. En la primera, iniciar el motor HTTP.

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.pitwall.api:app --host 127.0.0.1 --port 8000
```

En la segunda, iniciar la interfaz.

```powershell
npm.cmd --prefix web run dev -- --hostname 127.0.0.1 --port 3000
```

La portada muestra las vueltas y las posiciones a la izquierda, el circuito en el centro y Dirección de Carrera a la derecha. Antes de la salida se puede explorar todo Monza y consultar el puesto de salida, el resultado y las tandas reales del piloto elegido. Al pulsar **Iniciar carrera** los veinte participantes salen a velocidad real. Los avisos de lluvia, choque, neutralización o avería llegan a su hora. Se puede enfocar al afectado y transmitir una orden para la próxima entrada disponible. En pantalla completa y en móvil el aviso aparece junto a la pista. En meta, el puesto simulado se compara con el resultado de 2024. [Abrir Monza en directo](http://127.0.0.1:3000/)

La rueda acerca al puntero y el botón izquierdo desplaza la vista. El derecho gira e inclina la cámara. En una pantalla táctil se arrastra con un dedo y se hace pinza o se gira con dos. Los botones del visor también permiten acercar, pasar de vista cenital a oblicua y abrir pantalla completa. Con el foco en la pista se pueden usar las flechas, `+`, `−`, los corchetes y la tecla Inicio. Tocar un coche o su fila lo selecciona. **Seguir a** centra el mapa en él y **Ver circuito completo** recupera la vista general.

La actividad de la vuelta 18 conserva sus decisiones y el avance por turnos en el laboratorio. **Comparar paradas** evalúa ambas opciones antes de decidir. La pestaña conserva esa actividad al recargar. [Abrir el laboratorio](http://127.0.0.1:3000/laboratorio)

La [documentación interactiva de FastAPI](http://127.0.0.1:8000/docs) muestra los esquemas y permite enviar peticiones. El navegador llama a Next.js en su propio origen. Next.js reenvía la petición a Python. Si se cambia el puerto del motor, definir `PITWALL_API_URL` en la terminal de Next.js antes de iniciarlo.

| Petición HTTP | Respuesta |
|---|---|
| `GET /api/referencia` | Estado observado al abrir la vuelta 18 y registros de las primeras 17 vueltas. |
| `POST /api/carreras` | Telemetría reconstruida a partir de los parámetros, la semilla y las decisiones confirmadas. Con decisiones vacías devuelve la salida. |
| `POST /api/vueltas` | Recibe `carrera` y `montar` (nulo, seco o intermedio). Devuelve el registro de la vuelta completada y el siguiente estado. En meta, `estado` vale nulo y el historial contiene el tiempo final. |
| `POST /api/comparaciones` | Recibe `carrera`, `parada_a`, `parada_b`, `repeticiones` y `semilla_mc`. Devuelve tiempos medios, diferencia A − B, intervalo para la media, conteos y proporciones. |

Repetir una petición de avance con el mismo cuerpo reproduce la misma vuelta. Para avanzar otra, enviar la `carrera` que devolvió el paso anterior.

### Verificar la conexión de extremo a extremo

Desde la raíz, con las dependencias instaladas, ejecutar:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s backend/tests -v
cd web
npx.cmd playwright install chromium
npm.cmd run build
npm.cmd run test:e2e
```

Las pruebas de integración arrancan sus propios servidores de producción en los puertos 8103 y 3103 y los cierran al terminar. Comparan todos los campos del JSON de referencia tanto por HTTP directo como a través del navegador. Con las dos paradas iguales comprueban que todas las repeticiones empatan.

## Ejecutar y probar

Desde la raíz del clon, en PowerShell de Windows, crear un entorno local en cada PC. Versión de referencia para repetir la demostración: Python 3.14 y NumPy 2.4.6.

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\.venv\Scripts\python.exe -m backend.pitwall --vueltas 8 --semilla 42 --parada 3:intermedio
.\.venv\Scripts\python.exe -m unittest discover -s backend/tests -v
```

En la carrera de ejemplo, la pista pasa de seca a húmeda y luego a mojada. El auto completa la vuelta 3 con neumáticos de seco y carga **20.162 s** por parar. Empieza la vuelta 4 con intermedios de edad cero. El reloj final marca **747.803 s**. Para añadir otra parada, repetir `--parada` con su vuelta y compuesto. Se puede dejar la estrategia sin paradas omitiendo esa opción. Usar `--help` para ver los controles de pista, compuesto y tasa de incidentes.

La función `simular_carrera(config, estrategia, semilla)` permite usar el motor desde Python. La estrategia es un diccionario como `{3: Compuesto.INTERMEDIO}`. Cada objeto `Vuelta` contiene las condiciones observadas, tiempos de los tres sectores, incidentes por gravedad, tránsito y servicio en pits, compuesto montado al final y tiempo acumulado. La prueba de Poisson suma los incidentes de 200 carreras de 30 vueltas con λ = 0.4 y contrasta el total con su esperanza de 2,400.

### Reproducir el experimento de la vuelta 18

El [punto guardado](ejemplos/estado_v18.json) contiene la configuración, la semilla del historial y el estado observable al inicio de la vuelta 18 de 30. El auto lleva 17 vueltas con neumáticos de seco, ninguna parada y 1,590.284 s acumulados. La pista acaba de pasar de seca a húmeda. A monta intermedios al **final de la 18** y B al **final de la 20**. El neumático nuevo empieza a contar en la vuelta siguiente en ambos casos.

Desde la raíz del proyecto, con las dependencias instaladas en `.venv`, estos comandos vuelven a generar el punto de decisión y el informe en `corridas/`. Para otra ejecución, elige nombres de salida nuevos. También puedes pasar directamente `ejemplos/estado_v18.json` a `comparar`.

```powershell
.\.venv\Scripts\python.exe -m backend.pitwall.montecarlo guardar corridas/estado_v18.json --vuelta 18 --semilla-carrera 42
.\.venv\Scripts\python.exe -m backend.pitwall.montecarlo comparar corridas/estado_v18.json corridas/comparacion --parada-a 18 --parada-b 20 --repeticiones 5000 --semilla-mc 2026
.\.venv\Scripts\python.exe -m unittest discover -s backend/tests -v
```

| Resultado de referencia | Parar en la 18 (A) | Parar en la 20 (B) |
|---|---:|---:|
| Tiempo medio total de carrera | 2,797.103 s | 2,802.842 s |
| Futuros con mejor tiempo | 4,069 de 5,000 (81.38 %) | 931 de 5,000 (18.62 %) |

Adelantar la parada ahorró **5.739 s de media** desde este estado, con cero empates. El intervalo de confianza aproximado del 95 % para el ahorro medio es **5.562 a 5.916 s**. Para calcularlo se utiliza la desviación muestral de las 5,000 diferencias emparejadas y el margen `1.96 × desviación / √5000`. El histograma muestra cuántas carreras individuales favorecieron a cada decisión. A la izquierda de cero gana A y a la derecha gana B.

![Distribución de diferencias de tiempo entre parar en la 18 y en la 20](ejemplos/montecarlo_v18_v20/diferencias.png)

El [CSV de pares](ejemplos/montecarlo_v18_v20/pares.csv) contiene los dos tiempos finales y su diferencia A − B para cada repetición. El [resumen JSON](ejemplos/montecarlo_v18_v20/resumen.json) conserva el estado, las semillas, las estrategias, las versiones y las estadísticas. Para repetir la continuación histórica exacta desde Python se usa `reanudar_referencia`. Para evaluar estrategias, `comparar` genera un futuro nuevo por repetición desde la pista observada y lo comparte entre A y B, con el mismo clima, incidentes, ruido de sector y tiempo de servicio por orden de parada.

### Parámetros del motor inicial

Son valores de un circuito ficticio elegidos para que se aprecie el efecto de decidir cuándo parar. Las probabilidades y los tiempos se pueden consultar en [el código del modelo](backend/pitwall/simulacion.py).

| Magnitud | Valor y función en el modelo |
|---|---|
| Pista | Orden de filas y columnas: seca, húmeda, mojada. Filas: (0.85, 0.14, 0.01), (0.20, 0.60, 0.20), (0.03, 0.22, 0.75). Favorecen que la pista conserve su condición una vuelta más. |
| Sectores | Bases de 27, 32 y 29 s. En cada sector se suma ruido uniforme de −0.35 a +0.35 s para representar variaciones del ritmo. |
| Neumáticos | Penalización por vuelta en pista seca/húmeda/mojada: seco = 0/3/9 s, intermedio = 2.4/0/2 s. Cada vuelta previa del juego añade 0.12 s con seco y 0.18 s con intermedio. El costo se reparte entre los tres sectores. |
| Incidentes | Por defecto, Poisson con λ = 0.15 incidentes/vuelta. Cada incidente es grave con probabilidad 0.25. Un leve suma 1.2 s. Uno o más graves neutralizan esa vuelta y suman 12 s una sola vez. |
| Paradas | Tránsito de 18 s en carrera normal y 10 s bajo neutralización, más servicio triangular con mínimo 2.0, moda 2.6 y máximo 4.5 s. La reducción representa la menor pérdida relativa al parar. |
| Reproducción | NumPy deriva cinco secuencias de la semilla: pista, conteo de incidentes, gravedad, ritmo y servicio. Una parada adicional no cambia el entorno ni el ritmo sorteado de las vueltas restantes. |

## Qué se demostrará en clase

Elegir un piloto de Monza 2024 y comenzar desde su cajón real. En modo equipo se dirigen los dos coches, con órdenes por separado y un box compartido. Antes de cada decisión, el muro mostrará compuesto, edad del juego, estado de pista, orden y distancias a los rivales. El usuario podrá seguir, entrar al final de la vuelta o comparar alternativas desde ese instante. El caso de los medios y duros en seco servirá como punto de partida. En la demostración principal se repetirá la carrera en seco con riesgo de avería por coche y se distinguirán puestos ganados por estrategia y por retiros ajenos. La lluvia y el secado quedarán como escenario complementario.

**Pregunta experimental.** Para el piloto elegido, ¿con qué frecuencia una estrategia mejora su puesto respecto de la política de referencia bajo las mismas condiciones? ¿Con qué frecuencia gana o supera su puesto oficial de 2024? La primera comparación mide el efecto de la decisión dentro del modelo. La segunda sitúa el resultado frente a una carrera histórica concreta.

## Modelo de carrera propuesto para Monza

- **Ritmo individual.** Estimar S1, S2 y S3 por piloto con sus vueltas de 2024, teniendo en cuenta compuesto, edad del juego y fase de carrera. Etiquetar salida, entrada y salida de pits, neutralizaciones y tráfico antes del ajuste. Sortear juntos los tres residuos de una vuelta comparable para conservar su relación. Si faltan muestras de una combinación, usar datos del compañero o de la parrilla y registrar esa sustitución. Reservar tandas completas antes de ajustar. Publicar cobertura, sesgo y error absoluto por piloto y sector frente a una referencia sencilla, como la mediana por compuesto.
- **Markov principal · fiabilidad mecánica.** Cada coche activo afronta una transición por vuelta; el abandono mecánico es absorbente. Las tasas se estiman con carreras anteriores a Monza. Véase [calibración y matriz](#motor-y-fiabilidad).
- **Escenario secundario · lluvia y secado.** Usar un estado de Markov que incluya precipitación y superficie (seca, húmeda o mojada). La transición por vuelta permite que pare de llover y el asfalto siga húmedo. Toda la parrilla comparte esa evolución. Para cada matriz y penalización por compuesto, registrar la sesión usada para estimarla o el supuesto elegido. El experimento en seco de Monza aporta la referencia de ritmo. Los escenarios húmedos requieren validación aparte.
- **Incidentes.** Sortear una vez por vuelta el número de sucesos de carrera con Poisson(λ), con λ en incidentes por vuelta de toda la parrilla. Asignar por separado afectados entre los coches activos, gravedad y consecuencia. Registrar pérdida local, abandono o neutralización compartida y su duración. Estimar λ a partir de sucesos observados y exposición, o declararlo parámetro de escenario.
- **Orden y decisiones.** Python mantiene vueltas completadas, paso por sector, tiempo acumulado, neumáticos y estado de cada coche. Aplicar tráfico y oportunidades de adelantamiento según distancia y diferencia de ritmo. Una parada cambia el juego para la vuelta siguiente. Su coste se reparte entre entrada, servicio y salida, evitando volver a sumar la pérdida que ya incluyen los parciales. Los rivales responden a desgaste, pista y tráfico con la misma información disponible al jugador.
- **Comparación emparejada.** Desde el mismo estado, ejecutar la decisión del usuario y una política de referencia en cada futuro. En seco se podrá usar la secuencia histórica de paradas. Para lluvia se documentará una política que reaccione a la pista. Compartir clima y sorteos externos por vuelta, piloto y evento, permitiendo que el tráfico y las decisiones diverjan. Guardar semilla, versión, parámetros y número de repeticiones. Reportar distribución de puestos, probabilidad de victoria, de mejorar el puesto oficial y de superar la política de referencia, con empates, abandonos e incertidumbre de muestreo. Para un equipo, mostrar ambos pilotos. Para un abandono histórico, informar también la probabilidad de terminar.

## Python, Next.js y Blender

| Pieza | Qué se construirá |
|---|---|
| Python · NumPy y FastAPI | Un motor independiente de la interfaz. El modo carrera devuelve eventos y tiempos por sector. El modo experimento usa el mismo cálculo y devuelve resultados agregados. |
| Next.js · TypeScript y Three.js | El muro de boxes con vista del circuito, tiempos, condición de pista, neumáticos, botones de decisión y resultados. Los autos recorren la pista en el tiempo calculado por Python. Cambiar la velocidad de reproducción sólo afecta a la animación. |
| Blender | Diseño del circuito, boxes, monoplaza y materiales. Se conserva el archivo editable `.blend` y se exporta un `.glb` ligero para la web. Nombres estables para sectores, entrada de pits y piezas que se seleccionen en pantalla. |
| Grafo de conocimiento · RDFLib | Una ontología pequeña define Auto, JuegoDeNeumáticos, Compuesto, CondiciónDePista, Vuelta y Parada. El grafo relaciona los objetos de la carrera mediante relaciones como `usaJuego`, `tieneCompuesto` y `adecuadoPara`. |

Una consulta que justifica el grafo es **«¿Qué compuesto disponible es compatible con la condición observada y cuál lleva el auto?»**. Al seleccionar la vuelta, la interfaz puede mostrar el camino desde el auto hasta el compuesto y la condición. El resultado Monte Carlo agrega la diferencia de tiempo estimada entre parar y seguir. Esto permite distinguir la explicación sobre compatibilidad de la evidencia estadística sobre rendimiento.

El motor, la API y las pruebas de Python están en `backend/`. La interfaz y sus pruebas de integración están en `web/`. El hito 4 guarda los originales en `assets/blender/` y sus modelos exportados en `web/public/models/`.

### Rutas del circuito ficticio de prueba para la reproducción 3D

Las mallas visibles se llaman `Sector_1`, `Sector_2`, `Sector_3` y `Carril_Pits`. En el GLB, los nodos `Ruta_S1`, `Ruta_S2`, `Ruta_S3` y `Ruta_Pits` contienen la propiedad extra `puntos_gltf`. Three.js la expone en `node.userData.puntos_gltf`. Leer el arreglo de tres en tres como coordenadas de escena `(x, y, z)` en metros, con Y hacia arriba y los puntos ordenados en sentido de carrera. Los extremos consecutivos coinciden. Para recorrer un sector a ritmo uniforme, interpolar por distancia acumulada entre puntos.

En una vuelta con parada, seguir el sector 3 hasta `Entrada_Pits`, tomar `Ruta_Pits`, detenerse en `Servicio_Pits` y terminar en `Salida_Pits`, que coincide con el inicio del sector 1. Para reexportar el original como glTF binario, activar **Custom Properties** y mantener la conversión **+Y Up**. Si se modifica el trazado, actualizar también los puntos de las rutas y comprobar sus uniones.

## Diseño de carrera para los hitos 4C a 4E

### 4C.1 · Reloj, orden y pits

Python conservará por coche la distancia completada (vuelta y sector), el tiempo de paso, el compuesto y su edad, el estado mecánico y la disponibilidad del box. La decisión de parar se toma al abrir la vuelta y se ejecuta al final. En cada sector se calcula primero el tiempo en pista libre con 4B; después se resuelven tráfico y eventos hasta el próximo cruce. Los coches doblados continúan sobre la misma pista y pueden estorbar. Un cambio de puesto deportivo exige comparar distancia de carrera equivalente. Al retirarse, un coche conserva su último cruce. Las sanciones de clasificación se aplican una vez en meta según el 4A.

Primera corrida: salida y estrategias históricas, seco, sin averías aleatorias. En reproducción de datos, respetar el abandono observado de Tsunoda. En simulación, registrar por separado una retirada guionizada si se usa para contrastar aquel caso. Para las entradas y salidas, estimar la pérdida neta con respecto al ritmo libre en ambos lados de la parada. El tiempo completo en carril incluye un tramo que el coche habría recorrido también en pista. Las sanciones servidas y las colas deben llevar su propia etiqueta antes de calibrar una parada normal.

**Consulta de los cruces históricos.** El recurso `GET /api/parrilla` entrega los cruces observados y simulados, con el acumulado desde la salida y la brecha con el primero que pasó por la misma línea. El siguiente comando exporta las tablas desde la raíz del repositorio.

```powershell
.\.venv\Scripts\python.exe -m backend.pitwall.parrilla --fiabilidad sin_fallas --destino corridas/4c1
```

El comando escribe cinco CSV: la clasificación comparada y, para cada reloj, los cruces en orden cronológico y los cambios entre líneas. La API expone los mismos datos en `GET /api/parrilla`. Se usan milisegundos enteros. El S1 del reloj observado se obtiene restando S2 y S3 a la duración de vuelta 4A. Así se incorpora la salida FIA y se pueden situar los tres cruces con S1 ausente en OpenF1. Esos S1 son derivados.

**Corrida seca 4C.1.** Se fijan la primera vuelta observada desde los cajones, los juegos históricos con su edad, las 30 vueltas de entrada y sus tiempos de carril. Desde V2, el reloj simulado usa la predicción central de 4B. La pérdida en S3 de entrada es la mediana del exceso sobre el ritmo libre (+4.626 s). En S1 de salida se aplica el tiempo de carril de esa parada menos 4.318 s, mediana del exceso de salida descontando el carril. Los dos ajustes se estiman excluyendo las paradas con sanción servida. La duración histórica del carril conserva cualquier espera que haya ocurrido, con 5 s nominales identificados para RIC y 10 s para HUL. El ajuste final separado conserva el tratamiento documentado en 4A. La bandera cae cuando el primer coche completa V53 y cada coche activo termina en su siguiente cruce de meta. Los doblados pueden prolongar su último juego si la simulación lo exige. TSU termina su registro en V7 por retiro histórico guionizado.

**Resultado.** El reloj observado reproduce las 1 008 vueltas acreditadas, la clasificación y los tiempos oficiales. En el simulado ganan en orden NOR, PIA (+0.860 s) y LEC (+5.977 s); en 4A fueron LEC, PIA (+2.664 s) y NOR (+6.153 s). Coinciden 11 de 19 puestos clasificados, las seis distancias de 52 vueltas y el NC de TSU. El error absoluto medio de brecha es 3.693 s entre los 13 coches que completan 53 vueltas en ambas corridas. Las brechas en segundos son relativas al ganador de cada corrida. Para los doblados, la brecha oficial se expresa en vueltas y el CSV conserva el tiempo total en ambos relojes. Esta comparación usa la misma carrera de calibración y evalúa la combinación de ritmo libre y pits.

**Atribución.** Se compara toda pareja con dos cruces consecutivos a la misma distancia. El contexto es salida en el primer sector desde los cajones, pits si alguno recorre S3 de entrada o S1 de salida, y pista en el resto. El sector 0 identifica una inversión entre el orden de llegada y el resultado sancionado. Las diferencias por retirada se consultan en el último cruce del piloto. Los empates al milisegundo se excluyen del recuento. El reloj histórico registra 52 inversiones en pista, 148 durante pits, 6 en la salida y 2 por clasificación; el simulado registra 63, 163, 6 y 2. Se cuentan inversiones por pareja, incluso cuando se ganan varios puestos entre dos líneas. Son atribuciones por contexto de cronometraje. La cifra de 37 del análisis de proximidad de 4C.2 usa otro denominador y un filtro de pits más amplio.

### 4C.2 · Alcances y adelantamientos

El [analizador de orden](backend/pitwall/orden_monza.py) reconstruye meta, S2 y S1 a partir del reloj acumulado y de los parciales disponibles. Desde V2 toma cada pareja contigua al inicio de un sector y comprueba quién cruzó primero la siguiente línea. Conserva las parejas cuyo orden se mantuvo. Omite empates y parejas sin ambos cruces. Para la muestra próxima usa hasta 1.000 s iniciales y excluye el sector si alguno está en una vuelta de entrada o salida de pits. Es un filtro conservador. Los datos miden inversiones netas: una salida de pista puede producir una y dos pases entre las mismas líneas pueden cancelarse.

| Parejas próximas en la misma vuelta | Inversiones | Orden conservado |
|---|---:|---:|
| S1 | 29 | 156 |
| S2 | 7 | 185 |
| S3 | 1 | 167 |

Desde la raíz, `python -m backend.pitwall.orden_monza --csv corridas/parejas_monza.csv` exporta la vuelta, sector, pilotos, brechas inicial y final en milisegundos y marcas de pits e inversión. En V2/S1 Ocon pasó de 0.197 s detrás de Tsunoda a 0.294 s por delante. En V22/S3 Pérez pasó de 3.178 s detrás de Verstappen a 0.840 s por delante mientras Verstappen entraba a boxes. El primer caso sirve para revisar un posible pase en pista; el segundo prueba el filtro de pits.

**Regla implementada.** El motor compara los tiempos de salida previstos de los coches que entraron al mismo sector en la misma vuelta. Cuando uno alcanza a otro que estaba a menos de un segundo, sortea la inversión en función de sector, brecha inicial y ventaja estimada. Con un intento fallido, conserva un margen de seguimiento calibrado. La neutralización impide el pase y los doblajes se registran por distancia de carrera. Se reservaron V40–53 para evaluar inversiones y separaciones. La corrida de control mantiene las 30 paradas, sus tiempos de carril y las sanciones reales. [Modelo de tráfico](backend/pitwall/trafico.py) · [Resultados y errores](ejemplos/entrega_monza/informe.md)

### Motor y fiabilidad

**Rendimiento en seco (4C).** La referencia de cada coche es su perfil piloto/equipo de 4B. En Monza 2024 ya incluye la combinación de unidad de potencia, chasis y puesta a punto. El primer modelo no necesita asignar segundos adicionales por fabricante. Para estudiar rectas, auditar cobertura de velocidades por coche, separar pista libre de rebufo y comprobar si la velocidad relativa previa al sector mejora la predicción de pases en reserva. Con una carrera no se puede identificar una diferencia causal de potencia entre fabricantes.

**Markov principal (4D).** El estado inicial es operativo para cada coche que toma la salida. En el orden de estados (en carrera, retirado por avería), la matriz por vuelta es `[[1 − p, p], [0, 1]]`. Una avería terminal detiene el reloj; una colisión retira al coche mediante el proceso de incidentes. En una carrera seca de 53 vueltas, para un coche sin otra causa de salida y riesgo constante, la probabilidad de al menos una avería es `1 − (1 − p)^53`. La pérdida de potencia previa queda como extensión si se consiguen datos de comienzo, duración y recuperaciones.

**Calibración previa al GP de Italia de 2024.** Se usaron sólo las carreras principales de la temporada 2024, rondas 1–15, desde Baréin hasta Países Bajos. Las dos tablas se regeneran desde la raíz con `uv run --script backend/pitwall/datos/fiabilidad_f1db.py`. El importador lee los `race-results.yml` de una revisión fija. Los CSV se pueden usar sin conexión. Tablas derivadas de F1DB: PitWall seleccionó carreras, clasificó causas y calculó estimaciones. [Fuente y revisión](https://github.com/f1db/f1db/tree/39e0fdecb216a5104e3ebaa58ad51acb57509784/src/data/seasons/2024/races) · [Licencia de F1DB, CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

| Dato | Convención del modelo |
|---|---|
| Unidad | Un coche que comienza una vuelta en carrera. Cada vuelta completada aporta una transición de supervivencia. Una avería en carrera aporta una transición terminal adicional, asignada a la vuelta iniciada después del último cruce acreditado. |
| Numerador | Retiros por motor, unidad de potencia, frenos, caja de cambios, hidráulica o fuga de agua. El equipo es el constructor que inscribió el coche, con fabricante del motor en una columna aparte. |
| Censura | Tras accidente, retirada de causa indeterminada o llegada se detiene la exposición en la última vuelta completada. Un DNS aporta cero aunque su motivo sea mecánico (Gasly en Gran Bretaña). Un DSQ conserva las vueltas que sí corrió (Russell en Bélgica). |
| Estimador | Con V vueltas completadas y F retiros mecánicos, los ensayos observados bajo esa convención son N = V + F y la estimación discreta es p = F/N. La matriz conserva el estado de retiro con probabilidad 1. |
| Incertidumbre | El CSV da el intervalo de Wilson al 95 % bajo ensayos independientes con riesgo constante. La edad de las piezas y las diferencias entre circuitos pueden cambiar ese riesgo. Un cero observado todavía admite valores positivos en su intervalo. |

Hay **299 registros, 298 salidas, 17 104 vueltas completadas y 9 averías**, con 17 113 vueltas en riesgo. La estimación conjunta es **0.0526 % por coche-vuelta**. Los CSV conservan las [tasas por constructor](backend/pitwall/datos/fiabilidad_2024/por_equipo.csv) y el [detalle auditable](backend/pitwall/datos/fiabilidad_2024/participaciones.csv).

**Fiabilidad en el comparador histórico 4C.1.** Al iniciar cada vuelta, antes de S1, cada piloto activo se retira con probabilidad `p` o sigue con probabilidad `1 − p`. El retiro termina su cronometraje. Se conservan el último sector, el acumulado y las vueltas completas incluso si el piloto se retira en la salida con cero cruces. La clasificación indica la causa y la vuelta de abandono. En esta versión los retirados figuran como NC, incluidos los retiros tardíos. TSU mantiene su abandono histórico al comenzar V8 si sigue en carrera hasta ese punto.

**Cómo se estima la fiabilidad de cada coche.** Se identifica la inscripción por piloto y constructor. Para cada una, `F` cuenta sus averías y `N` sus vueltas en riesgo antes de Monza. Con sólo nueve averías en total, una tasa cruda de cero resultaría demasiado concluyente. Se combinan tres grupos disjuntos: la inscripción, las demás inscripciones del mismo constructor (incluidos sustitutos) y el resto de constructores. El peso de regularización elegido es `K = 849` vueltas, la mediana de exposición de las inscripciones con historial. Este peso se fijó con la exposición previa a Monza. Al aplicarlo a las rondas 16–24, el modelo esperaba 5.267 averías y se observaron nueve.

1. Calcular la tasa del resto de constructores, `p_resto = F_resto / N_resto`.
2. Estimar la referencia del coche dentro de su equipo, `p_ref = (F_compañeros + K × p_resto) / (N_compañeros + K)`.
3. Estimar el abandono mecánico por vuelta, `p_coche = (F + K × p_ref) / (N + K)`. La fiabilidad por vuelta es `1 − p_coche`. Para COL, que llega a Monza con cero vueltas previas, la fórmula devuelve directamente la referencia de Williams. Cada dorsal conserva su propia secuencia aleatoria.

| Modo | Riesgo mecánico por coche-vuelta |
|---|---|
| `coches` (predeterminado en web, API y CLI) | Cada coche usa su historial previo con el constructor y la regularización descrita arriba. |
| `equipos` | Comparación con la tasa cruda de cada constructor, compartida entre compañeros. |
| `sin_fallas` | Riesgo mecánico cero para reproducir la corrida seca de 4C.1. |
| `parrilla` o el identificador de un equipo | Escenarios de referencia reproducibles por API o CLI. Aplican a todos la tasa común de 9/17 113 o la del constructor indicado. |

La comparación histórica de la API y la CLI detalla para cada dorsal el constructor, su historial, las probabilidades aplicadas y el resultado frente a la referencia de parrilla. Con la semilla **42** del control 4C.1, LEC termina P3 en la referencia. Con su tasa propia sufre una avería al comenzar V36, tras 35 vueltas y 105 sectores, y SAI termina P3. La CLI exporta esta información en `clasificacion.csv`. La carrera en directo usa el motor de competición, con sus propios flujos de azar por dorsal.

Con el entorno de Python instalado, estos comandos reproducen la comparación desde la raíz. La API acepta los mismos parámetros, por ejemplo `GET /api/parrilla?fiabilidad=equipos&semilla=42`.

```powershell
.\.venv\Scripts\python.exe -m backend.pitwall.parrilla --semilla 42 --destino corridas/coches-42
.\.venv\Scripts\python.exe -m backend.pitwall.parrilla --fiabilidad equipos --semilla 42 --destino corridas/equipos-42
```

### Estrategias de los equipos (4C histórico y 4E reactivo)

En el control histórico, cada coche entra en las vueltas documentadas. En la carrera interactiva, los rivales proyectan el tiempo restante de seguir y de parar usando la superficie que observan. La primera parada histórica de cada piloto sirve de referencia para proyectar la opción de seguir con un solo compuesto de seco. Cada decisión incorpora el coste de reincorporación, el desgaste y la ocupación prevista del box. Si una decisión libre retrasa al compañero, se comparan los puestos esperados de ambos frente a los demás equipos. La incertidumbre de esa proyección es un supuesto. Las dos políticas del jugador sí se evalúan simulando futuros emparejados hasta la bandera.

Los compañeros comparten un puesto de servicio. Si el segundo llega antes de que termine el primero, espera la diferencia. Dos llegadas separadas por 1.2 s con un servicio de 2.5 s producen 1.3 s de cola. El motor registra el servicio, la espera y el tránsito por el carril. El reloj histórico conserva el tiempo de carril publicado.

El historial del muro distingue las inversiones entre cruces en pista, las que coinciden con el ciclo de pits y los abandonos. El control histórico también identifica reordenaciones por sanción. Una inversión observada sitúa el cambio entre dos líneas de cronometraje. La trazada lateral y el punto que muestra la animación dentro de ese tramo son ilustrativos.

## Plan por entregables

| Hito | Entrega disponible | Evidencia |
|---|---|---|
| 1–3 · Motor, Monte Carlo y muro | Simulación didáctica, decisiones desde un estado guardado y comparación emparejada. | [Ejemplo de parada en V18/V20](ejemplos/montecarlo_v18_v20/resumen.json) |
| 4A · Reconstrucción | 20 inscritos, 1 008 vueltas acreditadas y conciliación de sanciones. | [Clasificación conciliada](backend/pitwall/datos/monza_2024_conciliacion.csv) |
| 4B · Ritmo | Predicción y residuos conjuntos de tres sectores con compuesto, edad, piloto y constructor. | [Errores por tanda reservada](ejemplos/ritmo_monza_2024/errores.csv) |
| 4C · Parrilla y tráfico | Reloj por cruces, trenes, pits, doblajes y cierre de carrera. | [Control con estrategias reales](ejemplos/entrega_monza/control_trafico.csv) |
| 4D · Fiabilidad y entornos | Markov por coche, incidentes Poisson por vuelta del líder y cambios de superficie. | [Validación posterior a la calibración](backend/pitwall/datos/fiabilidad_2024/validacion_r16_24.csv) |
| 4E · Estrategia | Órdenes por piloto o equipo, box compartido, selección del punto de decisión y comparación de puestos. | [Muro del GP](http://127.0.0.1:3000/monza/carrera) |
| 4F · Reproducción | Circuito fotográfico 3D con zoom y órbita, 20 coches animados, cámaras de pista y parada con mecánicos. En Blender se puede editar la carrera completa. | [Parque](assets/blender/parque_monza.blend) · [Circuito](assets/blender/monza_2024.blend) · [Coche](assets/blender/monoplaza.blend) · [Carrera](assets/blender/carrera_monza.blend) |
| 5 · Explicación | RDFLib consulta el juego, la superficie y las opciones compatibles. El muro muestra brecha y costes disponibles al decidir. | [Grafo de una decisión en húmedo](ejemplos/entrega_monza/decision_variable.ttl) |
| 6 · Entrega académica | Demostraciones seca y variable, semillas, distribución de puestos, errores y limitaciones. | [Informe reproducible](ejemplos/entrega_monza/informe.md) |

### Reproducir y dirigir Monza

El histórico de 4A y el control seco de 4C.1 se consultan mediante la API y los CSV. En la carrera en directo todos arrancan sobre seco. Al dar la salida se elige al azar entre dos escenarios equiprobables del experimento, seco permanente o superficie cambiante. En el segundo se usa la matriz de transiciones de superficie. El reparto equiprobable es una decisión de diseño. Cada coche recibe su propio riesgo y un sorteo de avería antes del primer sector de cada vuelta. El componente mencionado en el aviso se sortea a partir de las nueve averías previas de F1DB, agrupadas para toda la parrilla. Los incidentes siguen un Poisson por vuelta del líder (λ = 0.08), con probabilidad 0.25 de gravedad. Un choque grave identifica al afectado, neutraliza la vuelta y lo retira en su próxima apertura de vuelta si continúa en pista. La bandera cierra la carrera de cada coche en su siguiente cruce de meta.

El navegador consulta la parrilla con `GET /api/coches-monza`. **Iniciar carrera** llama a `POST /api/iniciar-monza` con `piloto`, `ambito` y una semilla opcional. Dirección de Carrera comunica los eventos cuando llegan a su instante. Una orden de **Enviar orden** llama a `POST /api/orden-monza` con la misma semilla, el historial aceptado, el coche, el reloj en milisegundos y el compuesto o `SEGUIR`. Se puede indicar una vuelta o usar la próxima entrada disponible. El inicio de S3 cierra la entrada de esa vuelta. La última orden para un coche y una vuelta prevalece. Cambiar una parada programada de V15 a V20 implica transmitir **Seguir en pista** para V15 y después la orden para V20. La simulación conserva los sorteos y los sectores ya recorridos. Los rivales recalculan sus decisiones y los compañeros comparten box.

Los tiempos de sector combinan ritmo 4B y un vector de residuos de la misma vuelta de entrenamiento. El servicio simulado dura entre 2.0 y 3.6 s. El tránsito de referencia se obtiene del carril histórico y en neutralización se descuentan 8 s de pérdida relativa. Los coches del equipo comparten el box y pagan la espera que corresponda. Los rivales comparan el coste hasta meta con la superficie observable, la edad del neumático, el tráfico de reincorporación y la disponibilidad prevista de su box. En seco, el modelo procura usar dos compuestos. Los tiempos reales de sanción se conservan en la reproducción histórica y el control. En carrera contrafactual, la posición se ordena por vueltas completas y tiempo de cruce. Un retirado puede clasificar desde 47 vueltas si el ganador completa 53. [Reglamento deportivo FIA 2024, art. 62](https://api.fia.com/sites/default/files/fia_2024_formula_1_sporting_regulations_-_issue_7_-_2024-07-31.pdf#page=70)

Desde el muro se puede reproducir A, elegir una vuelta observable y cambiar las órdenes futuras en B. El motor conserva los cruces ya emitidos y los sectores en curso. Ambas políticas reciben los mismos sorteos por par. La comparación cuenta victorias, mejoras frente a 2024, resultados por coche y suma de puestos en modo equipo. El objetivo seleccionado determina cuál de los dos planes tuvo mejor frecuencia en la muestra. En la API se usan `POST /api/gran-premio`, `POST /api/estrategias-monza` y `POST /api/decision-monza`. Los JSON de ejemplo incluyen los parámetros aceptados por el comparador. [Seco](ejemplos/entrega_monza/seco.json) · [Variable](ejemplos/entrega_monza/variable.json)

### Escena de Blender y modelos para la web

La línea central y la entrada y salida de pits proceden de la sesión 9590 de OpenF1. Para las cámaras a pie de pista, la ortofoto AGEA del vuelo de 2024 se recortó y registró con la pista. Se conserva el ajuste afín en el repositorio. El mosaico abarca 3584 × 4096 píxeles, aproximadamente 0.84 m por píxel en este registro. Al acercarse se cargan 17 parcelas de 1024 × 1024, aproximadamente 0.42 m por píxel. El parque incorpora el relieve estimado de las copas, seis cubiertas levantadas sobre sus huellas y el cruce a dos niveles del Serraglio con el óvalo histórico. El podio, la altura de los edificios, los pórticos, las gradas y la asignación de los garajes se modelaron como aproximaciones. La referencia de Imola orientó el estilo del diorama. [Servicio AGEA](https://geoportale.agea.gov.it/image/rest/services/AgEA/Ortofoto_AgEA_2024/ImageServer/WMTS) · [Ortofoto © AGEA, CC BY 4.0](https://geoportale.agea.gov.it/legal-notes) · [Registro del mosaico](web/public/models/parque/registro.json) · [Historia del circuito y el paso del Serraglio](https://www.monzanet.it/en/history/) · [Referencia visual de Imola](https://sketchfab.com/3d-models/cartoon-race-track-imola-006fbf1b20b140c7b08883335d197f99)

El asfalto de carrera, el de boxes, la grava y el césped usan mapas de color, normales y rugosidad. La fibra de carbono tiene su propia trama y los neumáticos conservan el aro de compuesto. Se hornearon doce vistas de dos árboles escaneados para representar el bosque y se distribuyeron espectadores en las tribunas con niveles de detalle. Dos cielos HDR proporcionan la iluminación de seco y mojado. Los materiales escaneados y los cielos se distribuyen bajo CC0. [Asfalto](https://polyhaven.com/a/asphalt_track) · [Pit lane](https://polyhaven.com/a/asphalt_pit_lane) · [Hierba](https://polyhaven.com/a/grass_ground) · [Grava](https://polyhaven.com/a/gravel_floor) · [Árbol de copa](https://polyhaven.com/a/tree_small_02) · [Árbol de parque](https://polyhaven.com/a/island_tree_02) · [Cielo de seco](https://polyhaven.com/a/kloofendal_48d_partly_cloudy_puresky) · [Cielo nublado](https://polyhaven.com/a/overcast_soil_puresky) · [Licencia de Poly Haven](https://polyhaven.com/license)

El reloj deportivo gobierna el movimiento. Los coches frenan y aceleran dentro de cada sector con las 161 muestras normalizadas del perfil de Leclerc en V1 y V30, respetando los parciales propios de cada piloto. La dirección mueve las ruedas delanteras, las manos y el volante. El chasis cabecea al frenar y se inclina en curva. El secado es progresivo y los coches levantan agua sobre el asfalto húmedo. Un accidente tiene un desplazamiento lateral temporal y la avería termina el registro del coche. En boxes, el gato levanta el coche, se retiran las cuatro ruedas y salen las del nuevo compuesto. La torre muestra el paso por pits y el resultado de los abandonados al cierre. [Telemetría OpenF1](https://openf1.org/docs/#car-data) · [Servicio en boxes](assets/vistas/servicio-monza.png) · [Vista aérea de los boxes](assets/vistas/boxes-aereos.png)

La maqueta aérea se construye en [arte_monza.py](assets/blender/arte_monza.py) y se distribuye como [GLB independiente](web/public/models/maqueta_monza.glb). Sus seis piezas incluyen el terraplén recortado, la pista, los árboles, las sombras, los accesos y los edificios. Una [proyección cenital de la maqueta](web/public/models/maqueta.webp) de 211 kB permite dar la salida antes de que termine la descarga. Sin WebGL, Canvas 2D usa esa misma proyección con las coordenadas de los veinte coches, el zoom y el reloj de carrera. Al cargar el modelo 3D se conserva el encuadre seleccionado. La cámara de televisión recorre puestos fijos de los tres sectores y cambia al box del equipo durante el servicio. El circuito dispone de una exportación ligera para renderizado por software. [Circuito GLB](web/public/models/monza_2024.glb) · [Circuito ligero](web/public/models/monza_ligera.glb) · [Parque GLB](web/public/models/parque_monza.glb) · [Coche GLB](web/public/models/monoplaza.glb)

**Regenerar las fuentes.** La escena animada hornea el plan A de Sainz, semilla 2024, a 24 fps. Los archivos distribuidos se pueden abrir directamente. Los siguientes comandos los reconstruyen desde la raíz con el entorno de Python de «Arrancar el muro de boxes», Node 24 y Blender 5.3.

~~~powershell
npm.cmd --prefix web ci
blender -b --factory-startup --python-exit-code 1 -P assets/blender/parque_monza.py
blender -b assets/blender/monza_2024.blend --python-exit-code 1 -P assets/blender/modelar_monza.py
blender -b --factory-startup --python-exit-code 1 -P assets/blender/modelar_monza.py -- coche
blender -b assets/blender/monza_2024.blend --python-exit-code 1 -P assets/blender/animar_monza.py
~~~

Si se modifica la geometría del circuito, instalar Chromium de Playwright con `npm.cmd --prefix web exec -- playwright install chromium` y ejecutar `node web/scripts/extraer-maqueta.mts` desde la raíz después de exportar el circuito. El guion separa las piezas marcadas con `solo_panorama` del GLB completo. Para actualizar las dos imágenes de carga, arrancar la web con el nuevo modelo y ejecutar `node web/scripts/fotografiar-maqueta.mts http://127.0.0.1:3000`.

Para volver a obtener los originales de AGEA y Poly Haven se necesita internet. El importador conserva las descargas en la carpeta indicada. Los siguientes comandos reconstruyen los mapas del terreno, los dos cielos, las parcelas de alta resolución y el atlas de árboles antes de volver a ejecutar Blender.

~~~powershell
$materiales = Join-Path $env:TEMP pitwall-materiales
uv run --script assets/blender/materiales_monza.py --cache $materiales --parte todo
blender -b --factory-startup --python-exit-code 1 -P assets/blender/hornear_arboles.py -- $materiales
uv run --script assets/blender/materiales_monza.py --cache $materiales --parte atlas
~~~

**Reproducir los vídeos.** El vídeo web usa la interfaz real con semilla 42. El guion controla el tiempo entre fotogramas para montar la salida, la lluvia y el cambio a intermedios. La película nativa usa cinco tomas de la carrera horneada. Con el muro arrancado, Chromium de Playwright y FFmpeg instalados, ejecutar desde la raíz. Usar una carpeta nueva para los fotogramas de cada versión de la escena.

~~~powershell
node web/scripts/filmar-monza.mts http://127.0.0.1:3000 assets/vistas
$cuadros = Join-Path $env:TEMP ("pitwall-cine-" + [guid]::NewGuid())
blender -b assets/blender/carrera_monza.blend --python-exit-code 1 -P assets/blender/renderizar_monza.py -- --salida $cuadros --ancho 1280 --muestras 32
ffmpeg -framerate 24 -i "$cuadros/%05d.png" -c:v libx264 -pix_fmt yuv420p -crf 17 -movflags +faststart -y assets/vistas/monza-blender.mp4
~~~

[Panorámica con la carrera en marcha](assets/vistas/parque-monza.png) · [Cámara de persecución](assets/vistas/salida-monza.png) · [Muro durante la lluvia](assets/vistas/directo-monza.png)

Las demostraciones se ejecutan con los datos incluidos en el clon. Para repetir el contraste de fiabilidad con las nueve rondas reservadas, ejecutar `uv run --script backend/pitwall/datos/fiabilidad_f1db.py --validar`. El importador conserva la misma revisión de F1DB para ajuste y reserva.

## Cómo cambiar de PC sin perder el punto de trabajo

Usar **una PC a la vez** para modificar la rama `main`. Cada PC tiene su propio clon. Los archivos y el relevo viajan por GitHub. En la segunda PC, clonar una sola vez desde la carpeta donde se guardan los proyectos.

```sh
git clone https://github.com/Diegomed11/F1-simulador.git
cd F1-simulador
git config --local user.name Diegomed11
git config --local user.email 204741475+Diegomed11@users.noreply.github.com
```

Estos ajustes se guardan sólo en ese clon. Para publicar desde la segunda PC, autenticar GitHub con la cuenta `Diegomed11` cuando Git solicite acceso.

**Al comenzar una sesión** en cualquiera de las PCs, ejecutar desde su clon:

```sh
git status -sb
git pull --ff-only origin main
git log -1 --oneline
```

El `pull` corresponde a una copia limpia en `main`. Si el primer comando muestra cambios locales o una rama diferente, inspeccionarlos primero. Si ambas PCs avanzaron por separado, conservar los cambios de ambas y resolver la divergencia antes de continuar. Leer el relevo vigente y abrir el archivo indicado en «Primer paso concreto».

**Al terminar cada bloque de trabajo**, incluso si un hito quedó a medias:

1. Actualizar el relevo al inicio de este README con fecha, avance, archivos relevantes, comando de prueba y resultado, pendientes, bloqueos y **una acción concreta para retomar**. Actualizar los comandos de instalación si cambian dependencias.
2. Revisar `git status -sb` y `git diff`. Agregar por nombre los archivos del proyecto y el README. Mantener fuera las credenciales, entornos virtuales, cachés, `node_modules` y copias temporales de Blender.
3. Revisar `git diff --cached --stat` y la identidad de autor y confirmador con `git var GIT_AUTHOR_IDENT` y `git var GIT_COMMITTER_IDENT`. Ambos deben corresponder a **Diegomed11**, con el correo verificado o noreply de esa cuenta.
4. Hacer un commit descriptivo y ejecutar `git push origin main`. Mantener a **Diegomed11 como único autor** de los commits del proyecto. No añadir firmas de coautoría ni invitar colaboradores.
5. Verificar `git rev-parse HEAD` y `git ls-remote origin refs/heads/main`. Ambos hashes deben coincidir. Si el push falla, informar en qué PC y commit están los cambios locales y resolver la sincronización antes de entregar el relevo a la otra PC.

**Si una sesión termina de golpe**, la otra PC puede recuperar hasta el último commit publicado. Conviene cerrar y subir cada bloque comprobable, incluso dentro de un mismo hito.
