# V9 — carga, selección y controles de consola

> Historial del build M. La revisión vigente de cargas y distribución CD/MODE–SAROO está en [CONSOLE_V9_1.md](CONSOLE_V9_1.md).

La entrega v9 continúa el menú de consola de v8 e incorpora compresión sin
pérdida, una caché temporal de equipaciones, pantallas de carga con progreso,
pausa y regreso al título/BIOS. El juego sigue usando la memoria normal de
Saturn, sin cartucho de expansión.

La identidad exacta del disco y la aceptación final se registran en
`evidence/console_v9_20261130/`. Las mediciones corresponden a Mednafen con la
BIOS aportada y cartucho RAM desactivado. La confirmación del usuario sobre
una entrega anterior en Saturn no se atribuye a esta imagen nueva.

## Identidad y aceptación final

BIN M: **16.595.712 bytes**, SHA-256
`1b2beab775605147d1bc5f59034cb6f059aaddcf714a0339cfc5f9ffa6d725e8`.
La [revisión independiente](evidence/console_v9_20261130/README.md) pasa
20 ejecuciones, 12 casos de controles y la comparación de las 98 fuentes
consumidas. Kernel y runtime quedan dentro de sus reservas, con 12 y
20 bytes libres respectivamente.

| Medida observada en Mednafen | Base raw | V9 M |
| --- | ---: | ---: |
| Confirmar New Game → selector listo | 577 frames / 9,63 s | 533 frames / 8,89 s |
| Confirmar equipo → vista lista | 677 frames / 11,29 s | 635 frames / 10,59 s |
| Primera lectura de la equipación medida | 21 frames / 0,35 s | 18 frames / 0,30 s |
| Repetir esa equipación reciente | 21 frames / 0,35 s | 2 frames / 0,03 s |

El [informe de rendimiento](evidence/console_v9_20261130/performance_review.json)
conserva las secuencias y el límite de comparación: raw usa los recursos de
rival 1 y M los de rival 7. En la transición a vista hay 1.984 bytes originales
de diferencia. Los tiempos globales son observaciones comparables, no un
porcentaje causal con todos los equipos idénticos. La prueba del acierto de
caché sí compara el mismo recurso, 55.668 bytes y el mismo FNV, sin incremento
de ninguna de las métricas de CD comprobadas.

## Qué cambia

### Lectura de recursos y selección

El lector conserva los lotes de hasta 96 sectores y añade un índice compacto
para los nombres de recursos conocidos. Los nombres desconocidos conservan
la búsqueda normal. Se validan el directorio completo y los tamaños antes
de publicar el índice; el lector sigue comprobando destinos, capacidad y
errores de CD.

La compresión se aplica a 83 recursos cuyo destino es RAM de trabajo y cuyo
tamaño comprimido resulta menor. El audio y los destinos de vídeo mantienen
su representación original. Las 234 fuentes originales suman 15.012.360
bytes; el almacenamiento elegido para el CD suma 12.758.580 bytes. La
verificación del disco descomprime los archivos y los compara con los
originales. No se reducen texturas, animaciones ni modelos.

El selector conserva hasta tres equipaciones recientes. Cuando vuelve a
solicitar una de ellas en el bucle de selección individual de P1 o P2, comprueba su contenido
y la recupera de RAM. La primera visita sigue necesitando leer el recurso;
no se afirma que todos los equipos estén precargados. La caché se invalida
al abandonar su contexto y no reserva permanentemente esa memoria durante
el partido. Véase [la auditoría de memoria del selector](../native_cd_r03/original_boot/console/SELECTOR_MEMORY.md).
La selección simultánea de ambos jugadores conserva la lectura normal:
su contexto de tareas no usa esta reserva temporal.

La espera central del cartel VS baja de 210 a 60 periodos. Se mantienen su
entrada y su salida; el recorte de ese tramo fijo es de 150 periodos, unos
2,5 segundos a 59,94 Hz. Las comparaciones recientes contra la base sin
compresión ya incluyen esta reducción en ambos lados y no la contabilizan
otra vez.

### Pantallas de carga

El arranque muestra un panel azul oscuro con texto arcade dorado y naranja,
`LOADING`, `PLEASE WAIT` y una barra segmentada. Sustituye la pantalla técnica
de Jo Engine. Dentro del programa original se reutiliza su tipografía para
las cargas nativas.

La barra responde a los bytes procesados. En el motor original puede volver
a empezar cuando comienza otro recurso: no es un porcentaje global del
partido ni una animación gobernada sólo por tiempo. La pantalla se activa
también durante la preparación de la transición de VIEW al campo, antes de
la primera lectura, para cubrir el hueco negro que precedía al panel.

La inicialización de vídeo del programa original aún deja un intervalo
breve antes del primer VBlank en que es seguro dibujar. Los informes de
vídeo conservan ese intervalo y los fundidos de escena: no se declaran cero
fotogramas negros en toda la ejecución.

### Entrada de P2, pausa y regreso

Durante una partida de un jugador se muestra **P2 Press Start** en
amarillo/naranja, con el parpadeo del juego. El aviso equivalente de P1 se
usa cuando sólo está activo P2. Start de un jugador todavía inactivo
conserva el flujo de incorporación del arcade.

| Situación | Entrada | Resultado |
| --- | --- | --- |
| Partido, jugador activo | Start | Abre la pausa |
| Pausa | Arriba/abajo | Cambia entre RESUME y RETURN TO TITLE |
| Pausa, RESUME seleccionado | A o Start | Continúa el partido al soltar el botón |
| Pausa | B | Continúa el partido |
| Pausa, RETURN TO TITLE seleccionado | A o Start | Regresa al título |
| Juego | A+B+C+Start en el mismo mando | Regresa al título |
| Título | Soltar el acorde anterior y volver a pulsar A+B+C+Start | Sale al reproductor CD de la BIOS Saturn |

La pausa detiene el planificador del juego y su reloj, mientras el VBlank
continúa leyendo los mandos. El regreso al título realiza la limpieza de
tareas y cierra únicamente los intervalos de sesión que seguían abiertos.
El acorde queda bloqueado hasta liberar los botones, evitando que una
pulsación mantenida atraviese el título y salga también a la BIOS.

El inicio de P2 desde una partida conserva temporalmente una marca nativa
de partido durante la vuelta al selector. La pausa exige además que esté
vivo el controlador de partido, para que Start en ese selector mantenga su
función de selección. El control también cubre la fase de retirada de la
tarea, en la que su dirección antigua permanece en memoria.

## Qué se conserva de v8

Se mantienen New Game / Options, el comienzo sin monedas, Difficulty,
Play Time, Extra Time / V-Goal, Penalty Shootout, CRT Adjust, Default y
Save & Exit. El formato de opciones `TWC98OPTION` sigue siendo compatible.
Las pruebas históricas de guardado en frío y de partido completo de v8
permanecen identificadas como v8; no se presentan como pruebas nuevas de v9.

## Decisiones de memoria

El kernel sigue dentro de `0x06000d00..0x06003d00`. La ventana ST-V privada
y las reservas de ACCT, CAPA y la cola de paleta no se amplían ni se pisan.
El runtime continúa en `0x002f6648..0x002f7000`. Las zonas reutilizadas en
el programa original se comprueban contra el EPR y sus referencias antes
de generar el disco.

Se investigó reutilizar el banco `SE_06.BIN` tras comprobar su contenido
residente. Las pruebas de comportamiento del prototipo pasaron, pero su
integración excedió la reserva del motor. **Esa reutilización de audio no
forma parte del BIN de entrega.** Se conservan sus análisis y el rechazo
del enlace para continuar el trabajo sin confundirlo con una función activa.

## Paquete y recuperación

El paquete completo contiene:

- `MODE/game.bin` y `MODE/game.cue`: la pareja de archivos para cargar el juego.
- `build/`: la imagen congelada, ejecutables, mapas, manifiestos y fuentes
  efectivamente consumidas por la compilación.
- `source/`: el código del commit publicado, comprobado contra esas fuentes.
- `verification/`: aceptación, capturas, estados, entradas, mediciones y
  comprobaciones de la entrega; las comparaciones históricas se identifican.
- `MANIFEST.json`: tamaños y SHA-256 de los miembros del paquete.

Mantener `game.bin` y `game.cue` juntos y con esos nombres: el CUE referencia
el BIN por su nombre. Las ROM originales, la BIOS y el SDK distribuido se
siguen aportando por separado para reconstruir desde fuente. Véase
[RECUPERAR.md](RECUPERAR.md).

La aceptación exige el mismo BIN en el arranque y en todas sus continuaciones,
los bytes exactos de kernel/runtime, entradas de mando registradas y revisión
de imágenes. La salida a BIOS es un final explícito de la cadena nativa; no
se exige que el juego siga ejecutándose después de ese reinicio.

Quedan fuera del alcance de la aceptación del emulador la prueba de esta
imagen exacta en Saturn/MODE, sus tiempos de lectura físicos y una partida
completa de dos jugadores hasta el resultado final.
