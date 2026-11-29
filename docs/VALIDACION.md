# Validación del repositorio de recuperación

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

El extractor de la guarda RTC se ejecutó y pasó diez comprobaciones exactas de código fuente. Una segunda inspección independiente confirmó los registros de tarea/reloj de run05 y run07 y el DMA del esclavo en run06. La condición capturada en run07 seleccionaría el borrado si sigue presente al reanudarse; la causa temporal vinculada a CD sigue requiriendo una traza controlada. Los informes preservan esta diferencia entre observación e inferencia.

## Continuidad RTC y entrada observadas

`run08` añade 15 comprobaciones del residente y 14 de la traza: rechazo original en `06036bcc`, callback `06036bd4`, segundos guardados `45` y actuales `22`; kernel intacto. La revisión de instrucciones enlazadas confirma el cookie conservado en R12 entre la llamada anterior a ISOlookup y la llamada posterior a lectura+FNV, con terminación previa en todas las rutas de error. `run09` añade 13 comprobaciones residentes y 13 de progreso tras 110 segundos, 38 lecturas y 33 ajustes.

La captura `run09_controls` tiene un recibo SDL completo de cuatro eventos y una comparación independiente de estados con 13 comprobaciones: moneda/crédito 0→1, publicación privada coincidente, contador de inicio sin cambios y mandos finales neutros. Se verifica también que el estado es una continuación del checkpoint, con identidad de disco/BIOS/kernel y contadores preservados/avanzados. Un recibo SDL por sí solo no acredita que el juego haya aceptado START.
