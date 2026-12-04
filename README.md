# PitWall · Simulador de estrategia de Fórmula 1

Proyecto de **Simulación Básica** de [Diegomed11](https://github.com/Diegomed11). El usuario dirige una carrera desde el muro de boxes. Decide en qué vuelta parar y qué neumático montar. Puede ver la decisión en un circuito 3D y repetir el experimento en miles de futuros posibles para saber con qué frecuencia la decisión le conviene.

## Relevo vigente entre PCs

| Dato | Estado al 3 de diciembre de 2026 |
|---|---|
| Etapa | **Hito 4 en curso. Circuito y carril de pits disponibles.** |
| Disponible | [Circuito editable](assets/blender/circuito.blend) y [modelo web](web/public/models/circuito.glb). El muro del hito 3 sigue ofreciendo la carrera interactiva y la comparación Monte Carlo. |
| Cómo comprobar este punto | Abrir el original en Blender 5.3 o importar el GLB en una escena vacía. Con Next.js en marcha, el archivo se sirve en `/models/circuito.glb`. |
| Pruebas del bloque | Se reabrió el original, se importó y renderizó el GLB y se verificaron sus mallas de pista, el cierre de las rutas y la coincidencia de los tres marcadores de pits. El GLB es autocontenido (194 168 bytes). El hito 3 registró 17 pruebas de Python, 4 de integración y la compilación de Next.js aprobadas. |
| Primer paso en la otra PC | Modelar el monoplaza y probarlo en la web con una vuelta completada del historial. Usar las rutas del circuito descritas abajo. |
| Integración pendiente | Reproducir los tres sectores con las duraciones de `sectores_s`, desviar el auto cuando `monta_al_final` tenga valor y detenerlo en el punto de servicio. Verificar que la vuelta dura `tiempo_s` a velocidad 1×, incluidos tránsito y servicio, y que cambiar la velocidad sólo altera la animación. |
| Bloqueos conocidos | Ninguno para continuar con el monoplaza. |

**Para retomar en una sesión nueva**, abre la carpeta del repositorio y escribe «Retoma PitWall desde el relevo del README». El relevo anterior describe el trabajo disponible en la rama compartida. El historial de Git permite consultar relevos anteriores.

## Arrancar el muro de boxes

Entorno comprobado en Windows con Python 3.14, Node.js 24 y npm 11. Desde la raíz del clon, instalar las dependencias la primera vez en esa PC. Si ya existe `.venv`, comenzar en el segundo comando para añadir FastAPI y Uvicorn.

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

Abrir el [muro local](http://127.0.0.1:3000). Una pestaña nueva carga la vuelta 18 de referencia. **Comparar paradas** evalúa ambas opciones antes de tomar la decisión. **Entrar a pits** registra la orden al final de la vuelta y **Seguir en pista** avanza con el mismo juego. La pestaña conserva la carrera al recargar. **Configurar carrera** permite empezar desde la salida o volver al caso de referencia.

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

En la vuelta 18 de una carrera de 30 vueltas, la pista empieza a mojarse. El piloto lleva neumáticos de seco. La clase elige entre entrar a pits al final de esa vuelta y esperar dos vueltas antes de montar intermedios. Al terminar, la pantalla muestra los segundos ganados o perdidos frente a la alternativa. Luego se vuelve a la vuelta 18 y se generan otros futuros compatibles con lo que el estratega sabía entonces.

**Pregunta experimental.** A partir del mismo estado de carrera, ¿qué estrategia reduce el tiempo esperado hasta la meta y con qué frecuencia resulta más rápida que la otra?

La primera versión tendrá un circuito ficticio con tres sectores y un carril de pits, un monoplaza, un rival de referencia y dos tipos de neumáticos. La cámara podrá seguir al auto y el usuario podrá pausar o avanzar una vuelta para decidir. La conducción manual queda como ampliación si el calendario lo permite. Los parámetros iniciales serán didácticos y cada uno tendrá unidad y justificación. El proyecto se inspira en el uso de simulación de estrategia que describe [Aston Martin F1](https://www.astonmartinf1.com/api/news/feature/strategically-speaking-f1-strategy-explained-with-tom-mccullough).

## Modelo de carrera

La unidad del reloj del modelo será la **vuelta** y los tiempos de rendimiento se expresarán en **segundos**. En cada vuelta el estratega observa el estado, decide si entrará a pits al final, se calculan los tres sectores con el juego actual y se aplica el costo de la parada si corresponde. El juego nuevo se usa desde la vuelta siguiente. Después se actualiza la condición de pista. Esa secuencia impide que una decisión use información del futuro.

| Tema de la materia | Implementación propuesta | Cómo comprobarla |
|---|---|---|
| Cadena de Markov | La pista pasa entre seca, húmeda y mojada una vez por vuelta. La fila del estado actual en una matriz determina el siguiente estado. | Cada fila suma 1. Con la matriz identidad la pista permanece en su estado inicial. En corridas largas se pueden comparar las frecuencias observadas con las filas de la matriz. |
| Proceso de Poisson | En un tramo de Δ vueltas, el número de incidentes externos sigue Poisson(λΔ). λ se mide en incidentes por vuelta. Los tramos disjuntos son independientes en el escenario básico. La gravedad sorteada determina si existe una neutralización. | Con λ = 0 nunca hay incidentes. En muchas carreras de V vueltas, el promedio debe acercarse a λV. |
| Variables aleatorias | Variación del ritmo por sector, tiempo detenido en pits y gravedad de cada incidente. Para comenzar, una distribución triangular positiva para el servicio en pits y una categórica para gravedad. | Documentar unidades, límites y parámetros. Comprobar que los tiempos resulten positivos y las probabilidades sumen 1. |
| Monte Carlo | Generar muchos futuros desde el mismo estado observado y evaluar ambas estrategias en cada uno. | Repetir con la misma semilla para reproducir el resultado. Comparar una estrategia consigo misma debe dar una diferencia de cero en todos los pares. |

El tiempo de una vuelta suma los tres sectores, el efecto del compuesto y su desgaste, la penalización por pista, los efectos de incidentes y, si hay parada, el tránsito por pits más el servicio. El desgaste se reinicia al cambiar el juego. En una neutralización se ajustan el ritmo de pista y la pérdida relativa de parar según parámetros documentados.

**Comparación justa.** Para cada repetición, Python generará de antemano la pista y los incidentes compartidos por ambas alternativas. Usará muestras de ritmo emparejadas por auto, vuelta y sector, y de servicio por número de parada. Así, pedir una parada extra no cambia por accidente la secuencia de lluvia del otro escenario. Las decisiones sólo reciben lo observado hasta esa vuelta. Cada repetición usa un futuro independiente.

El informe mostrará la diferencia emparejada **Δ = tiempo A − tiempo B** en segundos. Un valor negativo favorece A. Se reportarán la diferencia media con un intervalo de confianza del 95 %, la proporción de pares donde gana cada alternativa y los empates. Una gráfica de los valores de Δ mostrará el riesgo que oculta la media. Se guardarán la semilla, los parámetros, la versión del modelo y el número de repeticiones para reproducir el experimento.

## Python, Next.js y Blender

| Pieza | Qué se construirá |
|---|---|
| Python · NumPy y FastAPI | Un motor independiente de la interfaz. El modo carrera devuelve eventos y tiempos por sector. El modo experimento usa el mismo cálculo y devuelve resultados agregados. |
| Next.js · TypeScript y React Three Fiber | El muro de boxes con vista del circuito, tiempos, condición de pista, neumáticos, botones de decisión y resultados. Los autos recorren la pista en el tiempo calculado por Python. Cambiar la velocidad de reproducción sólo afecta a la animación. |
| Blender | Diseño del circuito, boxes, monoplaza y materiales. Se conserva el archivo editable `.blend` y se exporta un `.glb` ligero para la web. Nombres estables para sectores, entrada de pits y piezas que se seleccionen en pantalla. |
| Grafo de conocimiento · RDFLib | Una ontología pequeña define Auto, JuegoDeNeumáticos, Compuesto, CondiciónDePista, Vuelta y Parada. El grafo relaciona los objetos de la carrera mediante relaciones como `usaJuego`, `tieneCompuesto` y `adecuadoPara`. |

Una consulta que justifica el grafo es **«¿Qué compuesto disponible es compatible con la condición observada y cuál lleva el auto?»**. Al seleccionar la vuelta, la interfaz puede mostrar el camino desde el auto hasta el compuesto y la condición. El resultado Monte Carlo agrega la diferencia de tiempo estimada entre parar y seguir. Esto permite distinguir la explicación sobre compatibilidad de la evidencia estadística sobre rendimiento.

El motor, la API y las pruebas de Python están en `backend/`. La interfaz y sus pruebas de integración están en `web/`. El hito 4 guarda los originales en `assets/blender/` y sus modelos exportados en `web/public/models/`.

### Rutas del circuito para la reproducción 3D

Las mallas visibles se llaman `Sector_1`, `Sector_2`, `Sector_3` y `Carril_Pits`. En el GLB, los nodos `Ruta_S1`, `Ruta_S2`, `Ruta_S3` y `Ruta_Pits` contienen la propiedad extra `puntos_gltf`. Three.js la expone en `node.userData.puntos_gltf`. Leer el arreglo de tres en tres como coordenadas de escena `(x, y, z)` en metros, con Y hacia arriba y los puntos ordenados en sentido de carrera. Los extremos consecutivos coinciden. Para recorrer un sector a ritmo uniforme, interpolar por distancia acumulada entre puntos.

En una vuelta con parada, seguir el sector 3 hasta `Entrada_Pits`, tomar `Ruta_Pits`, detenerse en `Servicio_Pits` y terminar en `Salida_Pits`, que coincide con el inicio del sector 1. Para reexportar el original como glTF binario, activar **Custom Properties** y mantener la conversión **+Y Up**. Si se modifica el trazado, actualizar también los puntos de las rutas y comprobar sus uniones.

## Plan por entregables

| Hito | Entrega | Se considera terminado cuando… |
|---|---|---|
| 1 · Una carrera en Python | Una carrera por consola con pista Markov, incidentes Poisson, variación de ritmo, desgaste y una estrategia fija de parada. | Imprime vuelta, pista, compuesto, edad del juego, incidentes y tiempos. Se comprueban la repetición con semilla fija, λ = 0, matriz identidad y cambio de neumáticos al final de la vuelta. |
| 2 · Experimento Monte Carlo | Comparar entrar ahora y esperar dos vueltas desde un punto guardado. | Se exportan resultados emparejados y parámetros. La comparación de estrategias idénticas da cero y una corrida guardada se puede reproducir. |
| 3 · Muro de boxes web | Conectar Next.js con Python, configurar la carrera, avanzar, parar y consultar resultados. | Una decisión tomada en el navegador cambia los siguientes registros y coincide con el motor de consola para las mismas entradas. Hay instrucciones de arranque verificadas. |
| 4 · Circuito 3D | Modelar el auto, la pista y los pits en Blender e integrar los GLB. | El auto pasa por los sectores según sus tiempos, entra por el carril de pits cuando corresponde y la reproducción conserva los resultados al cambiar de velocidad. |
| 5 · Explicación | Añadir la ontología y la consulta por vuelta. | Se puede seleccionar una decisión y ver compuesto, condición y relaciones que respaldan la explicación junto al resultado simulado. |
| 6 · Entrega académica | Preparar una demostración reproducible y un reporte de supuestos, validaciones y resultados. | Desde la segunda PC se instala con las instrucciones del repositorio, se reproduce la carrera de ejemplo y se obtiene el mismo resultado con la configuración guardada. |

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
