# Tecmo World Cup ’98 v9.3 — cargas reducidas y demo con música hasta el final

Las imágenes **AE CD/MODE** y **AF SAROO** incorporan el transporte comprimido
del programa inicial y de las tablas auxiliares, la reutilización comprobada
de animaciones y del banco SE06, y el bucle de la secuencia musical de la demo.
Ambas están aceptadas en software mediante sus propias capturas de Mednafen.
La prueba de estas imágenes exactas en Saturn, MODE y SAROO físicos queda
pendiente.

**Incidencia física posterior:** el usuario comunica `CODE 00000022 / STAGE
00000032` al aparecer LOADING en CD/MODE. La [v9.4](CONSOLE_V9_4.md) usa un
arranque crudo y registra el alcance de su validación. La aceptación en emulador
de AE/AF no invalida ese fallo observado en el equipo del usuario.

La regla de presentación se mantiene: **un único LOADING durante el arranque
inicial que sustituye Jo Engine**. El attract, la selección, VIEW y el partido
conservan sus pantallas y fundidos originales, sin superposición de carga.

## Discos de esta entrega

| Perfil | Imagen | Archivo de arranque |
| --- | --- | --- |
| CD/MODE, AE | `CD_MODE/TecmoWorldCup98.bin` | `CD_MODE/TecmoWorldCup98.cue` |
| SAROO, AF | `SAROO/TecmoWorldCup98.bin` | `SAROO/TecmoWorldCup98.cue` |

Cada BIN tiene **17.374.224 bytes**, 7.387 sectores MODE1/2352. El CUE apunta
al BIN de la misma carpeta. El cambio de nombre desde `game.bin` del freeze
técnico conserva todos sus bytes.

| Perfil | SHA-256 del BIN |
| --- | --- |
| AE CD/MODE | `cad7f87c6b5b7abaa1ac6e604b328d482ed09e2851d5768b66a44a6a0e65f247` |
| AF SAROO | `a0f4113cb75a5980f7d590414344a3d4b89c9f17aafa15ac5d3d566bace590ce` |

Descomprimir el paquete correspondiente y conservar juntos BIN y CUE. Para
Mednafen se abre el CUE. Para MODE o SAROO se utiliza la carpeta de la imagen
en el flujo habitual del dispositivo. AF se compila con su propio perfil
SAROO; no es una copia renombrada de AE. No se requiere cartucho de expansión
de RAM para el perfil CD/MODE.

## Mejoras medidas y alcance

Los segundos siguientes proceden de grabaciones y contadores del emulador.
No son tiempos de una Saturn física. Las comparaciones separan una operación
de lectura concreta de las transiciones completas.

| Medición | Antes | Después | Diferencia observada |
| --- | ---: | ---: | ---: |
| LOADING inicial, comparación controlada AA → AC | 274 cuadros / 4,571234 s | 190 / 3,169834 s | 84 / 1,401400 s, 30,66 % |
| Negro previo al partido, histórico V CD/MODE → AE | 532 cuadros / 8,875533 s | 380 / 6,339667 s | 152 / 2,535866 s, 28,57 % |
| Negro previo al partido, histórico W SAROO → AF | 534 cuadros / 8,908900 s | 380 / 6,339667 s | 154 / 2,569233 s, 28,84 % |
| Solicitud de recarga MOTION, AD → AE | 158 cuadros; 466.312 bytes útiles | 100 cuadros; 248.728 bytes útiles | 58 cuadros; 217.584 bytes menos |
| Tabla ACCT, antes/después de su transporte comprimido | 70 cuadros; 229.376 bytes | 26 cuadros; 13.024 bytes | 44 cuadros; 112 → 7 sectores |
| Tabla CAPA, antes/después de su transporte comprimido | 15 cuadros; 32.768 bytes | 11 cuadros; 3.400 bytes | 4 cuadros; 16 → 2 sectores |

Los bytes de MOTION de la tabla son bytes útiles copiados, sin el relleno
de sectores. El transporte FIFO completo pasa de **466.944 a 251.904 bytes**:
228 → 123 sectores de 2.048 bytes. No se confunden ambos contadores.

La comparación de arranque AA → AC conserva PROGRAM, KERNEL y runtime
idénticos; cambia su transporte inicial. En ese experimento el negro posterior
al LOADING permaneció en 337 cuadros. **Ese valor no se asigna a AE/AF**:
las grabaciones finales tienen 325 cuadros casi negros, 5,422083 s, entre
la retirada del loader y el primer contorno de Tecmo. En ambos finales el
LOADING completo aparece en el cuadro 707, acaba en 896 y se retira en 897.

V y AE muestran Brasil–Corea, pero son grabaciones, estados de origen y
ejecuciones distintos. W muestra Brasil–Corea y AF Brasil–Estados Unidos.
Por tanto, las diferencias históricas de negro son observaciones de esas
capturas, no experimentos con idénticas entradas ni ahorros atribuibles por
completo a una sola optimización. También difieren los rivales en la ruta
global AD → AE; la medida de MOTION se limita a su solicitud y contenido.

En vídeo, «casi negro» admite hasta 25 píxeles con algún componente RGB mayor
que 12. «Negro estricto» exige todos los componentes ≤12. El tramo final previo
al partido es de 380 cuadros casi negros en ambos perfiles; AF contiene 379
estrictamente negros. Esta distinción evita comparar umbrales distintos.

Evidencia: [arranque](evidence/console_v9_3_20261130/boot_transport_comparison.md),
[tablas](evidence/console_v9_3_20261130/table_transport_comparison.md),
[MOTION](evidence/console_v9_3_20261130/motion_transport_comparison.md),
[vídeo AE](evidence/console_v9_3_20261130/visual_ae/README.md) y
[vídeo AF](evidence/console_v9_3_20261130/visual_af/README.md).

## Cómo se reduce la carga conservando el contenido

`BOOTPG.BIN` transporta el programa inicial mediante JOLZ, el formato que ya
soporta el Jo Engine aportado. El arranque comprueba tamaño lógico y contenido
restaurado. `PROGRAM.BIN` crudo permanece disponible para los lectores
originales por offset. No se modifica el SDK.

`STREAMS.BIN` contiene las tablas ACCT/CAPA y dos tramos de MOTION comprimidos
con TWZ1 y alineados a sectores de 2.048 bytes. Los importadores, destinos y
datos finales se conservan; el transporte incluye comprobaciones de tamaño,
límites y hash. Los auxiliares no sustituyen entradas del catálogo original.

La recarga parcial de MOTION sólo se admite para el nombre, llamante, destino,
tipo, tamaño y capacidad auditados. Antes de escribir se verifica íntegramente
el contenido de los dos tramos residentes que se pretende reutilizar. Si una
precondición no coincide, se toma la lectura completa sin haber escrito. La
ruta aceptada restaura `[0,0x38000)` y `[0x67800,0x74800)` y vuelve a comprobar
el FNV de los **547.512 bytes completos** antes de completar la solicitud.

Una comparación independiente de seis estados finales confirma que esos
547.512 bytes coinciden byte a byte con el MOTION original: partido AE/AF,
partido con dos jugadores AE/AF, regreso con cambio de equipo AE y timeout
AE. Su SHA-256 es
`fa90cc203f727ecca1c07508625c7da18f264bff9b349896569dfbd7d508a24e`.
El puntero publicado en `0x060764f8` coincide con la cabecera en `0x00200008`:
`0x002857f0`. El informe registra una corrección de análisis: una primera
etiqueta leyó por error `0x06076504`, que pertenece al estadio STDM1; la
comparación completa de MOTION siempre fue independiente de ese campo.

Se conserva la reutilización verificada del banco SE06 de 418.364 bytes. La
función FNV alineada es compartida para reducir código sin ampliar reservas.
Los lotes CD pasan de 96 a 128 sectores con el mismo protocolo, el mismo
scratch y comprobaciones de fin/error; permanecen 72 sectores de margen en
el pool de 200 documentado por Sega. La compatibilidad física de ese lote se
debe probar en cada dispositivo.

No se han recortado las esperas originales de confirmación de 60 cuadros:
también acompañan animaciones y un efecto cuya duración completa no estaba
demostrada. No se cuenta su supresión como ahorro de lectura.

## Música de la demo

La secuencia original repite dentro del controlador nativo SCSP. Se restablece
el tempo al repetir y se envía la parada al acabar el montaje o al interrumpirlo
con START. No se sustituye el sistema de sonido por pistas CDDA.

Cada perfil tiene una captura completa con tres períodos de aproximadamente
**59,42 segundos** y una cuarta repetición parcial de unos **3,51 segundos**.
La música continúa después del primer período, hasta el final del montaje:
ya no queda la cola de unos 122,5 segundos sin música detectada en el análisis
anterior. La dispersión de los períodos de una misma captura es menor de
3 milisegundos. Los enlaces conservan aproximadamente **129 milisegundos de
silencio digital**; no se describe el bucle como una unión perfectamente
continua.

Tras el final natural se observa la parada de secuencia 0 y una cola de cero
PCM de 8,06 s en AE y 8,19 s en AF, dentro de las ventanas grabadas. START
durante la demo vuelve al menú y detiene la secuencia. Durante PAUSED el reloj
y los actores se detienen mientras el audio continúa; RESUME lo mantiene.
RETURN TO TITLE y la combinación a título terminan las secuencias.

Los recursos SG_DRV/SE05 BIN/SEQ de ambos ISO coinciden. La SEQ del ISO es
el derivado que incorpora el bucle, no la secuencia original sin modificar.
Las secuencias
derivadas completas se identifican en la memoria SCSP. Los períodos difieren
entre AE/AF como máximo dos muestras PCM, pero los WAV completos no son
idénticos y no se afirma identidad de síntesis ni audición exhaustiva.

**Límite del capturador:** el helper genérico de las dos demos largas devolvió
`helper_exit=1` y `resume_verified=false` por
`source_frame_count_exceeds_short_fresh_boot`. Se conservan esos recibos sin
retocarlos. Una auditoría independiente comprueba copia del estado de origen,
primera muestra observada, traza monótona, código final, duración PCM y
comportamiento: 27 condiciones de identidad/continuidad y 16 de demo por
perfil. Las demos largas se aceptan mediante esa auditoría específica y no
se incluyen artificialmente entre los casos verdes del validador corto.

Detalle y límites: [revisión de audio](evidence/console_v9_3_20261130/audio_review.md).

## Validación de estas imágenes

| Comprobación | AE CD/MODE | AF SAROO |
| --- | ---: | ---: |
| Capturas con identidad y procedencia verificadas | 27 | 20 |
| Casos de controles: pausa, mantener pausa, Resume, título, combinación, P2, doble selección | 7 correctos | 7 correctos |
| Demo completa: identidad/continuidad independiente | 27/27 | 27/27 |
| Demo completa: condiciones de comportamiento | 16/16 | 16/16 |
| Casos breves de audio/controles | 6/6 | 6/6 |
| Cuadros decodificados y cotejados con hashes RGB previos | 4.348 | 4.367 |
| Insignia fija del marcador sin desplazamiento vertical | 71 cuadros | 78 cuadros |
| Fin del kernel; margen hasta `0x06003d00` | `0x06003ccc`; 52 bytes | `0x06003cc8`; 56 bytes |
| Fin del runtime; margen hasta `0x002f7000` | `0x002f6fe4`; 28 bytes | `0x002f6fe4`; 28 bytes |

Los dos endpoints de BIOS muestran el reproductor de CD de Saturn después
de la combinación desde el título. No se exige continuidad nativa del juego
después de ese reset. El césped, las bandas y las líneas se ven en las muestras
de presentación y saque. La medida del marcador describe esas ventanas del
framebuffer, no sincronismo físico ni un partido entero.

Ambos perfiles llegan al estado de partido con P1/P2 activos. AE añade un
regreso al título, nueva partida, cambio de equipo y llegada al partido, y
otra ruta que deja agotar el tiempo de selección. No se atribuyen estas dos
rutas adicionales a AF.

Pasan los **52 grupos de contratos de host**. La búsqueda general adicional
ejecutó 220 pruebas: 213 correctas y 7 errores porque falta el fixture histórico
`prototypes/boot_transfer/full_timing_build` (`combined.elf`, `kernel.bin`,
`transfer.bin`). No se oculta esa ausencia ni se declara verde toda esa
búsqueda. Los artefactos enlazados de AE/AF tienen su propia validación.

Cada freeze sella 194 entradas y 110 archivos fuente, incluido su header
generado propio. Las fuentes se cotejan con el commit de entrega al empaquetar;
el valor `local_git_base` de un freeze describe cuándo se tomó y no se reescribe
para simular que nació de un commit posterior. El paquete conserva identidades
de los discos, fuentes, informes y CUE renombrado.

## Funciones conservadas y controles

START desde el título abre New Game / Options, sin monedas ni créditos.
Options conserva dificultad, duración, V-Goal, penaltis, CRT Adjust y guardado
en memoria interna. Durante el partido, START del jugador activo abre PAUSED;
RESUME continúa y RETURN TO TITLE vuelve al título. `A+B+C+START` vuelve al
título; hay que soltar y repetir desde allí para entrar en BIOS. START de P2
permite incorporarse y el aviso P2 Press Start permanece amarillo/naranja.

La edición y restauración en frío de todas las opciones se documentó en
versiones anteriores. Esta entrega preserva esas funciones, pero no presenta
una nueva repetición exhaustiva de todas sus combinaciones.

## Pendientes reales

- Comprobar estas dos imágenes exactas en Saturn/MODE y SAROO, incluyendo
  señal de vídeo, césped, audio, controles y tiempos reales.
- Persisten 5,42 s casi negros tras el loader y 6,34 s antes del partido en
  las capturas revisadas. La entrada menú → selector contiene unos 7,46 s
  casi negros. Las cargas se han reducido, no eliminado.
- Persiste una franja blanca derecha de un cuadro antes del LOADING,
  cuadro 686. Su hash RGB coincide con v9.2; su causa sigue sin establecerse.
- Falta un partido simultáneo completo con revisión visual de toda su
  duración, todos los estadios y una comparación auditiva de todo el repertorio
  con el arcade. No hay vídeo sincronizado en las demos largas de audio.
- La primera publicación fue bloqueada por la revisión automática. Con la
  autorización posterior se publicó `310cdf023f8d716f3de919aa61691ceacb5b52b1`,
  cuyo árbol coincide exactamente con el checkpoint local. El bundle y el
  parche históricos siguen conservados; véase [RECUPERAR](RECUPERAR.md).

## Reconstrucción

Preparar originales, SDK y herramientas como explica [RECUPERAR](RECUPERAR.md).
Desde la raíz del repositorio:

```bash
python3 native_cd_r03/original_boot/build_original.py \
  --retail-handoff --config634 --game-adapters --native-input \
  --native-backup --rtc-io-rebase --compact-diagnostics \
  --start-edge-latch --action-edge-latch --timing-full \
  --transient-boot --input-before-intback --console-mode \
  --console-cd-compression --console-kit-cache \
  --console-audio-reuse --console-demo-loop
```

Para SAROO, añadir `--saroo`. Congelar cada perfil antes de compilar el
siguiente. No ampliar los límites del linker para resolver futuros problemas
de espacio: ahora quedan sólo 28 bytes libres en el runtime. Las marcas de
tiempo ISO pueden cambiar el SHA del disco reconstruido; un disco con otro
hash requiere capturas propias. Para recuperar las ejecuciones aquí descritas
se emplean los freezes exactos del respaldo, sin recompilarlos ni modificar
sus recibos.

El [índice de evidencia](evidence/console_v9_3_20261130/README.md) reúne
aceptaciones, métodos, correcciones de análisis y límites.
