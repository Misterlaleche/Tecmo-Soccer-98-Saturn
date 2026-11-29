# Estado de continuidad — 29 de noviembre de 2026

## Punto actual

**El programa original ya ha aceptado START.** `run13` es un arranque nuevo de 180 segundos con una moneda y una pulsación de START entregadas mediante SDL. El estado registra una moneda procesada, un crédito concedido, **un inicio P1, cero créditos restantes y la máscara original de jugadores en 1**. Después de 57 lecturas completas llega a una parada controlada en el servicio `0x688`, selector `0x00`, desde `0x0600589c` (retorno `0x060058a0`). Ese servicio de tiempo es la siguiente dependencia real.

La retención de flancos añade 108 bytes de código y cero BSS. Después de cada `0x610` correcto conserva únicamente los bits nuevos de START; el final de la captura original de entrada consume esos bits una vez y sustituye solo los dos flancos START del paquete. No se modifica el saldo ni la decisión del juego. Las pruebas de host cubren 310 aserciones; la integración final pasa 36 comprobaciones independientes. El estado real pasa 15 comprobaciones del residente y 18 de integridad más ocho resultados explícitos de aceptación. El verificador de progreso activo falla correctamente en esta captura porque el siguiente servicio ha detenido la ejecución.

Disco ejecutado: `9296aa20830fcba87d4d54bdf5105aef29fa91d86982a3ebe5b315e1b3728458`. Kernel: `c531c98eed5b0589940a83723a1ace2e6499bffb92fe40d3c471beb6008bcb75`. Estado: `f4b89317f58470572e3f2ff7067ca9b2deab177d1342a88ba434dce2146ed4e3`.

### Continuidad RTC y presentación verificadas antes de START

La adaptación del reloj ya se ha ejecutado: `original_boot/run09`, un arranque de 110 segundos, termina con el motor original activo, **38 lecturas completas, 33 ajustes de la observación RTC, kernel intacto y cero errores registrados**. El verificador residente pasa 13 comprobaciones y el específico de continuidad otras 13. Una continuación neutral de dos segundos conserva el mismo estado y avanza 104 frames y una lectura adicional.

La captura histórica `run09_controls` envía L y START como eventos normales de teclado SDL que Mednafen transforma en mando Saturn. La pulsación y liberación de L añade **una moneda procesada, un crédito concedido y un crédito disponible**; la publicación privada del crédito coincide y ambos mandos terminan neutros. START no fue aceptado en esa captura, anterior al latch; el motor seguía en una lectura de CD. La investigación posterior identificó el flanco transitorio perdido entre la actualización VBlank y la captura del bucle principal. Las continuaciones conservan ese crédito y alcanzan 72 lecturas y 67 ajustes RTC (`run12`).

El fallo anterior quedó aislado en `run08`: la guarda original seleccionó el callback que borra ambas RAM con segundos guardados `45` y actuales `22`, después de 24 lecturas. La traza se detuvo antes de enviarlo al esclavo y conservó el kernel. El código inspeccionado demuestra que el lector de CD es síncrono y no reanuda el planificador cooperativo, mientras las interrupciones sí pueden actualizar el reloj.

La compensación comprueba la tarea/continuación conocida y la validez de los segundos antes de cargar. Solo una operación completada puede actualizar el R13 guardado, después de volver a comprobar la identidad y que ese R13 no cambió. Un rechazo previo, datos BCD inválidos, fallo de lectura o contexto cambiado no se perdonan. La regla no verifica el tiempo transcurrido con un segundo reloj: un cambio válido del RTC durante la propia carga puede quedar absorbido por esta política explícita.

**Todavía no se ha verificado un partido jugable, el audio audible o Saturn/MODE físico.** La captura verificada `run12_start` muestra la escena original del trofeo/París con «PRESS START BUTTON» y «CREDIT 1». Los períodos negros intermedios corresponden a un fundido del guion de escenas, comprobado por sus opcodes y registros de color; la pantalla VDP2 sigue activada. Los vídeos son capturas del emulador y no imágenes reconstruidas.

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

Las verificaciones de `original_boot` están en `native_cd_r03/original_boot/evidence/runNN/independent_validation.json`. `observed.json` conserva los campos decodificados y `run.json` la identidad del disco/BIOS/estado y los argumentos del emulador. Un verificador aprobado acredita su alcance concreto; no convierte una captura parcial en juego completo.

## Configuración nativa actual

```sh
python3 native_cd_r03/original_boot/build_original.py \
  --retail-handoff --game-adapters --native-input --native-backup \
  --region-word 0x4000 --rtc-guard-trace --rtc-io-rebase --start-edge-latch
```

Se usa el perfil explícito USA ST-V (`0x4000`, límite de 24 créditos), un slot 0 nuevo, mandos digitales y respaldo volátil. La región de ejecución del emulador se fija aparte. La inyección por SDL demuestra moneda, crédito e inicio aceptado. El movimiento durante un partido sigue pendiente.

El mapa de esta configuración termina en `0x06003ce8`, a **24 bytes** del límite `0x06003d00`. El helper RTC ocupa 336 bytes de código y cero BSS. Para integrarlo se eliminaron contadores opcionales de llamadas y se redujo el anillo de archivos de cuatro a un registro, manteniendo el FNV de cada lectura. La incorporación de START recupera 112 bytes de stubs y arranque que no eran necesarios en el perfil completo. Los stubs se enlazan por nombre en secciones independientes y se comprueba cada destino de salto. No se movieron las fronteras de BIOS, programa ni ventana privada. El informe es versión 4, 208 bytes: `trap_r0` cuenta ajustes RTC y `trap_r1` conserva flancos START solo mientras no sea terminal; una trampa reemplaza ambos por los registros capturados.

El adaptador de tablas CAPA/ACCT tiene una ruta directa distinta. CAPA inicial ocurre antes de la primera muestra de la guarda. ACCT (224 KiB) sigue sin envolver; se completó en `run09` sin provocar un rechazo, pero eso no demuestra que todos sus futuros tiempos de carga queden cubiertos. La cobertura está documentada en `boot_analysis/rtc_guard/cd_boundary_coverage.json`.

Los servicios opcionales de tiempo `0x688` están implementados y comprobados en host, pero todavía no están enlazados. `run13` alcanza su selector `0x00`: debe guardar el reloj canónico en el comienzo de la sesión y marcar el bloque modificado. El flujo original llama inmediatamente después a `0x10` para P1 (`0x11` para P2), que guarda la marca individual. El código completo requiere más espacio que los 24 bytes disponibles; la siguiente integración debe medir el coste y conservar una trampa para toda operación todavía no cubierta. El reloj compartido es `frame.clock_counter`; no crear un segundo reloj.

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

1. Adaptar las operaciones observadas `0x688/0x00` y `0x10/0x11`, con el reloj compartido y un tamaño residente comprobado; repetir el arranque desde el nuevo disco.
2. Seguir el inicio ya aceptado hasta la selección de equipos y el partido; probar movimiento/acciones y atender el siguiente servicio o acceso arcade que realmente aparezca.
3. Confirmar sonido, memoria y nuevas cargas durante ese recorrido. Ampliar la frontera RTC de ACCT solo con evidencia que lo requiera.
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
