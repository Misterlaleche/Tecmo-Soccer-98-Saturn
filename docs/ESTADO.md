# Estado de continuidad — 29 de noviembre de 2026

## Punto actual

**El motor original ya ejecuta el partido Japón–Escocia desde CD, y el movimiento y una acción de P1 están verificados.** El recorrido parte de un arranque nuevo (`run16`), acepta moneda y START, cambia de Brasil a Japón mediante derecha, confirma con A antes del timeout y atraviesa VIEW MODE. `run20_video` muestra campo, jugadores, marcador 0–0 y reloj 77. Conserva **93 lecturas completas, 88 ajustes RTC, kernel intacto y cero errores o trampas registrados**.

La falta de respuesta del mando quedó aislada: el VBlank original iniciaba INTBACK asíncrono mediante SGL antes de llamar al lector nativo `0x610`. El lector encontraba ocupado el SMPC en cada interrupción del menú. `--input-before-intback` reordena un bloque comprobado de 60 bytes, conserva las dos rutas, la espera FRT, el guard de ocupado y el callback posterior. No aumenta el kernel. El arranque nuevo pasa de las 3.681 muestras del perfil anterior a **9.631 muestras / 9.631 interrupciones, con cero ocupado**. La revisión del bloque cubre 512 casos de ABI/rutas y tres mutaciones inseguras rechazadas; la comprobación del disco obtiene los bytes realmente ejecutados.

La navegación `run16_right` cambia el identificador original de equipo 0→1 y el cursor de columna 1→2, con 117 muestras nuevas y 12 comprobaciones específicas. La primera A coincidió con una carga de texturas y no se acredita. La rama `run17_confirm_a` llega a contador cero y se conserva como ambigua. La evidencia de confirmación es `run17_menu_ready` → `run17_a_early`: contador 9→8, R11 −1→0, continuación de tarea `06051bb8`→`06051c14`, y 63 llamadas al temporizador más 56 frames de espera explican exactamente los 119 frames observados. Las **16 comprobaciones de A antes del timeout** pasan.

Dentro del partido, dos ramas desde el mismo estado contrastan ausencia de entrada y derecha. Las **19 comprobaciones de movimiento** vinculan el actor 2 al jugador humano/puerto 0 y verifican que su dirección objetivo y orientación pasan al valor exacto `4000` de la tabla original. Su tarea cambia de espera a movimiento/deceleración. Las ramas avanzaron 100 y 102 frames: esa diferencia se registra y no se atribuye toda la trayectoria al botón. La continuación `run22` mantiene el encuentro activo otros 85 segundos; `run22_video` muestra Japón 0–Escocia 1, un saque del portero japonés y reloj 16.

La captura `run21_action_a` verifica una acción A mediante la pila real del actor: selector 1, actor 3, puerto humano 0 y cadena `0601ae2c` → `0601b5c6` → `06027268`, suspendida en `06027340`. Pasa **16 comprobaciones específicas** y avanza 83 muestras / 83 interrupciones, sin ocupado. La prueba no asigna una etiqueta de tiro o pase sin comprobar el contrato correspondiente.

**La siguiente dependencia ya está observada en `run25`: `0x688/0x20`, cierre del tiempo de P1.** La llamada ocurre en `06005d64`, con retorno `06005d68`, tras 103 lecturas completas. La fase 255 es una parada deliberada; error cero y kernel intacto. Pasa 15 comprobaciones del servicio terminal esperado, y no se presenta como progreso activo ni cierre completo. La captura previa `run23_video` muestra la escena del árbitro; `run24` ya había completado 101 cargas. El estado terminal tiene SHA-256 `c7215e9af9afead93fa6195fe8c569949abd19bb4d5876e664b961fbd39d49cd`.

El residente termina en `0x06003cd8`, con **40 bytes libres**. El kernel sigue teniendo SHA-256 `78ed6d24bf4f8175a36fb96a79da35c4a3dc293c82706bf1e703c36697445493`; el disco actual es `145c51c51db1e7d8bbafcd4c1343e3f9ae6b9c517192bf6efc08799abdc07d49`. Hay 62 parches comprobados del programa. El informe continúa en v4/208 y solo retiene START; no debe confundirse con el prototipo aislado de retención A/B/C/START, medido pero sin integrar ni ejecutar.

Las marcas `0x688/0x00/0x10/0x11` usan el reloj canónico y están integradas. En `run16`, sesión y P1 conservan 7.710 y P2 permanece cero. Los comandos de acumulación `0x01/0x20/0x21` siguen produciendo una trampa registrada. El prototipo completo excede el límite del residente y no se ha ejecutado. Audio audible, todos los modos/acciones, finalización del partido y Saturn/MODE físico siguen pendientes.

El detalle de controles, identidades, resultados negativos y reproducción está en [CONTROLES_Y_PARTIDO.md](CONTROLES_Y_PARTIDO.md). Los checkpoints anteriores `run13` (START aceptado, siguiente servicio de tiempo) y `run14`/`run15` (TEAM SELECT con conflicto de muestreo) permanecen preservados con sus propios discos y fuentes.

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

Las verificaciones de `original_boot` están en `native_cd_r03/original_boot/evidence/runNN/independent_validation.json`. `observed.json` conserva los campos decodificados y `run.json` la identidad del disco/BIOS/estado y los argumentos del emulador. Un verificador aprobado acredita su alcance concreto; no convierte una captura parcial en juego completo.

## Configuración nativa actual

```sh
python3 native_cd_r03/original_boot/build_original.py \
  --retail-handoff --game-adapters --native-input --native-backup \
  --region-word 0x4000 --rtc-guard-trace --rtc-io-rebase \
  --start-edge-latch --timing-begin --input-before-intback
```

Se usa el perfil explícito USA ST-V (`0x4000`, límite de 24 créditos), un slot 0 nuevo, mandos digitales y respaldo volátil. La región de ejecución del emulador se fija aparte. La inyección por SDL demuestra moneda, crédito, inicio aceptado, selección/confirmación de equipo y movimiento de P1 dentro del partido.

El mapa de esta configuración termina en `0x06003cd8`, a **40 bytes** del límite `0x06003d00`. El helper RTC ocupa 336 bytes de código y cero BSS; START ocupa 108 bytes y cero BSS; las tres marcas `0x688` ocupan 92 bytes y cero BSS. Se conservaron las comprobaciones al compartir dos helpers equivalentes. El informe v4 sigue midiendo 208 bytes con un registro de archivo y su FNV: `trap_r0` cuenta ajustes RTC y `trap_r1` conserva flancos START mientras no sea terminal; una trampa reemplaza ambos por los registros capturados. No se movieron las fronteras de BIOS, programa ni ventana privada.

El adaptador de tablas CAPA/ACCT tiene una ruta directa distinta. CAPA inicial ocurre antes de la primera muestra de la guarda. ACCT (224 KiB) sigue sin envolver; se completó en `run09` sin provocar un rechazo, pero eso no demuestra que todos sus futuros tiempos de carga queden cubiertos. La cobertura está documentada en `boot_analysis/rtc_guard/cd_boundary_coverage.json`.

El perfil `--timing-begin` enlaza únicamente `0x00/0x10/0x11`. Todas las operaciones tienen referencia comprobada en host, pero el módulo completo requiere 320 bytes adicionales respecto a este subconjunto: el prototipo enlazado supera el límite en 280 bytes y fue rechazado por el enlazador. Esa medición no se ejecutó ni sustituyó el disco. El reloj compartido sigue siendo `frame.clock_counter`; no existe un segundo reloj.

## Resultados concretos de run05

- 1.842 ticks de entrada, sin error en la entrada ni el estado de frame.
- 592 muestras de mandos y 1.250 ciclos que conservaron la muestra anterior porque el SMPC estaba ocupado.
- Siete lecturas completas de ocho iniciadas; seis llamadas de lectura ordinaria y dos protegidas.
- `TECMO.DAT`: 56.980 bytes; FNV `5797cf22`, llamado desde `0x06005130`.
- `TITLE_W.BIN`: 315.936 bytes; FNV `70595bdd`, llamado desde `0x060051f8`.
- `CAPA_TBL`: 32.768 bytes; FNV `98a6882f`; analizador original llamado.
- Cuatro transiciones del puente de sonido: dos `SNDOFF` y dos `SNDON`, respuestas correctas.
- Lectura de `SE_05.BIN`, de 398.936 bytes, todavía en curso al cerrar la captura.

Los cuatro últimos registros del informe residente forman un anillo; un registro ausente del final no implica que nunca se haya leído. Las capturas de 25 y 50 segundos sobre la misma imagen demuestran progreso de lectura y descartan atribuir la primera captura parcial a un bloqueo.

## Siguiente trabajo

1. Integrar el cierre `0x688/0x20` observado en `run25`, resolviendo antes el déficit de espacio del residente. Verificar con imagen y arranque nuevos la transición posterior al encuentro.
2. Decidir la integración de retención A/B/C a partir del fallo de pulsación durante carga ya observado. El prototipo cabe con cuatro bytes libres, pero exige informe v5 y conserva una semántica de eventos fusionados sin caducidad por contexto.
3. Confirmar sonido y nuevas cargas/modos. Ampliar la frontera RTC de ACCT solo con evidencia que lo requiera.
4. Probar el BIN/CUE en Saturn con MODE/CD y registrar hardware/configuración.
5. Diseñar la persistencia de puntuaciones/configuración cuando el flujo normal esté validado.

Los comandos de captura breve y continuación sin vídeo están documentados en `original_boot/README.md` y `boot_analysis/input_injection/README.md`. Cada continuación conserva y verifica el estado fuente; no equivale a un nuevo arranque.

## Reglas para no perder el punto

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
