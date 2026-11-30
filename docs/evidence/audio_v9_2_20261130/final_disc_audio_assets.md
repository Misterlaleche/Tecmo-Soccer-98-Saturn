# Audio dentro de los BIN/ISO finales — v9.2

**Resultado: aprobado en CD/MODE y SAROO.** Se completaron 27 condiciones por versión, 54 en total. Los trece recursos originales de sonido están presentes y son idénticos en ambos discos recuperados. Esta revisión extiende la auditoría estática anterior al contenido real de las imágenes; no la sustituye ni acredita reproducción audible.

## Identidad exacta de los discos

### CD_MODE — build V

Carpeta comprobada: `/workspace/scratch/2f91e6fc1137/tecmo-audio-v92/build_v_recovered`.

| Archivo del freeze | Bytes | SHA-256 |
|---|---:|---|
| game.bin | 16,595,712 | `e1d9cde6fbc3a550cdccb54feb522ed22f6ca02f524e22c97fc35fe54a71909d` |
| game.iso | 14,450,688 | `9935ff0386cd4dc37399401cde390e14c47ed5e128989b46e9b32c4cb89d3a21` |
| game.cue | 88 | `a963ecf449a707428122f1b2d06917b37334f1f523c2512b2da5b508b61424c8` |

Las identidades del BIN coinciden con la aceptación histórica v9.2 y con el manifest del freeze. La ISO coincide con su metadata de construcción original. Las pruebas se hicieron sobre los nombres internos `game.bin`/`game.cue` del freeze; el nombre de entrega `TecmoWorldCup98.bin` no cambia los bytes ni el hash del BIN. El CUE de entrega debe referenciar ese nombre final.

### SAROO — build W

Carpeta comprobada: `/workspace/scratch/2f91e6fc1137/tecmo-audio-v92/build_w_recovered`.

| Archivo del freeze | Bytes | SHA-256 |
|---|---:|---|
| game.bin | 16,595,712 | `f7122de00b200061e7125c4063dde86909891e9795e8fe8e2ac4ade1aabc2f2b` |
| game.iso | 14,450,688 | `f38831d5c1ed3025b48b8568e7f91c202ef1c6be53496416d24f180aed4f7535` |
| game.cue | 88 | `a963ecf449a707428122f1b2d06917b37334f1f523c2512b2da5b508b61424c8` |

Las identidades del BIN coinciden con la aceptación histórica v9.2 y con el manifest del freeze. La ISO coincide con su metadata de construcción original. Las pruebas se hicieron sobre los nombres internos `game.bin`/`game.cue` del freeze; el nombre de entrega `TecmoWorldCup98.bin` no cambia los bytes ni el hash del BIN. El CUE de entrega debe referenciar ese nombre final.

## Qué se comprobó

1. Cada BIN tiene 16.595.712 bytes: **7.056 sectores de 2.352 bytes**. Se comprobaron en todos ellos la sincronía del encabezado, el modo 1 y la dirección MSF esperada.
2. Los 2.048 bytes de datos de cada sector, extraídos de los offsets 16..2063, suman **14.450.688 bytes**. La secuencia completa coincide byte a byte con la ISO correspondiente.
3. PyCdlib abrió por separado la ISO y los datos completos extraídos del BIN. Ambos directorios contienen exactamente los trece nombres de sonido esperados, todos con versión ISO `;1`.
4. Para cada recurso se extrajeron sus bytes por PyCdlib en ambos contenedores. Se contrastaron tamaño, SHA-256, longitud de directorio, LBA y metadata; también se comprobaron los hashes del manifest del payload y su clasificación raw.
5. Los hashes esperados proceden de `audio_static_audit.json`, cuya auditoría previa los contrastó con los chips originales verificados. No se usó simplemente una copia del CD como referencia de sí misma.
6. Todos los archivos y metadata de entrada conservaban sus hashes al terminar cada comprobación.

## Recursos comprobados

Los mismos **13 archivos, 2.231.608 bytes**, pasan en ambas versiones. Los SHA-256 completos, los LBA y las condiciones individuales están en `final_disc_audio_assets.json` y en los recibos individuales V/W.

| Recurso | Bytes | CD/MODE: ISO y BIN | SAROO: ISO y BIN |
|---|---:|---|---|
| SG_DRV.DAT | 23,920 | Coinciden con el original | Coinciden con el original |
| SE_00.SEQ | 2,580 | Coinciden con el original | Coinciden con el original |
| SE_00.BIN | 465,000 | Coinciden con el original | Coinciden con el original |
| SE_03.SEQ | 112 | Coinciden con el original | Coinciden con el original |
| SE_03.BIN | 68,028 | Coinciden con el original | Coinciden con el original |
| SE_04.SEQ | 364 | Coinciden con el original | Coinciden con el original |
| SE_04.BIN | 393,828 | Coinciden con el original | Coinciden con el original |
| SE_05.SEQ | 10,072 | Coinciden con el original | Coinciden con el original |
| SE_05.BIN | 398,936 | Coinciden con el original | Coinciden con el original |
| SE_06.SEQ | 688 | Coinciden con el original | Coinciden con el original |
| SE_06.BIN | 418,364 | Coinciden con el original | Coinciden con el original |
| SE_07.SEQ | 6,868 | Coinciden con el original | Coinciden con el original |
| SE_07.BIN | 442,848 | Coinciden con el original | Coinciden con el original |

## Reproducibilidad y alcance

El script `audit_final_disc_audio_assets.py` es de solo lectura para las imágenes. Utiliza el PyCdlib disponible en `tecmo-v9/cd_environment/python_deps`. Admite `--build-v`, `--build-w`, `--repo`, `--static-audit` y `--output`. Los recibos separados conservan la evidencia de cada ejecución y el informe combinado incluye sus hashes.

Esta comprobación se centra en identidad y recursos. No recalcula EDC/ECC; la identidad SHA-256 del BIN completo sí coincide con la imagen histórica aceptada, incluyendo esos bytes. No arranca el juego, no reproduce audio y no evalúa eventos, música, voces, efectos, pausa, sincronización audiovisual ni salida física en MODE/CD o SAROO.

**Conclusión respaldada:** ambos BIN contienen completos y sin recodificación los recursos de sonido originales. La corrección audible debe juzgarse con las capturas y pruebas de ejecución correspondientes.
