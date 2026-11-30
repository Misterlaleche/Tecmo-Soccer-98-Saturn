# Revisión independiente de carga — Task 3 MOTION

Fecha: 30 de noviembre de 2026. Revisión de `feat/console-v9-recovered`, HEAD `d7745445690485cbc7a15ec4681be577da34ec73`, más el diff sin commit recibido. Repositorio: `/workspace/scratch/2f91e6fc1137/tecmo-v9`.

## Dictamen

**Task 3 está implementada, cabe en las reservas existentes y ya tiene una ejecución CD/MODE comprobable. No encontré un defecto nuevo de seguridad de memoria o semántica que requiera cambiar el código revisado.** No queda por implementar la reposición parcial: queda cerrar su aceptación en las rutas y perfiles solicitados, precisar el alcance de las mediciones y registrar/publicar correctamente el estado final.

La evidencia AE corresponde al código revisado: sus 194 archivos congelados verifican y sus 110 fuentes, incluido el header generado, coincidían con el checkout en el momento de la comprobación. El freeze registra la base histórica `6d7fc12`, por lo que la equivalencia se estableció comparando contenido, no sólo el nombre del commit. Root ha iniciado después AF/SAROO: **los límites e identidades AE citados abajo proceden de su freeze, no de los manifiestos compartidos que otra compilación puede reemplazar.**

No ejecuté Mednafen, una compilación SH-2 ni `build_original.py` como builder. La revisión comprende lectura de fuentes/contratos, ejecución de pruebas de host, validación de freezes y análisis de capturas ya existentes. No modifiqué fuentes del repositorio.

## Hallazgos priorizados

### P2 — El estado documental y el inventario de fuentes aún no describen el cambio real

Al revisar, `docs/plans/2026-11-30-loading-expansion.md` todavía declaraba Tasks 3–4 pendientes de implementación y medición, pese a que existen helper, pruebas, build y capturas AE. `docs/source_manifest.json` tampoco contiene `motion_reuse.c`, `motion_reuse.h`, `test_motion_reuse.py` ni `prepare_streams.py`; los hashes registrados de kernel, audio y linker no coinciden con las fuentes revisadas. Los cuatro archivos MOTION nuevos aparecían sin seguimiento.

Esto afecta a la continuidad y a la reproducibilidad de la entrega, no a la ejecución del freeze AE. Hay que registrar los nuevos archivos, actualizar el estado y regenerar el manifiesto con el conjunto final de fuentes. Root ha confirmado que lo hará al cerrar la documentación.

### P2 — La comparación de transición completa no aísla el ahorro de MOTION

La comparación AD→AE es válida como observación de esos dos discos, pero cambia el rival `[0,13] → [0,7]` y combina **MOTION parcial + lote de 128 sectores**. No debe atribuirse el ahorro total de 64 frames de VIEW→partido exclusivamente a MOTION. Los informes existentes ya reconocen el cambio de recursos, aunque el texto genérico sigue hablando de «transporte de tablas» también para AE.

El intervalo de la solicitud MOTION concreta sí aporta evidencia más acotada: mismo recurso lógico, FNV final `b3b80281`, 466.312→248.728 bytes físicos y 228→123 sectores. Sus 158→100 frames son el efecto conjunto del helper, hashes y backend de esos builds. La primera carga completa pasa de 158→151 frames, con 228 sectores en ambos, y muestra que el cambio de lote también contribuye. Para reclamar una cifra de MOTION aislada o de una ruta con idénticos equipos hace falta la comparación controlada correspondiente; para describir la ejecución AE basta mantener este alcance explícito.

### P3 — Siete pruebas históricas de layout carecen de su fixture local

`test_payload_layout` falla antes de comprobar el código porque faltan `prototypes/boot_transfer/full_timing_build/combined.elf`, `kernel.bin` y `transfer.bin`. Los siete errores son `FileNotFoundError`, no una regresión observada en MOTION. Las seis pruebas del enlace console actual sí pasan. Si se presenta una suite como enteramente verde, habrá que recuperar el fixture o declarar esos siete casos bloqueados. Root reprodujo la misma causa en su discovery completo.

## Contratos de producción comprobados

### Entrada, guardas y fallback

`console/motion_reuse.c` exige `kind=1`, caller `060078b2`, destino exacto `00200000`, tamaño físico 466.312, capacidad al menos 547.512 y nombre `MOTION.DAT` incluyendo NUL. El lector sólo lo llama después del lookup normal y dentro de la rama marcada como recurso comprimido; la ruta cruda no lo llama.

La huella de cuatro bytes en `00238000` permite rechazar el staging inicial TEXGM. No sustituye a los hashes: el helper compara después ambos rangos completos y sólo entonces empieza el transporte.

| Intervalo relativo de MOTION, fin exclusivo | Acción | Bytes | Identidad requerida |
| --- | --- | ---: | --- |
| `00000..38000` | Restaurar mediante stream 2 | 229.376 | FNV `2d4ac117` |
| `38000..67800` | Verificar antes de cualquier escritura | 194.560 | FNV `f693f265` |
| `67800..74800` | Restaurar mediante stream 3 | 53.248 | FNV `ed52836d` |
| `74800..85ab8` | Verificar antes de cualquier escritura | 70.328 | FNV `904ba7b3` |

Estos cuatro intervalos cubren exactamente los 547.512 bytes sin huecos ni solapamientos. Cualquier miss inicial devuelve cero sin alterar staging ni registro y sin buscar/leer STREAMS. `read_file` prosigue con la lectura completa habitual. Una avería posterior al inicio de las escrituras termina por el fault existente; no hay continuación con un recurso parcial ni éxito ficticio.

En un hit, sólo se omiten la lectura y expansión completas de MOTION. El helper comunica el tamaño lógico y el FNV esperado; el lector realiza **su hash completo del destino**, compara y sólo después incrementa `completed_reads`. El LBA lógico del catálogo se conserva. Los contadores CD reflejan los dos transportes reales de STREAMS; no se usa el marcador LBA cero reservado para la caché sin E/S.

### Mastering y recursos exactos

`prepare_streams.py` verifica el EPR completo y el MOTION completo por SHA-256 antes de preparar auxiliares. Para MOTION exige 547.512 bytes y SHA-256 `fa90cc203f727ecca1c07508625c7da18f264bff9b349896569dfbd7d508a24e`. Cada tramo comprueba además SHA/FNV, round-trip y tamaño compatible con expansión in situ. Se conservan ACCT/CAPA en los índices 0/1 y los tramos MOTION se añaden como 2/3, con offsets alineados a 2.048.

En AE, STREAMS mide 268.640 bytes. Los offsets de MOTION son 18.432 y 221.184, y sus tamaños almacenados son 201.272 y 47.456. La instalación vuelve a comparar los spans con PROGRAM final y MOTION completo antes de que el paso de empaquetado transforme los recursos del CD. El header compilado se coteja con el recibo; el cierre del build valida los auxiliares contra el ISO. La ruta raw elimina los auxiliares propios y conserva PROGRAM por offset.

No se introduce buffer persistente nuevo. Cada substream utiliza únicamente el destino auditado y su capacidad lógica; el decoder existente valida cotas, tokens y solapamiento. El FNV independiente posterior detecta datos decodificados corruptos aunque el footer declare la identidad correcta.

### FNV compartido y audio

`twc_kernel_fnv` es un wrapper externo `noinline,noclone` en los perfiles que lo requieren, ubicado por el linker en el runtime instalado. El primer uso de arranque ocurre después de copiar ese runtime. Conserva la función de FNV con lecturas volátiles alineadas y las cotas del prefijo/cola.

SE06 sigue realizando, en orden, la verificación completa del prefijo de 418.362 bytes, la restauración del halfword `ff37` y el FNV completo independiente del lector. El cambio elimina la copia especializada del hash; no elimina una comprobación ni altera el solapamiento que posee SEQ.

### Memoria enlazada de AE

| Reserva / símbolo | Valor AE | Margen hasta el límite |
| --- | --- | ---: |
| `_kernel_end` | `06003ccc` | 52 bytes antes de `06003d00` |
| `_console_runtime_start` | `002f6648` | Inicio original conservado |
| `_console_runtime_end` | `002f6fe4` | 28 bytes antes de `002f7000` |
| `_twc_motion_reuse` | `002f6dd0`, 216 bytes | Dentro del runtime |
| `_twc_kernel_fnv` | `002f6eb4`, 172 bytes | Dentro del runtime |

Los ASSERT del linker mantienen las fronteras originales. El coste neto frente a AD es +32 bytes de kernel y +192 de runtime. La reducción del helper SE06 de 240 a 168 bytes contribuye a hacer espacio. El margen restante es pequeño y cualquier cambio posterior debe volver a pasar su enlace por perfil; no justifica ampliar las reservas.

## Pruebas independientes ejecutadas

El log está en `loading_host_tests.log`, junto a este informe. Se ejecutaron 55 tests: **48 pasan y los siete históricos antes descritos quedan bloqueados por fixtures ausentes**.

| Grupo | Resultado independiente |
| --- | --- |
| `test_motion_reuse` | Pasa el lector real con bytes auditados en raw, packed sin kit-cache y packed con kit-cache. Incluye hit, primer staging frío, ambas guardas corruptas, precondiciones falsas sin escrituras/E/S, fallos de cada transporte y corrupción que llega al FNV final. |
| `test_audio_reuse` | 5 tests pasan; el harness ejecuta los casos de reconstrucción, precondiciones, huella y prefijo corrupto de SE06. |
| `test_table_transport` | 10 tests pasan: identidad completa, corrupción de auxiliares/header/recibo, spans PROGRAM, limpieza raw, closure ISO y lectura nativa de tablas. |
| `test_kernel_packed_reads` | 12 tests pasan: identidad lógica, límites de memoria, fallos de lookup/lectura/decodificación y caché rehashada antes de completar. |
| Codec, capacidad, memoria runtime y selector | 14 tests pasan en conjunto. |
| `test_console_linked_layout` | 6 tests pasan sobre el enlace presente al comenzar la revisión. |

La suite de tablas usa un builder simulado para comprobar su cierre; no lanzó una compilación de disco. Root informa además de discovery completo: 213 pasan de 220, con los mismos siete errores de fixture. Esa cifra es una comprobación de root, no una ejecución adicional de este revisor.

## Evidencia existente revalidada

1. Los 191 archivos AD y los 194 AE coinciden con sus freezes. Los 110 archivos fuente congelados de AE coincidían con el checkout revisado.
2. Se reejecutó `compare_loading_runs.py` en modo lectura sobre AD→AE, generando `ad_ae_recheck/comparison.json` y `ad_ae_recheck/COMPARISON.md`. Pasa identidades de disco, recibos, entradas, linaje de reanudación, audio habilitado y KERNEL/runtime exactos en los diez MCA finales.
3. En los cuatro MCA AD/AE de selección y partido, los **547.512 bytes completos de MOTION coinciden byte a byte con la fuente**. El puntero publicado en `060764f8` es `002857f0`, el esperado del recurso, en los cuatro casos. Detalle en `loading_integrity.json`.
4. El snapshot previo a la segunda lectura AA, después de ACCT, mantiene SHA-256 `881f8f27ce1afb028078eff9400074e4783cef6df32a379c2f9698635e99b397`. Su prefijo coincide con ACCT y ambas guardas con MOTION. La justificación temporal de «antes de escritura» está en el observador y sus recibos; no se dedujo de una captura anterior de VIEW.

Esta evidencia confirma la implementación y la ruta observada; no demuestra Saturn físico ni todas las rutas de aceptación.

## Gates que faltan para cerrar la ampliación

- Terminar la validación del perfil SAROO integrado con estas fuentes, incluido mapa, identidad, controles, vídeo y audio. El AB recuperado anterior no sustituye ese gate. Root ya está compilando AF.
- Cubrir P2, cambio de equipo/oponente, timeout y regreso en los builds finales. En cada solicitud MOTION debe demostrarse hit con recurso final exacto o fallback completo correcto. No es requisito que todas las rutas den hit.
- Terminar la demo hasta su salida natural con audio y la aceptación de campo/texturas/controles de ambos perfiles. Root ya está ejecutando la demo AE y cubriendo las rutas restantes.
- Si se publica una mejora cuantificada para una transición completa comparable, medir con equipos, entradas y ruta iguales. Mantener por separado negro visual, transporte físico y esperas nativas de presentación. Las cuatro esperas de 60 frames siguen conservadas por la decisión documentada.
- Finalizar commit, estado, inventario de fuentes, freezes y empaquetado después de la validación, usando los nombres de entrega acordados. No reutilizar como AE los manifiestos del checkout que AF vaya reemplazando.

## Rutas útiles para continuar

| Uso | Ruta |
| --- | --- |
| AE preservado fuera de `/tmp` | `/workspace/scratch/2f91e6fc1137/tecmo-v93-work/build_ae_motion` |
| AE usado por las capturas verificadas | `/tmp/tecmo-v93-runs/build_ae_reuse` |
| AD comparador, freeze verificado | `/tmp/tecmo-v93-runs/build_ad_reuse` |
| Flujo AE observado | `/tmp/tecmo-v93-runs/ae_title`, `ae_menu`, `ae_select`, `ae_view_ready`, `ae_match_ready` y los JSONL/metadatos hermanos |
| Script de captura de root | `/workspace/scratch/2f91e6fc1137/tecmo-v93-work/capture_audio_flow.py` |
| Observador | `/workspace/scratch/2f91e6fc1137/tecmo-v93-work/observe_audio_loading.py` |
| Comparador sin build/emulador | `/workspace/scratch/2f91e6fc1137/tecmo-v93-work/next_optimization/compare_loading_runs.py` |
| Configuración AD→AE | `/workspace/scratch/2f91e6fc1137/tecmo-v93-work/next_optimization/compare_ad_ae.json` |
| Prueba de preescritura | `/workspace/scratch/2f91e6fc1137/tecmo-v93-work/next_optimization/backend_review/aa_recovered_prewrite` |
| Intervalos MOTION existentes | `/workspace/scratch/2f91e6fc1137/tecmo-v93-work/next_optimization/ae_comparison/motion_intervals.json` |
| Logs de build y flujo Task 3 | `/workspace/scratch/2f91e6fc1137/tecmo-v93-work/next_optimization/task3_build.log`, `task3_flow.log` |

BIN AE verificado: `cad7f87c6b5b7abaa1ac6e604b328d482ed09e2851d5768b66a44a6a0e65f247`. BIN AD verificado: `ee56a5eb4682e975888674be2a7ec6c0e4833520f02321080eda736bcc5762e3`.
