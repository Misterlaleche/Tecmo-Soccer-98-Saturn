# Estado de continuidad — 30 de noviembre de 2026

## Entrega v9.4 — dos imágenes aceptadas en emulador

El usuario comunica que v9.3 CD/MODE parpadea al aparecer LOADING con
`CODE 00000022 / STAGE 00000032 / FLAGS 00000000`. Se aisló la etapa de tamaño
lógico después de abrir BOOTPG, con kernel instalado y sin entrar al juego.
La causa física exacta y el parpadeo sostenido siguen sin estar demostrados.

La v9.4 arranca desde PROGRAM crudo con tamaño y FNV completos, conserva la
compresión TWZ1/TWZ2 del juego y amplía el panel de error con tamaño/cabecera.
JOLZ requiere la opción diagnóstica explícita `--console-boot-jolz`.
La exposición de la franja inicial se aisló mediante un cambio de un byte
en AE: el encendido prematuro de Jo. El nuevo core derivado espera hasta que
el loader está listo y conserva la visibilidad de errores tempranos.

- CD/MODE: `d878419782d9e7825c4d7cfcb44c3ff43be9a65bc13e7e98d2452d3a20f97d92`.
- SAROO: `8d55d7501aeff13e4cad70b66389bf4ef2cda864f4c82fd7fdb9b9aba6e5e5d4`.

Cada BIN tiene 16.607.472 bytes. Los freezes son inmutables: 200 entradas,
113 fuentes y cabecera propia. El suplemento vincula la dependencia host
`audit_disc.py` omitida en esos inventarios; los siguientes freezes la incluyen.
Kernel CD `0x06003cf8` (8 libres), SAROO `0x06003cf4` (12 libres), runtime
`0x002f6ffc` (4 libres). No ampliar las reservas.

Pasaron 55 grupos de host y 20 capturas por imagen, siete controles, BIOS con
píxeles propios y comparación completa de MOTION en seis estados. La revisión
abarca 7.968 fotogramas de ocho vídeos: ningún fotograma de franja inicial y
ningún LOADING posterior al bootstrap. Se conservan todos los recibos de
intentos rechazados; se aceptaron reintentos nuevos, sin retocar sus flags.

Ambos perfiles miden 4,954950 s casi negros tras LOADING, 7,123783 s entre menú
y selector y 5,972634 s antes del partido. El LOADING crudo dura 4,571234 s;
el primer Tecmo aparece 0,934267 s después de AE/AF. Los negros se acortan,
pero no desaparecen. Los vídeos finales de partido muestran Brasil–Estados
Unidos (CD) y Brasil–Escocia (SAROO): las comparaciones globales conservan
esa diferencia de ruta. Las demos breves nuevas no acreditan toda la demo
larga ni audición exhaustiva.

[Guía v9.4](CONSOLE_V9_4.md) y
[evidencia](evidence/console_v9_4_20261130/README.md) contienen identidades,
medidas, pruebas y límites. Siguiente paso: probar el CD/MODE exacto en la
Saturn/MODE afectada y, si vuelve a fallar, capturar el panel ampliado completo.
La rama de fuente de esta entrega es `perf/v9-4-loading`.

## Cierre v9.3 — AE CD/MODE y AF SAROO

Las dos imágenes finales están aceptadas en software y preparadas para
ensayo físico. [CONSOLE_V9_3](CONSOLE_V9_3.md) y el
[índice de evidencia](evidence/console_v9_3_20261130/README.md) reúnen los
cambios, sus resultados y los límites. Los binarios exactos son:

- AE CD/MODE: `cad7f87c6b5b7abaa1ac6e604b328d482ed09e2851d5768b66a44a6a0e65f247`.
- AF SAROO: `a0f4113cb75a5980f7d590414344a3d4b89c9f17aafa15ac5d3d566bace590ce`.

Cada BIN tiene 17.374.224 bytes. Ambos se llaman `TecmoWorldCup98.bin` /
`.cue`, en carpetas separadas. Los freezes mantienen sus nombres técnicos e
inventarios originales: 194 entradas y 110 fuentes cada uno. El kernel acaba
en `0x06003ccc` (AE) / `0x06003cc8` (AF); runtime en `0x002f6fe4`, con sólo
28 bytes libres. No ampliar estas reservas en el siguiente trabajo.

Se integran BOOTPG JOLZ, tablas ACCT/CAPA TWZ1, reutilización MOTION guardada
por hashes completos, lotes CD de 128 sectores, reutilización SE06 y
bucle/parada nativos de la demo. Se mantienen las esperas originales de confirmación de 60 cuadros.
La comparación controlada del transporte inicial ahorra 84 cuadros/1,4014 s;
la solicitud MOTION pasa de 158 a 100 cuadros y de 466.312 a 248.728 bytes
útiles copiados, sin relleno de sectores, con los 547.512 bytes finales
idénticos al original. El FIFO pasa de 228 a 123 sectores. Las grabaciones finales
miden LOADING de 3,169834 s, negro posterior de 5,422083 s y negro previo
al partido de 6,339667 s. Las comparaciones globales con v9.2 son históricas, no A/B con
idénticas entradas; la guía distingue V/AE y W/AF.

Pasaron 52 grupos de host, identidad 27/20, siete controles por perfil,
demo con 27 + 16 condiciones y seis casos breves de audio por perfil. La
música sigue más allá de 59,42 s y acaba con el montaje; los enlaces tienen unos 129 ms de
silencio. Los helpers largos conservaron su rechazo heurístico y se validaron
por auditoría independiente, sin retocar recibos. La búsqueda adicional de
220 pruebas conserva siete errores por fixture histórico ausente.

Se revisaron césped, líneas, marcador, loader inicial completo y BIOS. AE y
AF alcanzan estado de partido con P1/P2 activos; AE además cubre nueva partida
con cambio de equipo y timeout. No es una prueba de un partido completo
de dos jugadores ni de todos los estadios. Persisten la franja blanca previa de un cuadro y los
negros indicados. Falta prueba de vídeo/audio/tiempos en hardware real.

La primera publicación fue rechazada por la revisión automática. Después,
el usuario autorizó expresamente subir el checkpoint. La conexión autenticada
publicó `310cdf023f8d716f3de919aa61691ceacb5b52b1`, cuyo árbol
`6c5f4f16c2408f57dc833317e80d0a6d621c6d47` coincide exactamente con el local
`c62f8aa92ba1280f101035ec45c86b5ee19fb617`. La identidad del commit cambia
por los metadatos de publicación; las fuentes no cambian. El bundle incremental
histórico desde `ee69ea8`, el parche y los freezes siguen conservados.

Siguiente comprobación útil: ensayo de estas dos imágenes exactas en el
hardware del usuario y contraste auditivo de eventos concretos con el arcade.

## Historial: trabajo v9.3 recuperado antes del cierre

El entorno vuelve a responder. Se han conservado las fuentes con reutilización
verificada de SE_06, FNV con lecturas alineadas, bucle nativo de la música de
demo con corrección de tempo y parada al finalizar. AB SAROO conserva exactamente
el BIN `b3e70393291b5bca14dc1e2fddc0526d1326a1f0ef306a2afcc935682c622ad6`;
se ha congelado de nuevo fuera de temporales antes de seguir.

La comparación histórica AA/v9.2, con los mismos equipos y recursos, midió
533→489, 635→507 y 562→518 frames en entrada a selección, selección→VIEW
y VIEW→controlador de partido. Las capturas raw en `/tmp` se perdieron en
la segunda caída; sus informes permanecen como evidencia histórica, sin
reasignarlos a imágenes reconstruidas. Véase
[evidencia recuperada](evidence/console_v9_3_20261130_preopt/README.md).

**En ese punto aún no había entrega v9.3 final aceptada.** El usuario pide ampliar estos ahorros.
Siguiente trabajo: localizar y reducir los costes de transporte/lectura y
procesamiento restantes; cerrar el análisis de audio AA conservado y validar
las imágenes finales nuevas, incluido vídeo, césped, controles y demo.
La regla sigue siendo LOADING sólo durante el arranque inicial.

## Revisión adicional de audio — entorno operativo e imágenes recuperadas

El entorno ha vuelto a ejecutar GCC SH-2 y Mednafen. V CD/MODE y W SAROO se
han recuperado **byte a byte**, con los mismos hashes de BIN/ISO de v9.2.
La recompilación V reproduce sus cinco payloads; W conserva sus artefactos.
No hay cambios nuevos de producción durante esta revisión de audio.

La [revisión de audio](AUDIO_V9_2.md) documenta 31 condiciones estáticas,
13 recursos originales completos, 54 comprobaciones dentro de los discos,
28 checkpoints nuevos con sonido activado y diez comparaciones PCM MOV/WAV
idénticas. Hay señal en selección, partido, pausa y Resume. La pausa detiene
reloj/actores y deja continuar el sonido; el tramo final de retorno al título
queda en silencio. Pasan cuatro casos nuevos de control por perfil.

No se certifica la corrección auditiva de cada música, voz o efecto, ni audio
físico. Los tramos de título medidos son silenciosos; se conserva ese resultado
sin suponer una avería o una reproducción correcta. La etiqueta histórica
`sound_task` de task12 no es evidencia SCSP: corresponde a salidas IOGA.

Los paquetes individuales conservan `TecmoWorldCup98.bin` / `.cue`, separados
por `CD_MODE` y `SAROO`. El completo añade fuentes, freezes y la evidencia
nueva. Siguiente paso real: comprobar en Saturn/MODE y SAROO la señal física,
el césped y la salida de audio, y contrastar repertorio/eventos con el arcade.
La [evidencia de audio](evidence/audio_v9_2_20261130/README.md) mantiene esa
separación respecto a la aceptación visual anterior y a la incidencia v9.1.

## Vídeo v9.2 — CD/MODE V y SAROO W verificados en software

El usuario ha comunicado en Saturn/MODE una pantalla inicial mal representada,
un segundo LOADING distinto, temblor vertical y ausencia de césped con la entrega
v9.1 N. Esa entrega queda **retirada como recomendación vigente**. Sus resultados
anteriores de emulación son históricos y no acreditan estabilidad física.

La [guía v9.2](CONSOLE_V9_2.md) y su
[índice de evidencia](evidence/console_v9_2_20261130/README.md) describen las
imágenes nuevas. La regla actual es **un único LOADING del bootstrap que
sustituye Jo Engine**. No hay loader nativo en attract, selector, VIEW ni antes
del partido. Se han retirado el renderer y sus cinco hooks de modo/vista.
El bitmap se dibuja con el display ya apagado en VBlank, se publica completo
y se retira durante el reset de handoff, antes de liberar interrupciones y
de inicializar el vídeo original. Se conservan compresión de 83 recursos,
caché de equipaciones, pausa, P2, regresos a título/BIOS y CRT.

Se ha probado que el renderer anterior escribía temporalmente TVMD=0 en cada
tick, borrando los bits de resolución/entrelazado, y BGON=1, ocultando RBG0.
La relación de esas escrituras con el temblor y el césped ausente comunicados
en hardware sigue siendo una hipótesis. La corrección elimina ese mecanismo,
pero la señal física de Saturn/MODE y SAROO aún no se ha probado.

| Comprobación de v9.2 | CD/MODE V | SAROO W |
| --- | --- | --- |
| Identidad de disco, origen y estado | 17/17 PASS | 17/17 PASS |
| Auditoría nativa de vídeo | 16 estados PASS | 16 estados PASS |
| Pausa, Resume, menú a título, combinación a título, entrada P2 y selección doble | 6 casos PASS | 6 casos PASS |
| Combinación desde título a BIOS | Reproductor de CD de Saturn inspeccionado | Reproductor de CD de Saturn inspeccionado |
| Primer LOADING visible | Diseño completo desde el fotograma 707; único | Diseño completo desde el fotograma 707; único |
| Inicio de partido de un jugador | Césped texturado y líneas visibles | Césped texturado y líneas visibles |
| Alineación vertical del distintivo fijo del marcador | 73 fotogramas, desplazamiento 0 px | 67 fotogramas, desplazamiento 0 px |

Pasan **43 grupos de host** y seis comprobaciones de disposición/enlace por
candidato. Cada freeze verifica 174 entradas y 99 fuentes: las mismas 98
fuentes no generadas más su header derivado propio. Los BIN miden 16.595.712
bytes y se distribuyen como `TecmoWorldCup98.bin` / `TecmoWorldCup98.cue` en
carpetas separadas `CD_MODE` y `SAROO`:

- V CD/MODE: `e1d9cde6fbc3a550cdccb54feb522ed22f6ca02f524e22c97fc35fe54a71909d`.
- W SAROO: `f7122de00b200061e7125c4063dde86909891e9795e8fe8e2ac4ade1aabc2f2b`.

La revisión de flujos toma 160 muestras de diez clips y diez imágenes finales
por perfil; no observa LOADING nativo en ellas, pero no es una revisión de
todos los fotogramas. Las mediciones del marcador cubren ventanas breves de
software y no certifican sincronía física. Sigue pendiente una partida
simultánea completa de dos jugadores y la validación de su campo durante el
juego; la entrada y confirmación de P2 sí están comprobadas.

Persisten una franja blanca de un fotograma **anterior al primer LOADING**,
sin causa demostrada, y aproximadamente 6,29 s casi negros entre la retirada
del loader y Tecmo. Antes del partido se observan 8,88 s negros en V y 8,91 s
en W. Son intervalos de las grabaciones, no tiempos de hardware comparables.
Los negros y fundidos originales se conservan por la decisión de mostrar
LOADING sólo al arrancar. No se ha aplicado un parche de reloj/SDK especulativo.

## Historial v9.1 — CD/MODE N y SAROO S, regresión reportada

La [guía histórica v9.1](CONSOLE_V9_1.md) describe las dos variantes. Los BIN/CUE
se exportaron como `TecmoWorldCup98.bin` y `TecmoWorldCup98.cue` dentro de
carpetas `CD_MODE` y `SAROO`. En aquella revisión la política era mostrar
LOADING en el arranque anterior al primer Tecmo y antes del partido, sin
activarlo en attract, selector o VIEW. Esa política queda sustituida por v9.2.

La [evidencia nueva](evidence/console_v9_1_20261130/README.md) comprende 34
capturas con identidad verificada, 19 reglas de carga y seis casos de controles
por perfil. Pasan 41 grupos de host. Se mantienen compresión, caché, pausa,
`P2 Press Start` amarillo-naranja y los regresos a título/BIOS.

- N CD/MODE: `77025c5922c4696af13871fc15bb760ed4da27ff78d6cda3825cd2541aa11851`.
- S SAROO: `37b8af9afdd7952e33d9afb0b7a90bee1fb0bf754a547d5aea91d3024bd4e20f`.

Los dos builds comparten 98 fuentes no generadas y conservan un header derivado
propio. Kernel N termina en `06003d00`, S en `06003cfc`; ambos runtimes terminan
en `002f7000`. No se amplían reservas. La prueba física de estas imágenes en
Saturn/MODE y SAROO, los tiempos reales y una partida simultánea completa siguen
pendientes. La aceptación registrada para N/S fue de Mednafen; aquellas
capturas no prueban audio porque lo tienen desactivado y no invalidan la
regresión física comunicada después por el usuario.

## Historial v9 — build M verificado

La entrega histórica M tiene BIN SHA-256
`1b2beab775605147d1bc5f59034cb6f059aaddcf714a0339cfc5f9ffa6d725e8`.
La [guía v9](CONSOLE_V9.md) describe compresión, caché, carga, pausa y controles;
la [revisión independiente](evidence/console_v9_20261130/README.md) enlaza
20 capturas/estados del mismo disco, incluidas BIOS terminal y audio posterior
a Resume. Pasan los 12 casos de aceptación de controles y 40 grupos de host.
Las 98 fuentes consumidas coinciden con el commit de código publicado.

El kernel termina en `06003cf4` (12 bytes libres) y el runtime en `002f6fec`
(20 bytes libres). M incorpora la guarda de tarea activa para evitar pausar
el selector al incorporar P2, métricas de texto equivalentes y reubicación
de un helper de 28 bytes dentro del runtime ya reservado. No incluye la
reutilización experimental de audio ni necesita expansión de RAM.

Pendiente: prueba de esta imagen exacta en Saturn/MODE, tiempos de carga
físicos y una partida simultánea completa de dos jugadores. Las visitas
nuevas al selector aún leen CD; la selección simultánea no usa la caché
individual. Se documentan 7 frames negros de inicialización y breves
fundidos de escena. La comparación de tiempos con raw usa un recurso de
rival distinto y no se presenta como ensayo con rival idéntico.

## Historial v8 — menú de consola y opciones persistentes

El build C de v8 incorpora **New Game / Options**, inicio sin monedas, ajustes
del juego y centrado CRT guardados en la memoria interna de Saturn. Conserva
la optimización de carga de v7. La validación actual corresponde a Mednafen;
la confirmación física anterior del usuario no acredita todavía esta imagen v8.

BIN congelado del build C:
`b19bef1cef7dd8ac846a5760d548ab706069908e05d0efd9fb2f58aa17e57e15`.
Se ejecuta desde `/tmp/tecmo-console-v8/build_c/`, con sus propios manifiestos.
La [evidencia de ejecución v8](evidence/console_v8_20261129/runtime/README.md)
identifica las capturas y sus linajes. Los contratos y recibos de componentes
están en la [auditoría estática](evidence/console_v8_20261129/static/STATIC_AUDIT.md).

### Resultados v8 ya comprobados

| Prueba | Resultado observado y evidencia |
| --- | --- |
| Tecmo y título | Tecmo muestra `PRESS START`. El título muestra `PRESS START BUTTON`; `title_prompt_audit.json` identifica el fotograma 131 de `c_title_ready4`, dentro de su parpadeo normal. |
| Menú de consola | Start abre New Game / Options, con el aviso anterior retirado y sin texto de créditos. Abrir o cancelar el menú no cuenta un inicio. |
| Opciones y guardado | `c_custom_options4` y `c_saved3`: Hard, 120 sec, V-Goal 60 sec, 5 Kick & SD y CRT `(4,-3)`; Save & Exit termina con éxito y aplica los valores originales derivados. |
| Arranque en frío con respaldo | `c_cold_restore24` copia únicamente el BKR interno de 32 KiB de `c_saved3`, sin savestate ni archivo SMPC. Recupera configuración `[2,2,1,1,2,2,0,0]`, CRT `(4,-3)`, `load_status=0` y derivados `2/120/60/2`. |
| CRT, cancelación y Default | `crt_extremes_report.json` comprueba las cuatro esquinas `(±16,±16)`, cancelación de CRT y descarte del borrador de Options. `overwrite_defaults_report.json` comprueba la segunda escritura del mismo archivo con defaults y checksum correcto. |
| Entrada al campo | `c_field_controls3` muestra el campo y un inicio P1: `starts=[1,0]`, monedas y créditos en cero. `field_crt_report.json` verifica el desplazamiento guardado `(4,-3)` sobre VDP1, NBG y las dos tablas de rotación RBG. |
| Carteles del attract | NEW POWER! / AFRICA y ON THE WAY / ASIA N.AMERICA mantienen 180 fotogramas a brillo pleno cada uno: 3,003 s a 60000/1001 Hz. Los 112 operandos también coinciden en memoria con el contrato. |
| Partido completo y regreso | JPN–KOR termina 0–3; después de CONTINUE, `c_return20` registra un retorno y cierre P1/sesión. `c_postmatch_attract5` muestra TRADITION SYSTEM / EUROPE sin Credits; la rama `c_closed_title_start3` vuelve a New Game / Options al pulsar START desde el título visible. No registra otro inicio. |

Las pruebas CRT usan eventos normales de mando y conservan las identidades del
build y los estados de origen. La comparación del campo se hace contra sus
sombras originales y ecuaciones de muestreo; no es una comparación de píxeles
entre dos simulaciones idénticas. Los recibos y capturas están indexados en
[runtime/README.md](evidence/console_v8_20261129/runtime/README.md).

El kernel tiene **9.136 bytes inicializados** y termina, incluido su estado,
en `0x06003cbc`, con **68 bytes libres** antes de la ventana privada. El auxiliar
ocupa 258 bytes en `0x06008a9e..0x06008ba0`; la región residente de consola ocupa
1.604 bytes en `0x06008e88..0x060094cc`, incluido su estado de 64 bytes en
`0x06009480`. El overlay inicializado mide **4.996 bytes**, FNV-1a
`0779bc58`, y su BSS queda dentro de `0x00200000..0x00210000`. Las fronteras del
kernel y de la ventana ST-V no se amplían. Véanse
[ARQUITECTURA.md](ARQUITECTURA.md) y el
[README del módulo](../native_cd_r03/original_boot/console/README.md).

### Cierre de ejecución y siguiente comprobación

La transición directa `c_result3` → `c_return20` conserva las marcas de inicio
1.710 y pasa de duraciones cero a **19.878 ticks P1 / 19.881 ticks de sesión**.
Los cierres reconstruidos 21.588/21.591 están dentro de los relojes capturados
20.778..21.969; son inferencias a partir de las estadísticas y fuentes, no una
traza oculta de llamadas. La continuación visible a la demostración conserva
esas duraciones, un único New Game y cero créditos.

La revisión estática y los contratos de host están en `static/` y en
`runtime/review/`. La suite completa pasa **26 grupos de host**; el índice
conserva **49 estados distintos, 47 válidos y dos intentos excluidos conocidos**.
El cierre independiente pasa 321 condiciones sobre siete estados y conserva
un control negativo por inversión de la transición. El manifiesto y las
identidades de publicación se registran junto al empaquetado. El siguiente
contraste fuera del emulador es probar el **BIN C exacto** en Saturn/MODE,
comprobar el centrado en la pantalla real y la recuperación de opciones tras
apagar. No se ha validado una partida simultánea completa de dos jugadores
en v8 ni una nueva sesión completa con sonido activado.

### Entrega v8 cerrada

Los dos entregables están verificados y guardados. El ZIP MODE contiene el
BIN/CUE C exacto; el respaldo conserva 49 estados distintos, sus medios y
verificaciones. Las fuentes se recuperan del commit
`69823a3ac042b2eb42e220106ad5d38494c96f1b`.
Los nombres, tamaños y hashes están en
[release_artifacts.json](evidence/console_v8_20261129/release_artifacts.json).
La extracción en otra carpeta volvió a verificar 705 miembros según el
manifiesto, 96 fuentes de compilación y los 47 estados aceptados. El paquete
completo incluye además el propio manifiesto: 706 archivos.

## Historial v7 — espera del título a la selección

El usuario confirma que la entrega anterior ya funciona en su Saturn. La
asociación con v6 procede de la continuidad de la conversación; no se recibió
una nueva huella del disco ni un cronometraje físico. El problema pendiente
era la carga entre el título y el selector.

La imagen v7 reduce ese intervalo observado en Mednafen de **972 a 794
periodos nativos**, aproximadamente **16,2 → 13,2 segundos a 60 Hz**: 18,3 %
menos. La comparación conserva los mismos once archivos, 1.509.120 bytes,
destinos y selección. Los lotes de CD bajan 72 → 46 y los comandos
1.064 → 948. La llegada nativa al título cuesta aproximadamente seis periodos
adicionales, unos 0,1 segundos. Sigue existiendo una carga síncrona apreciable;
estas cifras no son tiempos medidos en consola física.

El cambio combina lotes de hasta 96 sectores, vaciado de datos de todas las
particiones bajo propiedad exclusiva y ocho pistas de búsqueda de directorio.
Las fronteras y los controles de error se conservan. KERNEL mide 9.192 bytes
y el residente acaba en `0x06003cf4`, dejando 12 bytes. El ABI sigue siendo
v5/208. Las 234 fuentes de recursos son idénticas a v6.

BIN congelado v7:
`66d46cf3baf13e7c1397d2a7976631232a3c0b34f6f32b1a412cb2300e98fba6`.
KERNEL:
`6cde91f25de8bbc3b0bccde8cb43703297745f712369d19581215aeba6424426`.
La selección Right pasa 12 condiciones y la confirmación A antes del timeout
pasa 18; ambas fueron repetidas por una revisión independiente. El control de
96 sectores aislado queda como experimento y no es la imagen de entrega.
La continuación final muestra Japón–Estados Unidos 0–0 al saque inicial:
119 periodos nativos/119 vueltas del motor, sin nueva E/S de CD ni errores.
Es una ventana breve de entrada al campo, no un partido completo validado.

Los resultados, método, límites y recuperación están en
[OPTIMIZACION_CARGA_SELECCION.md](OPTIMIZACION_CARGA_SELECCION.md). La
confirmación física de v6 no se extiende a esta nueva imagen. La observación
física pendiente de v7 es la latencia de esa transición usando el nuevo
BIN/CUE en la Saturn del usuario.

Los dos entregables v7 están cerrados y guardados. Sus nombres, tamaños,
huellas y commit de fuentes están en
[release_artifacts.json](evidence/title_selection_20261129/release_artifacts.json).
El ZIP MODE contiene el combinado exacto; el respaldo incremental conserva
31 capturas nuevas y un antecesor, 32 estados distintos.

## Historial inmediato — incidencia reportada y candidato B de CD/arranque

El usuario ha comunicado un bloqueo en la pantalla Jo Engine de Saturn físico
y transiciones muy lentas en Mednafen, con crédito activo y aparente falta de
respuesta de los demás controles. La evidencia previa de estados alcanzados,
servicios y sesiones **no establecía usabilidad ni latencia aceptable**. El
estado de prueba física estaba abierto en ese análisis. La confirmación
posterior del usuario está registrada en el historial v7 de este documento.
El análisis y las fuentes están en [INCIDENCIA_CD_Y_ARRANQUE.md](INCIDENCIA_CD_Y_ARRANQUE.md).

El CD síncrono puede retener el planificador original mientras el servicio
VBlank sigue muestreando entradas y crédito. En v5 se conservaron 112 entradas
nativas consecutivas sin una vuelta nueva del juego. El nuevo B usa eventos
CSCT, una sección protegida de comando/respuesta, limpieza explícita DRDY/EHST
y una caché de metadatos raíz de 12 bytes. También incorpora etapas visibles de
arranque y un impresor acotado a los fallos de la primera llamada de reset.

| Identidad | SHA-256 |
| --- | --- |
| B congelado ejecutado, `game.bin` | `fabd1bc77da8c3883618a3815b25e87b80a7ba3e4cbb460dfb060f3df2ed8608` |
| B, KERNEL inicializado de 9.168 bytes | `1be4fc0dd3259211d282c57aecefce9625766e2dace8bb02ebb42b9cad01170c` |
| Disco regenerado después, identidad distinta | `375ef20fa7894b8d14eda31b9bf75d1489798de8a20a1b7174632c3345884019` |
| v5 usado por la evidencia anterior | `c4127690f727b2f5c946ec4e04c3c1eb669c5a04d96d1237f306542ebf31560f` |

Los cinco ejecutables/payloads comprobados del disco regenerado coinciden con
B, pero el BIN completo cambia. Se conserva B `fabd…` para las ejecuciones
publicadas; los recibos no se reetiquetan con `375…`. El mapa B termina en
`0x06003cd8`, a **40 bytes** del límite. Véanse los
[metadatos congelados](evidence/cd_latency_20261129/build_b/build_report.json) y
la [comparación de reconstrucción](evidence/cd_latency_20261129/after_t_clobber_binary_comparison.json).

La entrega se identifica como **v6 CD Diagnóstico**, conservando el formato de
informe v5/208. Los nombres son
`Tecmo_World_Cup_98_V6_MODE_CD_Diagnostico_20261129.zip` para el candidato normal
y `Tecmo_World_Cup_98_V6_Evidencia_20261129.tar.xz` para la evidencia. Su
[identidad y exclusiones](evidence/cd_latency_20261129/delivery_candidate.json)
y la [recuperación](RECUPERAR.md) distinguen el disco B de los controles v5,
del experimento A y del fixture inválido.

### Resultados cerrados de esta incidencia

- Arranque nuevo B de 60 s, crédito/START, selector propio y navegación Right
  observados; reset 0 y sin error terminal en esas capturas.
- Salida del selector tras A y llegada posterior a JPN–USA observadas. La
  [aceptación de acciones B](evidence/cd_latency_20261129/csct_cache_gameplay_acceptance.json)
  pasa 25 comprobaciones: A entra en la acción de saque antes del timeout
  (`149 < 300`) y Right produce rumbo solicitado `0x4000` en el mismo actor
  humano 8 con posesión. Cada ventana termina liberada, suma 160 entradas
  nativas/160 vueltas del juego y no añade comandos ni lecturas CD. Son dos
  ventanas breves; no una validación de todas las acciones ni de un partido
  completo. La espera del saque admite A/B/C, sin atribuir a A un tiro o pase
  exclusivo.
- [Comparación controlada](evidence/cd_latency_20261129/controlled_right_latency_comparison.json):
  el mismo `TEXTM1.DAT` de 55.668 bytes, equipos `[0,15]` → `[1,15]`, contenido
  en destino idéntico y una lectura completada por versión. v5 suma 172 entradas
  y 68 vueltas; B suma 171 y 119. El déficit baja **104 → 52 (50 %)** y los
  comandos **102 → 51**. La conclusión se limita a ese trabajo; el intervalo
  histórico de dos archivos con déficit 196 no es su denominador.
- [Control negativo de reset](evidence/cd_latency_20261129/fault62801_fresh20/verification.json):
  19 comprobaciones, fase 255/error `62801`, una llamada de reset y PNG final
  real con `RESET 00062801`. El fixture está marcado NOT FOR HARDWARE y no es
  un candidato de entrega. No prueba la causa del bloqueo físico reportado.
- [Modelo de CD](evidence/cd_latency_20261129/cd_protocol_review.json): 120
  comprobaciones sin fallos. [Lector/directorio](evidence/cd_latency_20261129/cd_directory_cache_host.json):
  35 comprobaciones nuevas y 24 del contrato previo. Son pruebas de host,
  separadas del comportamiento temporal del dispositivo.

### Entrega conservada

El código y los resultados están publicados desde el commit
`b17ada945b6ef9fb15c5eb7415e720d10c7c73e2`. Se han guardado el ZIP normal
**v6 CD Diagnóstico** de 9.621.368 bytes y el respaldo de 216.239.696 bytes.
La [identidad final de los dos archivos](evidence/cd_latency_20261129/release_artifacts.json)
conserva sus hashes y el manifiesto de recuperación. El ZIP contiene únicamente
el B probado; el respaldo conserva 67 autosaves distintos y cuatro manuales.
Todos sus 738 miembros se verificaron después de comprimir. La revalidación
desde otra ubicación pasa las mismas 25 condiciones sin leer las capturas
originales; sus rutas y helper se identifican por separado del informe histórico.

### Alcance y siguiente observación física

La primera captura de partido sin actor humano se localizó en la secuencia
original posterior a un gol, con marcador 0–1 y reloj 79. La continuación sin
botones volvió al saque con actor humano 10; después de A se recuperó juego
activo y el reloj avanzó. Una puerta de selección a cero también puede ser
válida durante ese saque. La fase 5 del informe ordinario de archivos no
excluye otras lecturas de adaptadores ni demuestra disponibilidad de control
humano. Por eso las pruebas de acciones contrastan tareas, actor y llamadas
originales además de los contadores de entrada.

Al probar el candidato normal identificado, la siguiente observación
física útil es una foto completa de la pantalla que permanezca visible y el
modelo/región de Saturn y método de carga. Si aparece el panel nuevo, debe
incluir etapas, errores y palabras BIOS; si aparece solo el SDK, su mensaje
exacto. No enviar al usuario el fixture forzado. La rapidez global, todas las
acciones, P2 completo, persistencia y audio físico mantienen su alcance pendiente.

## Historial v5 — sesiones sucesivas y selección P2

Las secciones históricas siguientes conservan sus propios discos y estados;
sus cifras de memoria y resultados no describen el candidato B.

La imagen v5 `c412…` conserva ahora evidencia nueva de un segundo inicio y
cierre P1: 16 comprobaciones de inicio y 22 de cierre, acumulando 18.708 ticks
de jugador y 18.711 de sesión sin perder el historial anterior. Brasil–Escocia
se observa en una captura nueva. Una rama independiente verifica moneda/START,
selección visible, derecha y confirmación A de P2; el positivo pasa 19 condiciones
y el arnés de cinco casos acepta/rechaza las afirmaciones esperadas.

Las herramientas recuperadas pasan 15 grupos generales de fuente/host, junto
con la suite P2 de 27 pruebas. El disco y el kernel no se han recompilado.
Véase [VALIDACION_SESIONES_Y_P2.md](VALIDACION_SESIONES_Y_P2.md) para las parejas
de estados, límites de la continuidad sin vídeo, pérdida intermedia y pruebas
repetidas con binarios nuevos conservables. El siguiente trabajo de juego es
ampliar P2/acciones/modos; Saturn/MODE físico y persistencia siguen pendientes.

## Checkpoint histórico — candidato v5 reconstruido

**A/B/C/START están integrados; el candidato se ha reconstruido después de perder los archivos temporales de su primera ejecución.** El reinicio borró los MCA, BIN y vídeos v5 originales de `run34`–`run48`. Git conserva las fuentes y los informes compactos ya publicados, incluidos los de retención durante CD; esos informes identifican la imagen anterior y no sustituyen sus estados perdidos.

| Identidad del disco v5 | SHA-256 |
|---|---|
| BIN reconstruido de este checkpoint | `c4127690f727b2f5c946ec4e04c3c1eb669c5a04d96d1237f306542ebf31560f` |
| BIN de las capturas anteriores, perdido | `0ebd82972df54ebcf48a21f9946a4f4a4dd64d8e031abca29f1c68d5bc743906` |

La comparación de reconstrucción acredita que KERNEL, TRANSFER y PROGRAM son idénticos a los del primer v5; el BIN completo tiene una identidad distinta. El reporte sigue siendo v5/208, KERNEL mide 9.096 bytes y la reserva termina en `06003c84`, con 124 bytes libres. Se mantienen 62 parches, 234 recursos y las fronteras originales. La compatibilidad de los payloads v4 con la opción nueva desactivada está documentada por separado.

Las fuentes están publicadas en `checkpoint/action-edge-v5-20261129`, commit `1f466b1fed141b023e6e90802c8b564736d49f1c`, cuyo árbol corresponde al commit local `866f81b5da304bb39b11beee129f9a283fdcc399`. Véase [RETENCION_ACCIONES.md](RETENCION_ACCIONES.md) para los hashes de payloads, el alcance de las pruebas anteriores y los límites de la prueba física.

### Reconstrucción y verificación nueva

El nuevo arranque `run50_fresh`, de 180 segundos, ejecuta el BIN `c412…` y termina con salida del emulador 0, imagen sin cambios y un MCA nuevo: `8930048989d15e49586b120ed107194822382a9503d75fd36be05fdfccf56217`. Los JSON consultados acreditan **13 comprobaciones del residente, 13 de RTC y 18 de inicio con cinco expectativas**. El estado está activo, sin error: 66 lecturas, 61 ajustes RTC y 9.624 muestras en 9.624 frames, sin muestras ocupadas. Registra una moneda, un crédito concedido, un inicio P1 y cero créditos restantes.

La fuente de este resultado es `run50_fresh/run.json`, `run50_fresh/independent_validation.json`, `run50_fresh/rtc_progress_verification.json` y `run50_start_check.json`, en el área de evidencias `/dev/shm/tecmo_action_edges_evidence/`. Las nuevas continuaciones se guardan bajo `rebuilt/`; pueden reutilizar nombres cortos como `run34_menu`, por lo que su ruta completa, BIN y MCA son necesarios para distinguirlas de las anteriores.

La repetición de A/B/C también terminó: `rebuilt_verification/A.json`, `B.json` y `C.json` registran 30 comprobaciones aprobadas cada uno sobre el BIN `c412…`. A/C confirman con temporizador positivo; B se reconoce y conserva el selector sin confirmar. `rebuilt_verification/verification.json` acredita los seis casos: tres positivos y tres rechazos esperados por botón incorrecto, cadena invertida y ausencia de entrega. El verificador distingue neutralidad nativa/privada/SGL de la serialización periférica: compara ambos puertos, sin interpretarlos como un dictamen de neutralidad física. El nuevo recorrido de partido y su cierre ya están verificados y se describen a continuación.

### Partido, controles y cierre de la imagen reconstruida

`rebuilt/run42_match_video` muestra Japón–Corea, 0–0 y reloj 78. La
continuación directa `run46_match_right` → `run48_match_end` pasa **20
comprobaciones de integridad y seis expectativas de cierre**: las duraciones
anteriores eran cero; P1 acumula 18.375 ticks y la sesión 18.381. El estado
final conserva 102 lecturas, 97 ajustes RTC, los 9.096 bytes inicializados
del kernel y cero errores. Los relojes de cierre 25.950/25.956 son
reconstrucciones condicionadas; el reloj final observado es 26.154.

La revisión separada de seis capturas de controles pasa 19 condiciones de
integridad, pero la **atribución de una acción futbolística o un rumbo
concreto resulta inconclusa**: el actor inicial y el instante final ya no
reproducen los testigos de la prueba anterior. Los eventos sí se enviaron
y la lógica avanzó; las diferencias de los estados finales no se convierten
en una prueba de éxito ni de fallo del mando. Esto no altera los tres
resultados aprobados de retención A/B/C durante CD.

Los informes nuevos están en
[`action_edges/evidence/rebuilt`](../native_cd_r03/original_boot/action_edges/evidence/rebuilt/),
incluidos `rebuilt_full_timing_close.json` y `rebuilt_controls_review.json`.


La continuación final `run53_visible_video` muestra **ENGLAND / SUPER
COUNTER PASS / CREDIT 0** después del cierre. Conserva 179 lecturas,
174 ajustes RTC, fase 5, residente íntegro y error 0. Las capturas negras
intermedias coincidían con cargas y fundidos del guion original; se conserva
la revisión de ese guion y la salida visible, sin aplicar un parche al juego.
`post_session_fade_review.json` pasa 63 condiciones de lectura, identidad,
fuente y continuidad sobre seis MCA; el lector temporal incorrecto queda
expresamente excluido de esa prueba.
La lectura temporal de fade con anchura y offsets incorrectos está marcada
`diagnostic_valid: false` y no se usa como prueba de visibilidad.

El [índice de las 32 capturas nuevas](evidence/action_v5_rebuilt_run_index.json)
vincula recibos, MCA, disco y medios; sus binarios se entregan en el
checkpoint privado de esta imagen.

### Evidencia histórica v5 y observaciones no archivadas

Los informes compactos de la primera imagen registran que `run34_fresh` aceptó moneda y START y que las tres ramas de carga conservaron el botón ya liberado: A=`04000000`, B=`01000000`, C=`02000000`. Sus continuaciones reconocieron los pendientes: A/C confirmaron con contador 8 y B mantuvo el menú abierto. Cada informe registró 30 condiciones aprobadas, con tres controles negativos rechazados. Se conservan en `native_cd_r03/original_boot/action_edges/evidence/`; sus MCA originales ya no están disponibles para repetir esa inspección.

La revisión realizada antes del reinicio observó además una acción del portero atribuible a A en `run43_match_a`: comando original 4, temporizador aún positivo y pila de la rutina `0602e9c4`; la rama neutral mantuvo el comando 0. En `run46_match_right`, el actor humano adoptó el rumbo `4000`, correspondiente a derecha en la tabla original, frente a `e4df` en la rama neutral. **Son observaciones históricas de lectura, sin estados conservados ni informe final confirmado; no se les atribuye una batería de 30 gates aprobados.** No se asigna pase/tiro a A ni distancia a D, y la prueba del portero leía el botón mantenido, por lo que no demuestra por sí misma retención durante CD.

La retención tiene contrato explícito hasta el siguiente snapshot; no conserva orden ni detecta escenas. P2, persistencia, todas las acciones/modos y Saturn/MODE físico siguen pendientes de cobertura equivalente.

## Checkpoint anterior v4 — cierre y audio preservados

**El motor original ha completado el recorrido observado desde un arranque nuevo hasta volver a la demostración después del partido.** `run26` acepta moneda y START; `run26_confirm_a` confirma Brasil con A antes del timeout. `run28_video` muestra Brasil–Corea, 0–0 y reloj 77; `run30_video` muestra el resultado 0–1. Tras el cierre de tiempos y nuevas cargas, `run33_video` muestra de nuevo el campo de demostración con **INSERT COIN(S), CREDIT 0**, 138 lecturas completas, 133 ajustes RTC, fase activa y error cero.

El build integra `--transient-boot` y `--timing-full`. La inicialización de 452 bytes se ejecuta una vez en TRANSFER; un trampolín de 12 bytes conserva la entrada residente. TRANSFER mide 536 bytes. Se recuperan 440 bytes para incorporar los selectores `0x688/00/01/10/11/20/21`. El kernel inicializado mide 9.060 bytes y la asignación total termina en `0x06003c60`, dejando **160 bytes libres** antes de la ventana privada. BIOS, programa y fronteras privadas permanecen iguales.

La comparación directa `run31_video` → `run32` acredita los efectos del cierre de P1 y de sesión. El baseline conserva duraciones cero, un único inicio P1 y marcas 7.506. Después, máximo/mínimo/total de P1 valen 21.180; la duración de sesión y el acumulado global valen 21.186. El inspector pasa 20 comprobaciones de integridad y seis expectativas, y la segunda revisión independiente de bytes pasa otras 23; el motor conserva 118 cargas, 113 ajustes RTC, kernel intacto y cero errores. Los relojes de cierre 28.686 y 28.692 se reconstruyen bajo esas condiciones; **no son un registro directo de las llamadas**. El reloj capturado es posterior, 31.827. `run33` conserva las estadísticas después de volver a cargar recursos.

También se ha capturado audio real del emulador: `run28_audio` contiene PCM16, dos canales, 44.100 Hz y 72.102 muestras por canal, durante 1,635 segundos. La señal varía; WAV y MOV tienen la misma duración en muestras y la continuidad del estado está comprobada. La revisión independiente pasa 20 condiciones y confirma igualdad byte a byte del PCM completo WAV/MOV tras convertir solo endian. Los dos canales son idénticos, por lo que no se acredita separación estéreo. La corrección musical, voces, efectos y la reproducción de una sesión entera con sonido habilitado todavía no se han evaluado.

| Artefacto del checkpoint v4 | SHA-256 |
|---|---|
| BIN ejecutado | `65a49777bb5012ba475318fac1f314c86d289f8469f52a9a380d7af95f5344cf` |
| Kernel | `37156de7313be88cc4c46a7cd00377aa17152ff4a026bb27f503efae3431bf41` |
| TRANSFER | `ae36fed6a2103eb7af84fc687d724e2423a4ab8d80b03da7753b33ef6d338072` |

Aquella imagen conserva 62 parches declarados y los mismos 234 recursos. Su informe es v4/208, con START como único flanco retenido durante cargas; A/B/C aún no estaba integrado en ese checkpoint. Los límites que permanecen incluyen respaldo volátil, P2 y continuaciones/repeticiones sin validación equivalente, cobertura parcial de acciones/modos y ausencia de una prueba en Saturn/MODE físico.

El checkpoint anterior `145c51c5…07d49` conserva la demostración del muestreo correcto (9.631 muestras / 9.631 interrupciones, cero ocupado), navegación, confirmación de Japón antes del timeout, movimiento de P1 y una acción original verificada. Su última captura `run25` paró deliberadamente en `0x688/20`; esa limitación motivó la integración actual. Sus resultados negativos y ambiguos se conservan, sin mezclarlos con el disco nuevo. Véase [CONTROLES_Y_PARTIDO.md](CONTROLES_Y_PARTIDO.md).

La descripción del arranque temporal, las estadísticas, sus inferencias, la captura de audio y los límites está en [CIERRE_Y_AUDIO.md](CIERRE_Y_AUDIO.md). Las pruebas son ejecución SH-2 en Mednafen con BIOS retail y cartucho `none`, no una certificación del port completo ni del hardware físico.

### Continuidad RTC y presentación verificadas antes de START

La adaptación del reloj ya se ha ejecutado: `original_boot/run09`, un arranque de 110 segundos, termina con el motor original activo, **38 lecturas completas, 33 ajustes de la observación RTC, kernel intacto y cero errores registrados**. El verificador residente pasa 13 comprobaciones y el específico de continuidad otras 13. Una continuación neutral de dos segundos conserva el mismo estado y avanza 104 frames y una lectura adicional.

La captura histórica `run09_controls` envía L y START como eventos normales de teclado SDL que Mednafen transforma en mando Saturn. La pulsación y liberación de L añade **una moneda procesada, un crédito concedido y un crédito disponible**; la publicación privada del crédito coincide y ambos mandos terminan neutros. START no fue aceptado en esa captura, anterior al latch; el motor seguía en una lectura de CD. La investigación posterior identificó el flanco transitorio perdido entre la actualización VBlank y la captura del bucle principal. Las continuaciones conservan ese crédito y alcanzan 72 lecturas y 67 ajustes RTC (`run12`).

El fallo anterior quedó aislado en `run08`: la guarda original seleccionó el callback que borra ambas RAM con segundos guardados `45` y actuales `22`, después de 24 lecturas. La traza se detuvo antes de enviarlo al esclavo y conservó el kernel. El código inspeccionado demuestra que el lector de CD es síncrono y no reanuda el planificador cooperativo, mientras las interrupciones sí pueden actualizar el reloj.

La compensación comprueba la tarea/continuación conocida y la validez de los segundos antes de cargar. Solo una operación completada puede actualizar el R13 guardado, después de volver a comprobar la identidad y que ese R13 no cambió. Un rechazo previo, datos BCD inválidos, fallo de lectura o contexto cambiado no se perdonan. La regla no verifica el tiempo transcurrido con un segundo reloj: un cambio válido del RTC durante la propia carga puede quedar absorbido por esta política explícita.

**En aquel checkpoint todavía no se había alcanzado el partido.** La captura verificada `run12_start` muestra la escena original del trofeo/París con «PRESS START BUTTON» y «CREDIT 1». Los períodos negros intermedios corresponden a un fundido del guion de escenas, comprobado por sus opcodes y registros de color; la pantalla VDP2 sigue activada. Los vídeos son capturas del emulador y no imágenes reconstruidas.

## Evidencia acumulada

| Ejecución | Configuración / resultado | Verificación independiente |
|---|---|---|
| R01, `native_probe/run02` | Primeras llamadas acotadas al código original desde CD | `native_probe/evidence/run02/verified_execution.json` |
| R03, `runtime/run02` | Logo/título con importadores originales; 315.392 bytes VDP1 y 512 bytes CRAM iguales a lo esperado | `native_cd_r03/runtime/evidence/run02/verified_execution.json` |
| R03, `direct_cd_probe/run01` | Lectura directa de 315.936 bytes, guardas intactas | `native_cd_r03/direct_cd_probe/evidence/run01/verified_cd.json` |
| R03, `boot_analysis/probe/run02` | Entrada original y limpieza de BSS/VDP1; parada controlada en `0x628` | 19 comprobaciones, `independent_validation.json` |
| `original_boot/run01` | Copia completa de 992 KiB; parada en `0x628` | 14 comprobaciones |
| `original_boot/run02` | Reset `0x628` completado, FS listo; parada en `0x610` | 15 comprobaciones |
| `original_boot/run03` | Nueve ticks de entrada correctos; parada en `0x63c` desde `0x06004a9a` | 15 comprobaciones |
| `original_boot/run04` | Respaldo inicializado; tabla CAPA, comandos de sonido y `SG_DRV.DAT` procesados; siguiente lectura activa | 13 comprobaciones |
| `original_boot/run05` | Siete lecturas completas; logo y título solicitados por el motor original; siguiente audio en carga | 13 comprobaciones |
| `original_boot/run06` | Fallo: memoria del kernel/informe sobrescrita, PC fuera del programa | `raw_observed.json`; no pasa como ejecución correcta |
| `original_boot/run07` | 70 s: 17 lecturas completas, kernel intacto; condición RTC de borrado pendiente | 13 comprobaciones; diagnóstico de tarea/reloj separado |
| `original_boot/run08` | 100 s: 24 lecturas; traza de rechazo antes del borrado, segundos `45`→`22` | 15 del residente y 14 de la traza |
| `original_boot/run09` | 110 s: 38 lecturas, 33 ajustes RTC, sin trampa/error, kernel intacto | 13 del residente y 13 de progreso |
| `run09_video` | Continuación neutral: 104 frames, 38→39 lecturas | Continuidad del estado y 13+13 comprobaciones |
| `run09_controls` | Cuatro eventos SDL; moneda y crédito 0→1; START aún no aceptado | 13 del control; 13+13 residente/RTC |
| `original_boot/run10` | Continuación de 20 s: 50 lecturas; crédito conservado | 13+13 comprobaciones |
| `original_boot/run11` | Continuación de 40 s: 69 lecturas y 64 ajustes RTC | 13+13 comprobaciones |
| `original_boot/run12` | Continuación de 4 s: 72 lecturas y 67 ajustes RTC | 13+13 comprobaciones |
| `run12_start` | Vídeo breve verificado: trofeo, PRESS START BUTTON y CREDIT 1; inicio aún no consumido | 13+13 comprobaciones y recibo SDL completo |
| `original_boot/run13` | Arranque nuevo: moneda 1, inicio P1 1, crédito 0; siguiente servicio `0x688/0x00` | 15 del residente; 18 de integridad y ocho resultados esperados de START |
| `original_boot/run14` | 180 s, 68 lecturas, ambas marcas de inicio 7.710, sin trampa/error | 13 residente + 13 RTC + 15 tiempo; aceptación 18 + siete resultados |
| `run14_video` | TEAM SELECT original, Brasil, cuenta atrás y CREDIT 0; 70 frames de continuación | Identidad y continuidad de estado/vídeo verificadas |
| `run14_right`, `run14_right_delayed`, `run14_confirm_a` | Eventos completos, selección no cambia; lector de mandos ocupado | Observación negativa preservada, no aceptación de controles |
| `run14_right_held_diagnostic` | Corte intencional antes de soltar derecha; botón visible en el periférico emulado | Captura parcial de entrada, identificada como diagnóstico |
| `original_boot/run15` | Arranque continuo con ocho eventos; mismo equipo 0 y 3.681 muestras; no requiere reanudar para reproducir la falta de muestreo | 13+13 residente/RTC y nueve checks de comparación |
| `run16` | Arranque nuevo con muestreo antes de INTBACK: 9.631 muestras, cero ocupado, 68 lecturas | 13 residente + 13 RTC; 14 checks del bloque/disco real; aceptación y tiempo por separado |
| `run16_right` | Equipo 0→1, cursor 1→2; 117 muestras nuevas | 12 checks de navegación |
| `run16_confirm_a` | A coincide con carga de texturas; no prueba confirmación | Diagnóstico de tarea y carga conservado |
| `run17_confirm_a` | Contador final cero; no separa A de timeout | Verificador de A previa al timeout rechaza cuatro gates |
| `run17_a_early` | A confirma con contador 8; tarea entra en espera posterior | 16 checks, cronología 63+56=119 frames |
| `run19_video` | VIEW MODE, NORMAL, contador 6; 85 lecturas | 13+13 y continuidad de captura |
| `run20_video` | JPN–SCO, 0–0, reloj 77; 93 lecturas | 13+13 y vídeo real |
| `run21_neutral` / `run21_right` | Control de P1: rumbo exacto `4000` y transición de rutina | 19 checks con diferencia 100/102 frames explícita |
| `run22_video` | Tras 85 s adicionales: JPN 0–SCO 1, saque del portero, reloj 16 | 13+13; final del partido todavía no acreditado |
| `run21_action_a` | A entra en la acción original del actor3/puerto0 con selector1 | 16 checks específicos de pila/cadena de llamada |
| `run23_video` / `run24` | Escena del árbitro y carga posterior;101 lecturas | 13+13; todavía activos |
| `run25` | Siguiente servicio observado0x688/20 desde06005d64;103 lecturas, kernel intacto | 15 checks de parada esperada; fase terminal255 |
| `run26` | Arranque nuevo con inicialización temporal y tiempo completo; moneda/START aceptados | Identidad de imagen nueva, residente/RTC y handler completo verificados |
| `run26_confirm_a` | Brasil confirmado con A antes del timeout | 17 comprobaciones específicas |
| `run28_video` | BRA–KOR, 0–0, reloj 77; 89 cargas y 84 ajustes | 13 residente + 13 RTC + 16 de tiempo completo; vídeo real |
| `run28_audio` | PCM16 de dos canales, 44.100 Hz, 72.102 muestras por canal y señal variable | Continuidad, formato/duración, PCM WAV/MOV idéntico y revisión independiente 20/20 |
| `run29` | Continuación de 100 s, reloj 14.652→20.634; duraciones aún cero | 20 comprobaciones de integridad/baseline más expectativa de actividad |
| `run30_video` | Resultado BRA 0–KOR 1 | Vídeo real y continuidad verificada |
| `run31_video` → `run32` | Cierre P1/sesión: 21.180 / 21.186; 118 cargas, 113 ajustes, sin error | 20 comprobaciones y seis expectativas, más 23 independientes; relojes reconstruidos bajo baseline explícito |
| `run33` / `run33_video` | Demostración con INSERT COIN(S), CREDIT 0; 138 cargas, 133 ajustes; estadísticas conservadas | Residente/RTC y servicio completo íntegros; vídeo posterior real |

Las verificaciones de `original_boot` están en `native_cd_r03/original_boot/evidence/runNN/independent_validation.json`. `observed.json` conserva los campos decodificados y `run.json` la identidad del disco/BIOS/estado y los argumentos del emulador. Un verificador aprobado acredita su alcance concreto; no convierte una captura parcial en juego completo.

## Configuración nativa actual — v8

```sh
python3 native_cd_r03/original_boot/build_original.py \
  --retail-handoff --game-adapters --native-input --native-backup \
  --region-word 0x4000 --rtc-guard-trace --rtc-io-rebase \
  --start-edge-latch --action-edge-latch --timing-full \
  --transient-boot --input-before-intback --console-mode
```

`--console-mode` exige el perfil completo y define `TWC_CONSOLE_MODE=1`. Los
mandos digitales mantienen A/B/C/Start y la cruceta; L no produce monedas.
La operación real de inicio se llama al aceptar New Game, con créditos en cero.
El informe del kernel mantiene v5/208; el estado de consola tiene ABI 1 y 64
bytes propios. Los inspectores deben usar el manifiesto del build C ejecutado.

Las preferencias se guardan en `TWC98OPTION` mediante BIOS BUP interna. Ese
archivo contiene las opciones y X/Y, no las puntuaciones ni estadísticas del
adaptador ST-V volátil. La receta de arranque en frío con sólo BKR está en
[RECUPERAR.md](RECUPERAR.md). Omitir el flag conserva la política histórica de
entrada; para reproducir una imagen anterior completa siguen siendo necesarias
sus fuentes y manifiestos exactos.

### Configuración histórica B/v7

```sh
python3 native_cd_r03/original_boot/build_original.py \
  --retail-handoff --game-adapters --native-input --native-backup \
  --region-word 0x4000 --rtc-guard-trace --rtc-io-rebase \
  --start-edge-latch --action-edge-latch --timing-full \
  --transient-boot --input-before-intback
```

Se usa el perfil explícito USA ST-V (`0x4000`, límite de 24 créditos), un slot 0 nuevo, mandos digitales y respaldo volátil. La región de ejecución del emulador se fija aparte. La inyección de botones usa eventos SDL normales; la aceptación por el juego se comprueba en el estado original y no se deduce solo del recibo de eventos.

La orden anterior, aplicada a las fuentes B, incluye el controlador por eventos,
la caché raíz y el diagnóstico visible; no requiere flags nuevos para ellos.
KERNEL tiene 9.168 bytes inicializados y el residente termina en `0x06003cd8`,
con **40 bytes libres**. El v5 `c412…` anterior terminaba en `0x06003c84` y
dejaba 124 bytes. El helper RTC de ese perfil ocupa 336 bytes y cero BSS; el
productor, consumidor y cola de retorno de acciones ocupan 84, 48 y 12 bytes.
B no amplía el estado de entrada, frame o respaldo; la caché raíz añade 12 bytes
propios y el impresor de reset añade 64 bytes de código sin BSS. La inicialización
temporal y los servicios residentes siguen saliendo del mismo enlace, con
exportaciones separadas y comprobadas.

El informe conserva formato v5 y 208 bytes, con un registro de archivo y su FNV.
Mientras no sea terminal, `trap_r0` cuenta ajustes RTC y `trap_r1` conserva los
flancos A/B/C/START en formato `0x0f000f00`; una trampa reemplaza esos campos.
En B su dirección es `0x060030d0`; en el v5 anterior era `0x06003088`. Los
verificadores resuelven dirección y perfil desde el manifiesto de cada build.

`--timing-full` exige respaldo nativo y es incompatible con `--timing-begin`.
Las comparaciones byte a byte con perfiles previos se realizaron antes de los
cambios B. Omitir un flag en las fuentes actuales no restaura su controlador
antiguo ni autoriza reanudar sus estados. Para ello se necesita su checkpoint
exacto. La aserción del enlazador sigue rechazando combinaciones que excedan
el residente; el mapa B debe probarse desde su propio arranque nuevo.

El adaptador de tablas CAPA/ACCT mantiene una ruta directa distinta. CAPA inicial ocurre antes de la primera muestra de la guarda. ACCT (224 KiB) sigue sin envolver; atravesar esa carga en las ejecuciones observadas no demuestra que todos sus futuros tiempos queden cubiertos. Véase `boot_analysis/rtc_guard/cd_boundary_coverage.json`.

## Resultados históricos concretos de run05

- 1.842 ticks de entrada, sin error en la entrada ni el estado de frame.
- 592 muestras de mandos y 1.250 ciclos que conservaron la muestra anterior porque el SMPC estaba ocupado.
- Siete lecturas completas de ocho iniciadas; seis llamadas de lectura ordinaria y dos protegidas.
- `TECMO.DAT`: 56.980 bytes; FNV `5797cf22`, llamado desde `0x06005130`.
- `TITLE_W.BIN`: 315.936 bytes; FNV `70595bdd`, llamado desde `0x060051f8`.
- `CAPA_TBL`: 32.768 bytes; FNV `98a6882f`; analizador original llamado.
- Cuatro transiciones del puente de sonido: dos `SNDOFF` y dos `SNDON`, respuestas correctas.
- Lectura de `SE_05.BIN`, de 398.936 bytes, todavía en curso al cerrar la captura.

Los cuatro últimos registros del informe residente forman un anillo; un registro ausente del final no implica que nunca se haya leído. Las capturas de 25 y 50 segundos sobre la misma imagen demuestran progreso de lectura y descartan atribuir la primera captura parcial a un bloqueo.

## Plan histórico anterior a la incidencia de latencia

Se conserva el plan de este checkpoint; las prioridades actuales aparecen al
principio del documento y deben cerrar la incidencia antes de ampliar cobertura.

1. Conservar el candidato BIN/CUE y el checkpoint de 32 capturas nuevas, incluidos A/B/C durante CD, cierre P1/sesión y regreso visible a la demostración. Probar el mismo BIN en Saturn/MODE físico y registrar el modelo/región y la versión de MODE. Mantener separados los informes antiguos cuyos estados se perdieron.
2. Verificar P2, continuaciones y sesiones repetidas. Los selectores correspondientes están implementados, pero el cierre acreditado aquí es el primer intervalo P1 y su sesión.
3. Evaluar música, voces, efectos y sincronización durante una sesión completa con audio habilitado. El PCM breve prueba señal, no equivalencia musical.
4. Ampliar la cobertura de la retención A/B/C ya integrada, con su contrato de coalescencia y entrega al siguiente snapshot. Su antigua medición aislada de cuatro bytes libres no es el margen del build v5 actual.
5. Probar BIN/CUE en Saturn con MODE/CD, y diseñar la persistencia de puntuaciones/configuración después de validar el flujo normal.

Los comandos de captura breve y continuación sin vídeo están en [RECUPERAR.md](RECUPERAR.md). Cada continuación conserva y verifica su estado fuente; no equivale a un nuevo arranque. La revisión de evidencia distingue integridad, efectos de un servicio, atribución de controles y observación visual.

## Reglas para no perder el punto

El complemento v4 preservado es `TecmoWorldCup98_R03_Cierre_Audio_20261129.zip`: 91.593.953 bytes, 152 entradas, SHA-256 `2c96339c908e9b38a572bf20f854fbf33d5a66b02c5f08e58018c183729d3034`. Está vinculado al commit de fuentes `c153e2f16feb3a26b38e9232896645df898e9178`. Conserva la imagen ejecutada y los estados de las 17 capturas nuevas, los vídeos, el WAV y el MOV originales del audio, además del MP4 de vista. La identidad y el índice están en `checkpoints.json`; no contiene las distribuciones de BIOS, SDK o emulador.

Conserva los manifests y las evidencias históricas. Antes de cambiar el disco, congela el build correspondiente a cualquier estado que vaya a verificarse después. Mantén separados los informes de host y los de ejecución SH-2. Actualiza este archivo con la dependencia realmente observada y guarda el código junto con los contratos que justifican cada parche.

El checkpoint completo anterior, guardado antes de integrar la entrada y el respaldo nativos, se identifica en `checkpoints.json`. El repositorio conserva las fuentes posteriores y sus informes. Los discos, recursos y estados binarios continúan siendo archivos locales/de checkpoint, excluidos del repositorio público.

El complemento `TecmoWorldCup98_R03_EjecucionOriginal_20261129.zip` conserva los discos exactos de entrada nativa y respaldo nativo, sus kernels/manifiestos y los estados de run03 a run07. SHA-256: `8f43140af4cc07108af4b9965d9a7e54e6cc12250612b93d096a3a7cce27df11`; 23.920.361 bytes. Las fuentes del build están en el commit `13cf41229d4020004d1a1aae0caa8e4a36f3f0fd`; el diagnóstico posterior se conserva en los commits siguientes.

## Fallo posterior observado: run06

La ejecución de 100 segundos termina normalmente como proceso de emulador y conserva la identidad del disco, pero el programa emulado falla. El informe en `0x06003058` ya no contiene su firma `TWK4`; aparecen valores repetidos `000003f1/00000002`. Difieren 8.517 de los 9.048 bytes inicializados del kernel.

Registros capturados: PC `0x00000183`, SP `0x03542e44`, PR `0x0605edde`, GBR `0x060ffc00`, VBR `0x06000000`. El estado tiene SHA-256 `ad420e18e58edafc492a783b01680e6f783b4e6a1659416cc49b57fe15251a6f`. Los registros finales aislados no identifican la primera escritura; se han contrastado con la tarea RTC intacta en run07 y el código original.

El proceso `0x0d`, instalado desde `0x06005782`, ejecuta la guarda de segundos en `0x06036b78`. El callback `0x06036bd4` borra un MiB de LWRAM y otro de HWRAM mediante el helper DMA `0x06009bfe`. En run06, el DMA del esclavo termina con origen `0x06000000`, destino `0x06100000` y `CHCR=0x4a03`, coherente con la segunda operación. La reconstrucción, los checks de bytes fuente y el extractor reproducible están en `native_cd_r03/boot_analysis/rtc_guard/`.

## Estado histórico íntegro: run07

La captura de 70 segundos tiene cero diferencias en los 9.048 bytes inicializados del kernel, 3.033 ticks de entrada y 17 lecturas terminadas. Los registros finales incluyen `SORA0.DAT` (27.108 bytes), `TEXGK1.DAT` (30.044) y `TEXSTDM1.DAT` (52.000). La búsqueda/lectura siguiente de `STDM1.DAT` a `0x060bc000` está en curso. El lector y sus errores permanecen íntegros; la guarda RTC pendiente se analiza por separado y no queda cubierta por el resultado general del verificador de kernel.

## Incidencia de captura conservada

`run11_start` solicitó cinco segundos de vídeo y agotó el espacio al escribir el MOV. Se conservaron el log, el estado y un vídeo parcial recuperado de 3,9039 s, con hashes en `capture_failure_and_salvage.json`. No tiene el recibo automático completo `run.json` y no se clasifica como captura verificada. La imagen del trofeo se volvió a obtener en `run12_start`, una captura posterior completa, con continuidad y entradas verificadas.
