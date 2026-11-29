# Revisión independiente del respaldo incremental v7

## Resultado y alcance

No encontré una omisión material que impida repetir el análisis documentado usando el respaldo preparado, el checkout de fuentes indicado y el EPR original. Esta revisión leyó `/tmp/tecmo-v7-checkpoint-stage`; no modificó archivos enlazados, capturas, builds ni informes históricos, y no ejecutó emulación ni compilaciones SH-2. La integridad de los archivos comprimidos se revisará por separado cuando existan.

Las fuentes auxiliares comprobadas pertenecen al commit `c701d38d3a866457bbf5aa0287f2c7a8ec7cdfa2`, árbol `7884a1b07bf77d90e89a4f31346cae96af26cfa1`. Este suplemento conserva intactos `REVIEW.md`, `COMBINED_REVIEW.md` y `FIELD_REVIEW.md`.

## Estados, linaje y medios

La revisión delegada e independiente de cobertura pasó **1.108 comprobaciones, sin incidencias**. Hay exactamente **31 capturas indexadas más el antecesor `csct_cache_boot60`**: 32 estados MCA distintos, con sus hashes correctos y estructuras gzip/MDFNSVST válidas, incluidas ambas RAM de 1 MiB. Los **28 enlaces de reanudación** cierran dentro del respaldo, sin ciclos y con la misma identidad de disco que el origen.

También se contrastaron los 31 hashes de recibos del índice, 20 hashes registrados de recibos de origen, 80 identidades de archivos auxiliares copiados, 39 artefactos indexados, 22 parejas de metadatos/log de observación, 10 horarios y 10 logs de entrada, 8 MP4, 8 PNG y el WAV del antecesor. Los índices v1 y v2 conservan las mismas 31 capturas; v2 enlaza correctamente el hash de v1 y añade dos artefactos.

Los controles complementarios conservan sus límites: no se promueven las continuidades fallidas, el rival distinto del primer cap96, las capturas sin observador, el antecesor en demostración ni el thumbnail negro a evidencia positiva de la comparación. `combined_match20` aporta un estado conservado, sin afirmar que exista una traza viva adjunta. Los MOV intermedios se declararon expresamente como no retenidos; sí se conservan los MP4 y PNG derivados identificados.

Evidencia detallada: `stage_state_coverage/coverage_review.json`, SHA-256 `8ce158447e65cb14672846a6aeb1f340debf84a32e22c9e9d3e294a8b890e324`.

## Herramientas exactas y dependencias

Los **24 recibos que incluyen `tool_sha256`** identifican el mismo `run_state_extended.py`, SHA-256 `2dd5eb5a4c6afc12b67fa01228dc53c2116595aac7262a3d475eeb17fe0669f2`, presente sin cambios en el commit publicado. Las **siete identidades de observador** referenciadas por los 22 metadatos tienen una copia exacta entre `observe_live_v1_frozen.py` y `observe_live_v7_frozen.py`; el nombre actual no sustituye sus hashes históricos.

Se contrastaron once módulos de captura y análisis con el commit publicado y con la base `b41a8fb0fd2452af26d38d7762b091bd742d9044`: lector MCA, lector de imágenes de disco, perfil del informe, lector ELF, inspector de progreso, inspector de entrada, verificadores históricos Right/A, capturadores de vídeo/audio y capturador de estados. Todos conservan exactamente los mismos bytes. Los tres ayudantes nuevos actuales —observador, analizador de transición y verificador A de límite 20— coinciden con sus copias publicadas.

Los ocho recibos de vídeo no registran un hash del código del capturador. Su ayudante sin cambios está preservado en el checkout; no se inventa una acreditación histórica de código más fuerte que la que permiten esos recibos.

La recuperación declara correctamente sus dependencias externas: checkout de ese commit y `epr20819.24`, SHA-256 `01fffeb510af9b3d37ff0c702f91f12562096a091a81e8afe1cef30f5dec7f2c`. Los analizadores usan Python y su biblioteca estándar. BIOS, emulador, inyector y SDK se necesitan para nuevas ejecuciones o builds, no para reanalizar estos estados. El respaldo es incremental y no se presenta como sustituto de los archivos originales del usuario.

## Revalidación trasladada

Se revisó el guard que instala un audit hook de Python antes del analizador y deniega aperturas resueltas bajo `/tmp/tecmo-title-select` y `/tmp/tecmo-user-bug`. Es un control de aperturas Python, no un sandbox del sistema operativo. El checkout y el EPR suministrados permanecen como dependencias explícitas. Las rutas de lectura de los ayudantes revisados usan esas aperturas Python.

Se compararon los JSON trasladados completos con los informes históricos. Tras sustituir solamente las rutas documentadas y verificar por separado el nuevo hash del baseline referenciado, **todos los campos sustantivos coinciden exactamente**. También coinciden los bytes de los informes/stdout/stderr de `/tmp/tecmo-v7-recheck` con las copias preparadas en el respaldo.

| Caso | Comprobaciones | Periodos nativos | Comparación completa |
| --- | ---: | ---: | --- |
| Baseline v6 | 56 | 972 | Coincide |
| Control cap96 | 51 | 880 | Coincide |
| Combinado v7 | 58 | 794 | Coincide |
| Confirmación A | 18 | 51 | Coincide |

La ejecución trasladada es evidencia proporcionada por el autor principal; esta revisión independiente comprobó sus resultados y dependencias sin volver a ejecutarla. Las **46 comprobaciones** del cruce de ayudantes e informes pasaron. Evidencia: `stage_helper_review.json`, SHA-256 `ab3139f22731e8b07cb1529fa0acce1694c36a13ca99a9db35dc514a4685d495`.

Persisten los límites ya documentados: tiempos aproximados del contador nativo en Mednafen, cobertura FNV final observada por archivo, confirmación A del selector y entrada visible al saque. Este respaldo no acredita tiempos físicos del nuevo v7 en Saturn/MODE ni un partido completo.
