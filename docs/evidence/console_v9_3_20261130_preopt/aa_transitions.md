# Cargas de AA frente a v9.2: tres transiciones con los mismos recursos

AA CD/MODE corresponde al BIN `735c79bae290c796643b24eb3bd6a829497ed00b4fbb767babfe8c35c90a2f37` y manifiesto `68a47eb0a8ad3882860003693b770a7bbab9be2d6f41996ea194f7ed89711213`. Se han validado los SHA de los tres registros y sus metadatos de observación; no hay errores de kernel ni de lector CD. Esta revisión lee capturas ya existentes: no ha compilado, emulado ni modificado producción.

## Tiempo de entrada a estado listo (sound1)

| Etapa | v9.2 V | AA | Ahorro | Reducción |
|---|---:|---:|---:|---:|
| Elegir New Game → selector listo | 533 frames / 8,892217 s | 489 / 8,158150 s | 44 / 0,734067 s | 8,2552% |
| Confirmar equipo → VIEW listo | 635 / 10,593917 s | 507 / 8,458450 s | 128 / 2,135467 s | 20,1575% |
| Confirmar VIEW → controlador de partido activo | 562 / 9,376033 s | 518 / 8,641967 s | 44 / 0,734067 s | 7,8292% |

La unidad temporal es el contador nativo a 60000/1001 Hz. Las fronteras se observan asíncronamente: los intervalos de AA quedan acotados respectivamente en 488–490, 506–508 y 518–519 frames. Los valores centrales son la diferencia entre las primeras muestras de cada evento, no una precisión de microsegundos. La primera etapa empieza al aceptar **New Game**; no incluye la pulsación previa de Start para abrir el menú del título. El endpoint de partido es el controlador nativo activo después de las cargas; el fundido y la presentación todavía pueden continuar.

La comparación de partido es válida: la captura AA empieza con VIEW y cuenta7; A se consume en el frame2858 con cuenta6, sin lecturas nuevas previas, y el controlador aparece en3376. Corrige el problema de medición de Y, donde el timeout había iniciado la transición antes de A. Y/Z no son candidatos de entrega y sus tiempos no se mezclan con esta tabla.

**Los tres pares tienen los mismos equipos [0,1] y los mismos recursos.** Se ha comparado nombre, tamaño físico, SHA físico, tamaño y SHA lógico, FNV y codificación de todos los recursos observados contra ambos manifiestos; no hay diferencias. La única transformación de recurso del manifiesto global es SE_05.SEQ, correspondiente al bucle demo, que no aparece entre estas solicitudes manuales.

## Lectura evitada y coste de la comprobación

| Transición | Solicitudes lógicas V → AA | Lecturas físicas V → AA | Sectores V → AA | Bytes físicos V → AA |
|---|---:|---:|---:|---:|
| New Game → selección | 11 → 11 | 11 → 11 | 558 → 558 | 1.131.892 → 1.131.892 |
| Selección → VIEW | 15 → 15 | 15 → 14 | 330 → 125 | 657.864 → 239.500 |
| VIEW → partido | 8 → 8 | 9 → 9 | 615 → 615 | 1.245.020 → 1.245.020 |

En selección→VIEW se evitan exactamente **418.364 bytes, 205 sectores, tres lotes y una lectura física** de SE_06.BIN. Los comandos bajan398→181 y los lotes17→14. Todos los contadores físicos permanecen constantes mientras el registro SE_06 está activo; el primer muestreo que prueba su fin ya ha iniciado la lectura normal de SE_06.SEQ y añade los comandos de esa solicitud siguiente. No deben atribuirse esos comandos al banco reutilizado.

La solicitud reutilizada dura37–38 frames (frente a163–164 de V). La guarda completa del prefijo ocupa18 frames antes de publicar LBA0; la comprobación común posterior ocupa19–20. Continúan dos recorridos independientes: no se omite el FNV completo. El registro completo del banco se sustituye por el siguiente antes de que el observador alcance a muestrear su digest; el éxito del FNV se deduce del código obligatorio y la finalización sin error, no se presenta como valor directamente capturado. Sí se observa el FNV `8ba61b5b` de la secuencia SE_06.SEQ posterior, de688 bytes, que sigue leyéndose de disco.

Para la entrada al selector, SE_06 se lee físicamente y dura128–130 frames; después de la copia su FNV común consume18–20 frames frente a53–55 en V. En el partido SE_00 dura140–141 frente a179–181; el tramo posterior a copia baja de59–61 a20–22. MOTION conserva228 sectores y466.312 bytes comprimidos: decoder+FNV baja de42–43 a38–39 frames en ambos usos. Estas mediciones separan el ahorro de cálculo de cualquier ahorro de lectura: en selector y partido el tráfico físico es idéntico.

La novena lectura física del partido sigue siendo ACCT_TBL desde PROGRAM.BIN,229.376 bytes y112 sectores, validada con FNV observado `38d4533c`. Hay además dos lecturas de directorio (LBA23/24), sin bytes de payload. Todas las sumas físicas están reconciliadas en el JSON; ACCT no se asigna erróneamente a CEL_IN ni a MOTION. Su hash propio continúa sin optimizar en esta entrega.

## Alcance de estas cifras

Son **transiciones**, no duración de negro de pantalla. La oscuridad real se mide aparte en vídeos sound0. No se predicen aquí tiempos de CD físico, MODE o Saroo. La verificación de181 entradas congeladas de AA y AB está en `aa_ab_frozen_identity_review.json`: ambas coinciden; sus kernel/runtime son idénticos byte a byte a los intermedios cuya distribución de memoria ya se revisó. Quedan12 bytes de margen de kernel en AA,16 en AB, y472 de runtime con BSS. Esto verifica identidad y distribución; la aceptación visual, controles y audio de cada imagen se documentan con sus capturas específicas.

Evidencia detallada: `aa_transitions.json`, los tres `aa_*_live.jsonl` y `_meta.json` bajo `/tmp/tecmo-v93-runs`, el informe de referencia `baseline_transitions.json` y el informe separado de vídeo `baseline_video_observations.json`.
