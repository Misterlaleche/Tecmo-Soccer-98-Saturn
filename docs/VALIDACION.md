# Validación del repositorio de recuperación

## Perfil actual v5

El contrato de acciones pasa 7.155 aserciones/268 casos y falla contra el componente START anterior. Los perfiles de build pasan 13 pruebas y los lectores v1–v5 otras 12, con rechazo de mezclas y terminales. La revisión del enlace real pasa 25 condiciones y el gate del objeto otras diez. La opción desactivada conserva los tres payloads v4 exactos.

En ejecución emulada, un arranque fresco v5 acepta un inicio P1. Las cadenas A/B/C durante CD pasan 30 comprobaciones cada una; tres usos deliberadamente incorrectos del verificador se rechazan. El juego alcanza Japón–Corea. El BIN reconstruido `c4127690f727b2f5c946ec4e04c3c1eb669c5a04d96d1237f306542ebf31560f` repite esas pruebas desde `run50_fresh`; su kernel, transición y programa coinciden byte a byte con el candidato original. La protección de destinos de informes y la delimitación de neutralidad de entradas añaden 12 pruebas de host: los informes deben escribirse en un directorio nuevo, fuera de todas las capturas. La continuación nueva de cierre P1/sesión pasa 20 comprobaciones y seis expectativas; la revisión de controles dentro del partido conserva 19 gates de integridad con atribución de acción/rumbo inconclusa. Los detalles y límites están en [RETENCION_ACCIONES.md](RETENCION_ACCIONES.md); los bloques siguientes conservan sus perfiles históricos.


Se preparó un árbol de fuentes y evidencia textual conservando la estructura relativa del trabajo original. La revisión independiente comprobó 23 dependencias críticas del build y que 147 archivos de código/build del SDK instalado coincidían con el ZIP suministrado: no existe un parche oculto del SDK necesario para compilar.

El comando `tools/prepare_local.py --verify-only` se ejecutó con los archivos reales. Se verificaron los cinco chips World Cup, el SDK, el AppImage, la BIOS Saturn y las dos BIOS ST-V opcionales de auditoría. La entrada anterior truncada fue rechazada. También se comprobó la ejecución desde otro directorio.

Los seis contratos de host del recuperador se compilaron con C99 y advertencias como errores:

| Contrato | Resultado |
|---|---|
| Entrada nativa | 362 comprobaciones |
| Mando digital | 12 escenarios |
| Puente `0x610` | 128 aserciones |
| Respaldo nativo | 991 aserciones en tres grupos |
| Lector de CD | 24 comprobaciones, cero fallos |
| Frontera RTC/CD | 52 casos nombrados, 196 bytes de salida inválidos, 1.517 aserciones |

La revisión detectó que un destino con enlace simbólico podía redirigir una escritura nueva; `save_verified()` se corrigió para rechazar enlaces de destino y resoluciones fuera del checkout. Los archivos normales con contenido diferente ya se rechazaban sin reemplazarlos.

`tools/check_sources.py` verifica además los hashes de `docs/source_manifest.json`. La lectura de vuelta desde GitHub se compara con los hashes de objeto Git locales calculados para el árbol publicado.

La auditoría detallada está en `native_cd_r03/boot_analysis/repository_recovery/RECOVERY_AUDIT.md`. No se ha afirmado una compilación completa desde un clon limpio: se han validado las dependencias, los comandos de host, las entradas, los scripts y las compilaciones/ejecuciones del entorno original. Las marcas de tiempo ISO no están fijadas y pueden cambiar el hash de una imagen reconstruida; los payloads tienen sus propias comprobaciones.

## Comprobaciones posteriores conservadas

La captura original de 70 segundos (`run07`) pasó las 13 comprobaciones independientes del residente. El verificador específico de respaldo pasó otras 15 comprobaciones sobre run05, incluida la igualdad de los 512 bytes con el empaquetado del escritor original y el checksum `832a3d1e`.

El extractor de la guarda RTC se ejecutó y pasó diez comprobaciones exactas de código fuente. Una segunda inspección independiente confirmó los registros de tarea/reloj de run05 y run07 y el DMA del esclavo en run06. La condición capturada en run07 seleccionaría el borrado si siguiera presente al reanudarse; en aquel punto la causa temporal vinculada a CD requería todavía la traza controlada obtenida después en run08. Los informes preservan esta diferencia entre observación e inferencia.

## Continuidad RTC y entrada observadas

`run08` añade 15 comprobaciones del residente y 14 de la traza: rechazo original en `06036bcc`, callback `06036bd4`, segundos guardados `45` y actuales `22`; kernel intacto. La revisión de instrucciones enlazadas confirma el cookie conservado en R12 entre la llamada anterior a ISOlookup y la llamada posterior a lectura+FNV, con terminación previa en todas las rutas de error. `run09` añade 13 comprobaciones residentes y 13 de progreso tras 110 segundos, 38 lecturas y 33 ajustes.

La captura `run09_controls` tiene un recibo SDL completo de cuatro eventos y una comparación independiente de estados con 13 comprobaciones: moneda/crédito 0→1, publicación privada coincidente, contador de inicio sin cambios y mandos finales neutros. Se verifica también que el estado es una continuación del checkpoint, con identidad de disco/BIOS/kernel y contadores preservados/avanzados. Un recibo SDL por sí solo no acredita que el juego haya aceptado START.

## Arranque temporal, tiempo completo y ciclo posterior al partido

La configuración `--transient-boot --timing-full` tiene un enlace único y dos exportaciones de memoria comprobadas. Diez pruebas de opciones y siete de exportación/mutación con ELF real pasan. Cinco comprobaciones de regresión conservan el kernel/transición del perfil anterior y la construcción básica; la configuración completa sin espacio suficiente es rechazada por el límite del enlazador.

La revisión independiente de la imagen final pasa **26 comprobaciones** de BIN/ISO, payloads, copias del cargador, límites, 62 parches y 234 recursos. Un modelo separado de las instrucciones reales del wrapper pasa **128 casos**, incluidos resultados negativos que deben conservar el comando y caller originales. La construcción no genera diagnósticos de compilador y pasa nueve verificaciones de disco. Esto acredita integración, no sustituye la prueba de ejecución.

La ejecución nueva `run26` acepta el inicio; `run26_confirm_a` pasa 17 condiciones de confirmación de Brasil antes del timeout. `run28_video` muestra Brasil–Corea. `run30_video` muestra el resultado 0–1. Las peticiones de cierre hechas en `run30` y `run31` eran anticipadas: conservan 20 checks de integridad aprobados y cuatro expectativas de cierre no satisfechas. Se preservan como resultados negativos del criterio solicitado, sin atribuirles un fallo del motor ni convertirlos en aprobación.

`run31_video` → `run32` es la transición directa que acredita el cierre. Pasa **20 comprobaciones de integridad y seis expectativas**. La comparación exige el mismo disco, estado fuente exacto, estadísticas previas cero y marcas/ledger compatibles con un único intervalo. Observa duración P1 21.180 y sesión 21.186, 118 cargas completas y kernel intacto. Los relojes de cierre 28.686 y 28.692 son reconstrucciones condicionadas; el reloj final 31.827 se observa directamente. Una revisión independiente de los bytes reales pasa otras 23 comprobaciones, incluido el checksum del bloque original de puntuaciones. El inspector incluye 11 casos de host que rechazan inferencias sin contexto, intervalos inválidos o ambiguos.

La continuación `run33` conserva esas estadísticas y `run33_video` muestra demostración con INSERT COIN(S), CREDIT 0, 138 lecturas y 133 ajustes RTC. La integridad del residente, el progreso RTC y los bindings de tiempo siguen aprobados. Este recorrido prueba el primer ciclo P1 observado; no implica validación de P2, continuaciones repetidas o todos los modos.

Informes principales:

- `native_cd_r03/boot_analysis/rtc_guard/transient_full_integration_review.json`.
- `native_cd_r03/boot_analysis/rtc_guard/timing_full_wrapper_integrated_review.json`.
- `native_cd_r03/original_boot/evidence/run32/full_timing_close.json`.
- `native_cd_r03/boot_analysis/native_backup/timing_full_inspection/runtime_run32_independent_closure.json`, reproducible con `verify_run32_closure.py`.
- [Índice del perfil completo](evidence/full_timing_run_index.json).

## Captura de audio separada

`capture_audio_resume.py` pasa 12 pruebas de host sobre WAV sintéticos, argumentos, duración y conservación de recibos; no ejecutan el juego. La captura real posterior `run28_audio` tiene continuación verificada y PCM16 estéreo a 44.100 Hz: 72.102 muestras por canal, 1,634965986 segundos. El WAV y MOV tienen la misma duración en muestras; la señal varía y no hay muestras a escala completa.

La revisión independiente real pasa **20 comprobaciones**, guardadas en `native_cd_r03/boot_analysis/rtc_guard/audio_capture/run28_audio_independent_review.json`. Se distingue validez operativa de señal: el capturador puede aceptar silencio bien formado, pero este WAV se clasifica como `varying_pcm`. No se ha evaluado corrección musical, voz, efectos ni audio en Saturn físico. La revisión adicional sí compara el PCM completo: todos los bytes de MOV coinciden con WAV después de convertir únicamente el endian de PCM16. Los dos canales son idénticos; no se demuestra separación estéreo. El hash PCM común es `1966fc2fb07e0776edb842e81b6cb873cb22c96c1c4d38893cef31b9eb12b9b6`.

En el checkpoint v4 descrito en esta sección el prototipo A/B/C todavía no formaba parte del ejecutable. El candidato v5 sí lo integra, como se explica al inicio de este documento. El respaldo continúa siendo volátil; la evidencia de cada perfil se conserva separada.
