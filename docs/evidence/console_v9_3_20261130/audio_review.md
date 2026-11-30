# Auditoría de audio v9.3 — bucle, tempo y salida de demo

## Resultado y alcance

Revisión de lectura realizada el 30 de noviembre de 2026 sobre `/workspace/scratch/2f91e6fc1137/tecmo-v9`, la evidencia conservada en `tecmo-v93-work` y las capturas actuales de `/tmp/tecmo-v93-runs`. No se ha ejecutado Mednafen, `build_original.py` ni modificado producción. Los únicos tests ejecutados ensamblan el pequeño veneer en un directorio temporal.

**Las nuevas capturas completas de AE CD_MODE y AF SAROO superan, cada una, 27 comprobaciones de identidad/continuidad y 16 comprobaciones conductuales: conservan señal durante tres vueltas completas de unos 59,42 s, entran en una cuarta y procesan la parada al acabar el montaje. No aparece el silencio prolongado de 122,5 s.** También pasan 11/11 pruebas de secuencia y 3/3 de salida. No he encontrado un fallo nuevo en la transformación, el tempo o el veneer del juego. Sí se corrigió una etiqueta de parámetro del analizador, con prueba negativa y positiva, sin tocar producción.

La evidencia histórica AA queda separada de estas nuevas capturas. Conservan unos 129 ms de silencio digital entre vueltas; no se describe el resultado como bucle sin pausas ni como validación auditiva completa. Los informes finales con el extractor corregido están en `/workspace/scratch/925ea4057de6/reviews/audio_ae/final/` y `/workspace/scratch/925ea4057de6/reviews/audio_af/`, con `timing.json`, `behavior.json` y los scripts exactos usados.

## 1. Código y tests comprobados

Fuentes principales:

- `native_cd_r03/original_boot/console/seq_loop.py` y `tests/test_seq_loop.py`.
- `native_cd_r03/original_boot/console/demo_stop.s` y `tests/test_demo_exit.py`.
- Integración en `console/prepare_console.py`, `prepare_payload.py`, `build_original.py` y `console/kernel_console.ld`.

La transformación exige el SHA-256 completo del `SE_05.SEQ` original. Inserta `82 00` al inicio de los eventos, rebasa las 199 referencias internas en dos bytes y termina con `82 c0`. El fichero físico conserva 10.072 bytes. Las dos longitudes nativas de PROGRAM pasan de 10.070 a 10.072; comprobar sólo el tamaño del fichero ISO habría dejado el marcador final fuera de la lectura original.

El decodificador independiente de tests expande 3.389 eventos musicales originales por vuelta y 2.450 notas; comprueba eventos, programas, controles y tiempos. El último evento está en el tick 6.648 y la última gate acaba en 6.840. El bucle espera los 192 ticks restantes antes de repetir. La canción 0 y los valores de la tabla de tempo se conservan. Se cambia únicamente el offset de retorno de tempo de 8 a 16, para saltar la entrada de inicialización de duración cero.

La regresión Y/Z está modelada con la semántica real de resta unsigned de SG_DRV 1.30: repetir la entrada `(0,500000)` deja el contador desbordado y el avance Q8 en 49. La versión actual repite `(6840,410958)`, con avance Q8 59, y conserva la inicialización de la primera pasada. El test exige varias vueltas sin esa deriva. Los bytes del driver que determinan la resta, el préstamo y los punteros están protegidos por comprobaciones de fuente.

La llamada de salida natural en `0x06006b3e` cambia a `bsr 0x06006c64`. El veneer guarda PR, llama al helper original de sonido `0x06004a08`, restaura PR/SP y salta a la limpieza original `0x06006df2`. El retorno cero original permanece en `0x06006b42`. El test ejecuta un modelo acotado del ensamblado real con un stub de sonido que destruye deliberadamente r0–r7; exige una sola parada, pila restaurada y r8–r14 intactos.

Órdenes ejecutadas, ambas con resultado OK:

```bash
PYTHONDONTWRITEBYTECODE=1 python -m unittest discover \
  -s native_cd_r03/original_boot/tests -p test_seq_loop.py -v
PYTHONDONTWRITEBYTECODE=1 python -m unittest discover \
  -s native_cd_r03/original_boot/tests -p test_demo_exit.py -v
```

Estas pruebas verifican transformación y ABI. No producen audio ni prueban una ejecución completa del juego.

## 2. Identidad de audio verificada dentro de AE

He leído directamente el directorio ISO9660 de `/tmp/tecmo-v93-runs/build_ae_reuse/game.iso`, además de calcular el hash del BIN. No he deducido la identidad de recursos sólo del manifiesto.

| Elemento | Resultado observado |
|---|---|
| AE CD_MODE BIN | `cad7f87c6b5b7abaa1ac6e604b328d482ed09e2851d5768b66a44a6a0e65f247`, 17.374.224 bytes |
| SE_05.SEQ del ISO | `05377dd70972ba04f1ccf1147b859b83bb300a8a3118d43f3dd8e0ae8105c84d`, 10.072 bytes |
| SG_DRV.DAT del ISO | `5e7f7b6b2275afaffe351267fbd382a949b12250a6feabfb36f53b030b2d3000`, 23.920 bytes |
| SE_05.BIN del ISO | `ea520e1e048450941d822afab3caeadea7e6b180072ccbc54277a71a02b0b6a9`, 398.936 bytes |
| PROGRAM.BIN del ISO | `1e13ff116d53e72db7a0c381179d19f5ea2d637a2f2f94940588df5c256a775c`, coincide con manifiesto |
| Header de canción 1 | `(resolución, entradas, eventos, bucle tempo) = (48,2,24,16)` |
| Tabla de tempo | `(0,500000,6840,410958)` |
| Marcadores | `8200` en `0x50`; `82c0` al final |
| Longitudes nativas | `2758` en offset PROGRAM `0x59dc`; `00002758` en `0x61195` |
| Salida y retorno | `b0910009e000` en PROGRAM `0x2b3e` |
| Veneer | `4f22d003400b00094f26d002402b000906004a0806006df2` en PROGRAM `0x2c64` |

Los recibos AE actuales registran PCM variable en selección, VIEW y entrada al partido. Su alcance es breve. El WAV llamado `title` incluye el arranque completo, por lo que su señal global no se puede atribuir íntegramente a la pantalla de título. El menú está en silencio digital, como registra su recibo.

## 3. Lo que AA ya midió y lo que no se puede volver a comprobar

`docs/evidence/console_v9_3_20261130_preopt/aa_demo_timing.json` y `analysis_capture/post_reset/aa_demo/timing.json` son idénticos: SHA-256 `679a806e7f0ffe11634c29d2746d0e0e79a492280e414d1f1b975c2ff22f5891`. La revisión conservada detallada es `analysis_capture/post_reset/aa_demo/AA_RETAINED_REVIEW.md`.

Su captura pertenecía al BIN AA `735c79bae290c796643b24eb3bd6a829497ed00b4fbb767babfe8c35c90a2f37`. Registró 27 comprobaciones de identidad/continuidad correctas, fuente en frame 856 y final en 13.118. La duración PCM discrepaba sólo +0,43 muestras de la duración nominal derivada de los frames. El helper original quedó con `resume_verified=false` por su heurística para reanudaciones largas; el informe conserva ese resultado y aporta pruebas independientes sin reescribirlo.

| Tramo AA | Inicio PCM no nulo | Fin de señal exclusivo | Periodo hasta siguiente inicio | Silencio de enlace |
|---|---:|---:|---:|---:|
| 1 | 16,880113 s | 76,170204 s | 59,419410 s | 129,320 ms |
| 2 | 76,299524 s | 135,592245 s | 59,421973 s | 129,252 ms |
| 3 | 135,721497 s | 195,011882 s | 59,419433 s | 129,048 ms |
| 4, parcial | 195,140930 s | 197,927732 s | Interrumpido por salida | — |

Los tres periodos completos son 2.620.396, 2.620.509 y 2.620.397 muestras; dispersión de 113 muestras, 2,562 ms. Frente a los periodos Y de 59,4412 y 71,5054 s, respaldan la corrección de tempo. El estado SCSP final conserva tempo 410.958, delta 6.840, avance/base 59 y contador `0x0019790e`, no el underflow de Y.

`busy` cayó entre 197,747550 y 197,764233 s nominales; escena 3 pasó a 0 entre 197,814283 y 197,830967 s. El PCM final terminó en 197,927732 s y dejó 6,643311 s de cero exacto. El historial retenido contiene `0d,0c,08,05,01,02`, con inicio y parada posteriores de secuencia 0; el estado final de esa secuencia es cero. Son indicios concordantes de salida natural con entrada neutral.

El baseline conservado tuvo 59,289728 s de señal y luego unos 122,4943 s de silencio mientras continuaba el montaje. AA muestra señal después de ese límite durante varias vueltas. Sus tres silencios interiores ≥100 ms suman 0,387619 s.

**Límites:** se perdieron los WAV/MCA/traza originales de esa ejecución. Las rutas pueden volver a existir ahora con capturas nuevas; sólo los hashes originales distinguen ambos linajes. La revisión de extractos disponibles no permite afirmar una nueva verificación del PCM completo. Tampoco hubo vídeo sincronizado ni escucha. El historial circular SCSP no fecha exactamente las llamadas ni garantiza contener comandos anteriores que ya se sobrescribieron.

### El descanso inicial original y los enlaces

La lectura independiente de los eventos originales muestra que la primera nota llega al tick 12. Al preservar la partitura completa y repetirla en 6.840, la primera nota siguiente queda en 6.852. Los 12 ticks representan aproximadamente 104,1 ms usando el avance Q8 59 y el poll nominal de 2 ms. Esto es compatible con parte de los 129 ms medidos, pero no prueba la causa completa de ese silencio PCM: envolventes, driver y temporización real también intervienen. No se debe recortar la cola de 192 ticks sólo para ocultar el hueco; ese cambio anticiparía el bucle respecto de la última gate original.

## 4. Nueva captura completa AE: resultados

La captura `/tmp/tecmo-v93-runs/ae_demo` se analizó después de terminar, contra su freeze AE exacto, con `analyze_demo_capture.py`. Su WAV original, MCA fuente/final, recibos y traza estaban disponibles: estos resultados se vuelven a comprobar sobre datos raw, sin reutilizar los perdidos de AA. Las entradas protegidas conservaron sus hashes durante el análisis.

| Comprobación nueva | Resultado |
|---|---|
| Identidad y continuidad | 27/27 condiciones pasan; fuente frame 935, primera muestra observada 950, final 13.172 |
| WAV | 9.003.191 frames PCM, 204,153991 s; SHA `2c19101cc1f9db72f2fcf80f0c1f41dff12d0c323b79ad55528c2f2318ffcc37` |
| PCM | SHA `620324544182fa590a0771be47a7e8f9f95eae3e11520c92ec2820fff572b231` |
| Duración PCM frente a frames | +1,805 muestras (+40,93 microsegundos), dentro de la tolerancia declarada de un frame; no es coincidencia dentro de una muestra |
| Señal medida | 14,328073–196,094218 s |
| Tres periodos completos | 59,419048 / 59,421315 / 59,418367 s; 2.620.380 / 2.620.480 / 2.620.350 muestras |
| Dispersión de periodos | 130 muestras, 2,948 ms |
| Cuarta pasada parcial | 192,586803–196,094218 s; 3,507415 s |
| Huecos internos ≥100 ms | 129,388 / 129,252 / 128,934 ms; total 0,387574 s |
| Mayor cero interno más breve | 297 muestras, 6,735 ms |
| Montaje | `busy` sube en frames 1.696–1.697 y cae en 12.685–12.686; ambos extremos observados, entrada neutral |
| Fin del montaje nominal | 196,029167–196,045850 s; el PCM termina 48,368–65,051 ms después |
| Escenas observadas | 1 → 3 → 0 → 1 |
| Tempo final | 410.958 microsegundos, delta 6.840, avance y base 59, contador `0x0019187d` |
| SEQ en SCSP | Derivado completo, único, en `0x6c656`; mismo SHA que el recurso ISO |
| Historial procesado | `0d,0c,08,05,01,02`; stop de seq0 posterior a start de seq0 |
| Estado final seq0 | 0, detenido |
| Cola tras última señal | 8,059773 s de cero exacto en ambos canales |

El análisis suplementario relee el WAV y vuelve a comprobar ambos hashes, detecta los intervalos de silencio y exige expresamente continuidad posterior a la primera vuelta, montaje completo, ausencia de un silencio interno de un segundo, tempo final correcto, parada procesada y cola final silenciosa. Pasan las 16 condiciones.

Las envolventes RMS estéreo de 10 ms de las pasadas 2 y 3 correlacionan 0,9339 y 0,9499 con la primera, alineadas por el primer PCM no nulo; el mejor desplazamiento dentro de ±50 ms es 0 ms en ambos casos. Esto respalda la repetición temporal del material; no equivale a identidad de onda ni a escucha. La primera pasada AE dura tres muestras menos que la medición histórica del baseline, una diferencia de unos 68 microsegundos. No se puede comparar su PCM completo con ese baseline perdido.

El helper original sigue con salida 1, `resume_verified=false`, `audio_recording_validated=false` y `observer_success=false`, por la condición conservadora `source_frame_count_exceeds_short_fresh_boot`. Estos campos no se han reetiquetado. Las 27 comprobaciones independientes verifican la fuente copiada, avance completo, identidad de imagen, estado final y duración PCM, y las 16 condiciones suplementarias verifican el comportamiento pertinente a la incidencia.

No se ha hecho escucha, no hay vídeo sincronizado de esta ejecución ni traza continua de cada escritura musical. Esta captura prueba AE CD_MODE; AF se comprobó con su propia captura, como se detalla a continuación. La salida anticipada por START se comprobó por separado.

### Captura AF SAROO y comparación entre perfiles

AF es el BIN `a0f4113cb75a5980f7d590414344a3d4b89c9f17aafa15ac5d3d566bace590ce`, congelado en `/tmp/tecmo-v93-runs/build_af_reuse`. Se analizó `/tmp/tecmo-v93-runs/af_demo` con el extractor corregido y se volvió a leer su WAV para las medidas conductuales. Fuente frame 934, primera observación 951 y final 13.180. La grabación dura 204,304104 s y difiere sólo +0,19 muestras de la duración nominal derivada de frames.

| Medida | AE CD_MODE | AF SAROO |
|---|---:|---:|
| Periodo 1 | 59,419048 s | 59,419048 s |
| Periodo 2 | 59,421315 s | 59,421270 s |
| Periodo 3 | 59,418367 s | 59,418390 s |
| Dispersión de periodos | 2,948 ms | 2,880 ms |
| Hueco de enlace 1 | 129,388 ms | 129,252 ms |
| Hueco de enlace 2 | 129,252 ms | 129,116 ms |
| Hueco de enlace 3 | 128,934 ms | 128,980 ms |
| Señal medida desde el origen de cada WAV | 14,328073–196,094218 s | 14,344717–196,110907 s |
| Cuarta pasada parcial | 3,507415 s | 3,507483 s |
| Cola final exacta a cero | 8,059773 s | 8,193197 s |

AF observa el montaje activo desde frames 1.696–1.697 hasta 12.686, sin censura y con entrada neutral; las escenas recorren 1 → 3 → 0 → 1. Conserva el mismo tempo final 410.958, avance 59 y contador `0x0019187d`. El bloque final de trabajo de secuencia 0, el bloque de tempo y los seis registros de historial procesado son idénticos a AE; ambos registran start seguido de stop de secuencia 0 y estado final detenido.

El contraste directo de los dos ISO encuentra idénticos SG_DRV.DAT, SE_05.BIN y SE_05.SEQ, con los hashes de la sección 2. Los periodos AF difieren de AE en 0, −2 y +1 muestras. Sus envolventes RMS por pasada tienen correlaciones 0,9887 / 0,9757 / 0,9781 entre perfiles al alinear cada primer sonido. Los PCM completos son distintos; no se afirma identidad de síntesis. `audio_af/profiles_comparison.json` conserva esta comparación y `compare_profiles.py` la reproduce.

El WAV AF tiene SHA-256 `12fcab547af232a1d7ec0d211cfe3c91073c0dac21f26246d33e6dd7a9954a42` y su PCM `5974ee0be2d1a11f8e3ef2f3afad6d1d6220c25277fb920ae48c6d1df5644c5c`. El helper conserva el mismo resultado conservador 1/false que AE, sin reetiquetarlo. Pasan las 27 comprobaciones independientes y las 16 conductuales.

### Criterios y órdenes de reproducción

Para repetir el alcance en otro candidato, conservar el mismo BIN, CUE, BIOS, manifiesto, kernel, fuente MCA y recibo. Comenzar antes del montaje, cruzar al menos un retorno musical y alcanzar su salida natural con entrada neutral. Observar expresamente:

1. Identidad/continuidad del estado fuente, la traza y el estado final; hashes de WAV/PCM coincidentes con recibos; duración PCM frente a frames nativos dentro de la tolerancia declarada.
2. `busy` sube y cae dentro del tramo, con `censored_start=false` y `censored_end=false`; escena 3 sale a 0 y vuelve a 1. No basta el nombre del directorio ni los 180 s pedidos al host.
3. Señal posterior a la primera vuelta y hasta el final de actividad, con todos los intervalos de cero exacto localizados. Separar carga inicial, enlaces musicales y cola posterior a la parada.
4. Periodos medidos por hitos PCM comparables. Al menos dos vueltas completas permiten comprobar deriva; tres dan un contraste mejor. No contar la última vuelta cortada por salida como periodo completo.
5. Tempo final compatible con 410.958/59, no 500.000/49 con contador cercano a `2**32`. El puntero de bucle guardado demuestra que se leyó el marcador inicial; por sí solo no cuenta vueltas.
6. Historial con stop `02` de secuencia 0 posterior a start `01`, estado final 0 y una cola PCM silenciosa posterior al fin. Un punto final silencioso por sí solo no demuestra la parada correcta.

**Advertencia de alcance del analizador:** `all_independent_checks_pass` agrupa identidad, continuidad y validez PCM. No exige que el montaje haya terminado, que la música repita o que aparezca el stop. Esas condiciones se deben evaluar en los campos de comportamiento anteriores aunque las 27 comprobaciones pasen.

### Órdenes disponibles para root, en serie

La captura larga ya se ejecutó para AE mediante el coordinador existente. No repetirla sobre las mismas rutas ya ocupadas; la siguiente orden documenta la receta:

```bash
python /workspace/scratch/2f91e6fc1137/tecmo-v93-work/capture_final_v93.py ae demo
```

Ejecuta `observe_audio_loading.py` con `--audio`, fuente `ae_title`, observación cada 10 ms del host y duración solicitada 180 s. Ese tiempo es un límite del helper, no una prueba de haber alcanzado la salida. Si falta la salida, conservar el resultado y completar sólo el tramo necesario; una frontera entre procesos debe quedar declarada.

Al terminar, usar un directorio de análisis nuevo. En esta auditoría se empleó `/workspace/scratch/925ea4057de6/reviews/audio_ae`; esta variante conserva una ruta alternativa nueva:

```bash
python /workspace/scratch/925ea4057de6/reviews/audio_ae/analyze_demo_capture_seqparam_v93.py \
  --repo /workspace/scratch/2f91e6fc1137/tecmo-v9 \
  --build /tmp/tecmo-v93-runs/build_ae_reuse \
  --run /tmp/tecmo-v93-runs/ae_demo \
  --out /workspace/scratch/2f91e6fc1137/tecmo-v93-work/analysis_capture/ae_demo_final \
  --expected-bin-sha256 cad7f87c6b5b7abaa1ac6e604b328d482ed09e2851d5768b66a44a6a0e65f247 \
  --compare /workspace/scratch/2f91e6fc1137/tecmo-v93-work/analysis_capture/post_reset/baseline_demo/timing.json
```

`--compare` utiliza una medición histórica, no vuelve a validar el baseline perdido. El argumento `--build` debe ser el directorio que identifica el observador: el analizador comprueba también igualdad de ruta resuelta, además de hashes. Usar una copia idéntica en otra ruta sin adaptar la evidencia provocará un fallo legítimo de esa condición de procedencia.

La salida anticipada normal por START se ejecutó por separado para AE; la orden documenta la receta:

```bash
python /workspace/scratch/2f91e6fc1137/tecmo-v93-work/capture_final_v93.py ae demo_exit
```

Verificar primero que `demo_mid` realmente esté en escena 3, con montaje y secuencia activos. Sus esperas 12+8 s son una receta, no una garantía de punto nativo. La prueba con START no debe pasar el requisito de entrada neutral del analizador de salida natural; revisar su evento validado, su nuevo historial stop, escena de llegada y cola de audio como caso independiente.

El capturador audiovisual `native_cd_r03/tools/capture_audio_resume.py` conserva MOV+WAV en ventanas de 1–5 s. Se puede usar desde un checkpoint previo al enlace o a la salida para revisión visual/auditiva. `review_audio_v92.py` admite `--movie` para cotejar exactamente PCM MOV/WAV. No grabar toda la demo en MOV crudo si sólo se necesita verificar las fronteras.

### Puntos nativos y medidas

| Dato | Punto/interpretación |
|---|---|
| Frame nativo | `_twc_native_frame_state`, palabra 8 |
| Escena | HWRAM `0x060792a5`, byte |
| Montaje | `busy=0x06095684`, script inicial `0x06095688`, cursor visual `0x0609568c` |
| Puerta demo | `0x0607650e`, `0x0607652c`; no son historial musical SCSP |
| SCSP seq0 | Estado byte `0x0780`; trabajo de eventos `0x4d7c` |
| Punteros seq0 | Cursor `0x4d7c`, inicio loop `0x4d80`, base eventos `0x4d88`, próximo tempo `0x4d8c`, inicio loop tempo `0x4d90` |
| Tempo seq0 | Base `BE32[SCSP+0x450]+0x2100`; resolución +6, tempo +8, delta +0x0c, avance +0x14, contador tempo +0x1c, avance base +0x30 |
| Historial SCSP | `0x0800..0x1000`, entradas de 16 bytes; próximo offset en `0x041a` |
| Formato de MCA | Deshacer el intercambio de cada palabra de 16 bits antes de interpretar el mapa CPU; verificar prefijo contra SG_DRV original |
| PCM | PCM16 estéreo 44.100 Hz; índices de muestras, ceros simultáneos de ambos canales, RMS por canal/100 ms, picos y rails |

Usar índices PCM y contadores nativos para duraciones. `host_elapsed` ordena observaciones y no mide tiempo emulado. Separar los cursores del montaje visual y de la música. Retener WAV/MCA/JSONL y recibos de la captura nueva en un lugar duradero antes de depender de ella para la entrega.

## 5. Pausa, Resume, retorno y salida de demo por START

Los seis casos nuevos de cada perfil se revisaron con `review_audio_v92.py` sobre sus WAV/MCA originales: todos pasan identidad, continuidad de estados y hashes PCM. El script usado está preservado como `audio_ae/review_audio_v92_snapshot.py`. `controls_behavior_review.py` vuelve a leer los extremos nativos y el PCM, decodifica correctamente los controles de secuencia y conserva los resultados en `audio_ae/final/controls_behavior.json` y `audio_af/controls_behavior.json`. Los seis casos conductuales pasan en cada perfil.

| Captura AE | Duración | Resultado relevante |
|---|---:|---|
| Pausa | 3,186531 s | Pasa pantalla 0 → 4, sigue PCM hasta la última muestra y secuencia 7 activa |
| Mantener pausa | 3,303311 s | Pantalla 4 permanece; reloj nativo 3.696 → 3.696 mientras avanzan 198 frames; PCM hasta la última muestra y secuencia 7 activa |
| Resume | 3,319955 s | Pantalla 4 → 0 y reloj 3.696 → 3.834; PCM hasta la última muestra |
| Retorno desde menú de pausa | 5,605601 s | Nuevo stop de secuencia 7, escena 1, todas las secuencias detenidas y 4,429728 s finales de cero |
| Combinación de retorno a título | 6,723401 s | Nuevos stops de secuencias 6 y 7, escena 1, todas detenidas y 6,163946 s finales de cero |
| START durante la demo | 5,622268 s | Fuente escena 3, busy 1 y seq0 activa; destino escena 1, menú 1, busy 0; nuevo stop seq0 y 4,620317 s finales de cero |

El timer de partido de esta ventana breve permanece en 90, también después de Resume; el avance comprobado es el del reloj nativo. No se infiere identidad de música/efectos ni una hora exacta de parada a partir del historial circular. La validación completa de actores y controles corresponde a su revisión específica.

En AF también hay PCM hasta la última muestra de pausa (3,253220 s), mantener pausa (3,269932 s) y Resume (3,336667 s). Durante el hold su reloj permanece en 3.663 mientras pasan 196 frames; tras Resume avanza a 3.804. El retorno desde pausa deja 4,397778 s a cero, la combinación a título 6,179751 s y START desde la demo 4,653673 s. Los stops nuevos corresponden respectivamente a secuencia 7, secuencias 6/7 y secuencia 0. En START, la fuente está en escena 3, busy 1 y seq0 activa; el destino está en escena 1, menú 1, busy 0, con todas las secuencias detenidas.

## 6. Corrección del extractor SCSP, separada del juego

El analizador anterior calculaba `sequence_parameter` a partir del byte 1 del registro. El driver SG_DRV 1.30 lee el parámetro real en el **byte 2**, y usa sus tres bits bajos para seleccionar la secuencia:

- `0x132c..0x1330` lee el comando y avanza A0 dos bytes antes de despachar.
- `0x1348..0x1354` copia esa cabecera de dos bytes y los parámetros al historial.
- `0x18f2` y `0x1910` toman el primer parámetro en D0 para start/stop.
- `0x4108` aplica `ANDI.W #7,D0` y selecciona el control de secuencia.

El registro real de retorno AE `02000700000000000000000000000ed0` es un stop de secuencia 7. El extractor anterior devolvía 0. `test_seqparam.py` compila y ejecuta la expresión efectiva del analizador, sin lanzar la auditoría completa: ese caso **falla antes con `0 != 7`** y pasa después. El caso real `020000000000000000000000000062d7` debe devolver 0 y pasa en ambas versiones. Los logs rojo/verde y la procedencia están en `seqparam_before_test.log`, `seqparam_after_test.log` y `seqparam_correction.json`.

La copia nueva `audio_ae/analyze_demo_capture_seqparam_v93.py` sustituye únicamente la expresión semántica y añade su explicación. El analizador antiguo y los informes históricos se conservan intactos. AE se volvió a analizar en un directorio final nuevo con la copia corregida; se comprobó que PCM, traza, montaje, alineación y registros de comandos de su demo son iguales, porque los start/stop de esa ejecución sí pertenecían a seq0. AF usa directamente la copia corregida. Los informes finales ya decodifican el parámetro real.

## 7. Precaución con un revisor estático antiguo

`analysis_demo/review_linked_demo_profile.py` tiene expectativas exactas de layout de AA/AB: por ejemplo `_console_runtime_end==0x002f6e28`, direcciones del helper de reset y literales del transfer. AE termina en `0x002f6fe4`. Ejecutarlo sin actualizar justificadamente esas expectativas produciría fallos por diferencias de layout, aunque los campos de audio antes enumerados coincidan. No eliminar los checks ni presentar un fallo de layout como fallo musical. Los bytes de audio y de salida del ISO AE sí se comprobaron directamente en esta revisión.

No se propone ningún cambio adicional de producción con la evidencia actual. Las demos completas y los seis casos cortos de cada perfil AE/AF quedan medidos sobre raw nuevo. No se ha realizado escucha completa ni prueba física de Saturn/MODE/SAROO.
