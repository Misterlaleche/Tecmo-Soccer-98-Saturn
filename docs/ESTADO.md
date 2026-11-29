# Estado de continuidad — 29 de noviembre de 2026

## Punto actual

El último estado válido consolidado es `original_boot/run07`, de 70 segundos: el motor SH-2 original supera reset, entrada y respaldo y completa 17 lecturas. En la captura previa de 50 segundos ya había procesado las solicitudes originales de `TECMO.DAT` y `TITLE_W.BIN`; a los 70 segundos ha cargado también recursos del estadio, con el kernel intacto y sin error registrado.

**Bloqueo actual: la ruta original de una comprobación del reloj puede programar el borrado de ambas RAM.** La captura intacta de 70 segundos conserva en la tarea los segundos BCD `0x31`, frente a `0x54` en el reloj actual: la condición original de continuidad no permite ese salto y seleccionaría el borrado si persiste al reanudarse. La captura de 100 segundos (`run06`), obtenida en otro arranque de la misma imagen, muestra la RAM sobrescrita y los registros DMA coherentes con esa rutina. La relación con las esperas bloqueantes de CD es una hipótesis fuerte, pendiente de aislar con una traza antes de la comparación; todavía no se ha parcheado ni se ha ejecutado una corrección.

**Todavía no se ha verificado un partido jugable, la respuesta a botones durante el juego, el audio audible o el funcionamiento en Saturn/MODE físico.** La carga de los archivos de título en el motor original ya está demostrada; la presentación visual de ese motor debe comprobarse por separado.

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

Las verificaciones de `original_boot` están en `native_cd_r03/original_boot/evidence/runNN/independent_validation.json`. `observed.json` conserva los campos decodificados y `run.json` la identidad del disco/BIOS/estado y los argumentos del emulador. Un verificador aprobado acredita su alcance concreto; no convierte una captura parcial en juego completo.

## Configuración nativa actual

```sh
python3 native_cd_r03/original_boot/build_original.py \
  --retail-handoff --game-adapters --native-input --native-backup \
  --region-word 0x4000
```

Se usa el perfil explícito USA ST-V (`0x4000`, límite de 24 créditos), un slot 0 nuevo, mandos digitales y respaldo volátil. La región de ejecución del emulador se fija aparte. Los botones de host/mandos aún no se han inyectado para probar monedas, START y movimiento real en el motor.

El mapa enlazado de esta configuración termina en `0x06003cdc`, a **36 bytes** del límite `0x06003d00`. Hubo un enlace rechazado al exceder el límite por 52 bytes; compartir la ruta de error de los wrappers y retirar contadores opcionales recuperó el espacio. No se movieron las fronteras de BIOS, programa ni ventana privada.

Los servicios opcionales de tiempo `0x688` están implementados y comprobados en host, pero todavía no están enlazados. Si se alcanza ese servicio, habrá que resolver su coste residente antes de integrarlo. El reloj compartido es `frame.clock_counter`; no crear un segundo reloj.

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

1. Registrar la comparación RTC justo antes del rechazo y correlacionarla con entrada/salida de lecturas CD y envío del callback al esclavo. Con esa causa aislada, adaptar de forma acotada la continuidad del reloj a las lecturas bloqueantes, conservando la detección de estados inválidos.
2. Confirmar visualmente el título/bucle original y probar moneda/START y mandos con entradas reales.
3. Atender los servicios o accesos arcade que aparezcan, usando los contratos documentados y el presupuesto residente.
4. Llegar a selección de equipos, inicio de partido y juego controlable; verificar los recursos adicionales, sonido y memoria durante ese recorrido.
5. Probar el BIN/CUE en Saturn con MODE/CD y registrar el hardware/configuración usados.
6. Diseñar la persistencia de puntuaciones/configuración cuando el flujo normal esté validado.

## Reglas para no perder el punto

Conserva los manifests y las evidencias históricas. Antes de cambiar el disco, congela el build correspondiente a cualquier estado que vaya a verificarse después. Mantén separados los informes de host y los de ejecución SH-2. Actualiza este archivo con la dependencia realmente observada y guarda el código junto con los contratos que justifican cada parche.

El checkpoint completo anterior, guardado antes de integrar la entrada y el respaldo nativos, se identifica en `checkpoints.json`. El repositorio conserva las fuentes posteriores y sus informes. Los discos, recursos y estados binarios continúan siendo archivos locales/de checkpoint, excluidos del repositorio público.

El complemento `TecmoWorldCup98_R03_EjecucionOriginal_20261129.zip` conserva los discos exactos de entrada nativa y respaldo nativo, sus kernels/manifiestos y los estados de run03 a run07. SHA-256: `8f43140af4cc07108af4b9965d9a7e54e6cc12250612b93d096a3a7cce27df11`; 23.920.361 bytes. Las fuentes del build están en el commit `13cf41229d4020004d1a1aae0caa8e4a36f3f0fd`; el diagnóstico posterior se conserva en los commits siguientes.

## Fallo posterior observado: run06

La ejecución de 100 segundos termina normalmente como proceso de emulador y conserva la identidad del disco, pero el programa emulado falla. El informe en `0x06003058` ya no contiene su firma `TWK4`; aparecen valores repetidos `000003f1/00000002`. Difieren 8.517 de los 9.048 bytes inicializados del kernel.

Registros capturados: PC `0x00000183`, SP `0x03542e44`, PR `0x0605edde`, GBR `0x060ffc00`, VBR `0x06000000`. El estado tiene SHA-256 `ad420e18e58edafc492a783b01680e6f783b4e6a1659416cc49b57fe15251a6f`. Los registros finales aislados no identifican la primera escritura; se han contrastado con la tarea RTC intacta en run07 y el código original.

El proceso `0x0d`, instalado desde `0x06005782`, ejecuta la guarda de segundos en `0x06036b78`. El callback `0x06036bd4` borra un MiB de LWRAM y otro de HWRAM mediante el helper DMA `0x06009bfe`. En run06, el DMA del esclavo termina con origen `0x06000000`, destino `0x06100000` y `CHCR=0x4a03`, coherente con la segunda operación. La reconstrucción, los checks de bytes fuente y el extractor reproducible están en `native_cd_r03/boot_analysis/rtc_guard/`.

## Último estado íntegro: run07

La captura de 70 segundos tiene cero diferencias en los 9.048 bytes inicializados del kernel, 3.033 ticks de entrada y 17 lecturas terminadas. Los registros finales incluyen `SORA0.DAT` (27.108 bytes), `TEXGK1.DAT` (30.044) y `TEXSTDM1.DAT` (52.000). La búsqueda/lectura siguiente de `STDM1.DAT` a `0x060bc000` está en curso. El lector y sus errores permanecen íntegros; la guarda RTC pendiente se analiza por separado y no queda cubierta por el resultado general del verificador de kernel.
