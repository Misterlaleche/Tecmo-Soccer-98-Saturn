# Diagnóstico bootstrap / vídeo — Tecmo World Cup '98 v9.1

Fecha: 2026-11-30. Revisión de sólo lectura del commit `f2a8e6e054ca219539e5d30d0bcec7d90ad0bad1`, comparación con v8 `69823a3ac042b2eb42e220106ad5d38494c96f1b`. No se editó fuente, compiló ni inició emulador. Las imágenes analizadas proceden de una grabación previa del build N. Se ha creado únicamente este informe y dos hojas de fotogramas temporales.

## Conclusión

La duplicación de loading está demostrada por el código y por la captura previa del BIN N. Hay un primer renderer bitmap de Jo y después un renderer diferente sobre el NBG0/fuente nativa de SGL. El segundo cambia de aspecto durante el propio arranque porque admite tanto la fuente inicial de SGL como la fuente definitiva del juego.

No he encontrado un error demostrable de pitch, RGB, solapamiento de font o carrera DMA en el primer bitmap. En la grabación N ya existente, éste se ve legible y estable. Esto no contradice el fallo visto por Ale en Saturn/MODE: no se ha reproducido aquí ese síntoma físico ni se dispone de un vídeo de su unidad. Sí evita atribuirle una causa inventada.

El cambio mínimo respaldado es conservar solamente el renderer bootstrap, eliminar toda intervención de loading posterior al handoff y verificar que la configuración nativa VDP2 queda como autoridad única después de SGL. Las nuevas optimizaciones de CD, caché de equipaciones y compresión no deben revertirse por asociación temporal sin una prueba que las implique.

## 1. Dónde aparecen los dos loaders

### Primer loader

`native_cd_r03/original_boot/main.c:305..315`:

- `jo_core_init(JO_COLOR_Black)`.
- Vacía NBG0 de texto.
- Reserva/limpia bitmap NBG1 RGB555.
- Dibuja `twc_arcade_draw_loading` una vez.
- El callback espera una presentación antes de leer KERNEL, PROGRAM y TRANSFER.
- `progress` actualiza sólo la barra con bytes leídos reales.

`arcade_draw.h` contiene el arte azul oscuro, líneas horizontales, título pequeño y LOADING grande amarillo/naranja. Su tipografía son rectángulos derivados de glifos 5×7; no depende de la fuente nativa del juego.

### Segundo loader

`console/console_runtime.c:92` arma `TWC_LOADING_BOOT` al primer acceso de archivos. `twc_console_runtime_tick` admite la fase previa a `FONT_MODE` y después el negro/fade nativo. La función `glyph` elige entre:

- fuente inicial de SGL de 8 bpp en VRAM60000, ASCII×2 como número de patrón;
- descriptores de fuente definitiva del juego a partir de06070ad4, de dos celdas de alto.

Se trata de un segundo renderizado, no de una continuación del bitmap de Jo. La cabecera `arcade_draw.h` compartida no hace que los dos diseños ni sus dimensiones sean iguales. La regla actual contradice explícitamente el requisito corregido de un único loading inicial.

## 2. Evidencia visual ya existente

Origen: `../tecmo-v9-work/n_cold35/capture.mp4`, con metadatos en `n_cold35/run.json`.

El registro vincula la captura al BIN:
`77025c5922c4696af13871fc15bb760ed4da27ff78d6cda3825cd2541aa11851`,
el mismo build N congelado. La captura normaliza la salida a640×480; no sirve para medir sincronía eléctrica del Saturn.

Se extrajeron hojas de fotogramas del vídeo existente (sin emular):

- `/tmp/twc_n_boot_existing.png`: primeros15s a1fps, reducidos a320×240 por celda.
- `/tmp/twc_n_handoff_existing.png`: desde15s, 15 muestras a2fps.

Observación aproximada:

- 12–17s: loading grande azul del bootstrap, legible y con barra avanzando.
- Desde17.5s: loading diferente sobre negro, letras pequeñas y barra de puntos.
- Hacia22s: el segundo loading adquiere fuente grande y otro aspecto.

El primer bitmap no aparece corrupto en estas muestras. El segundo sí cambia visiblemente de fuente/tamaño. No inferir de estos pocos fotogramas ausencia de un defecto intermitente, ni validación del hardware.

## 3. Comprobación del dibujo inicial y memoria

Fuentes locales primarias: SDK Jo Engine2026.7 incluido en el proyecto, no documentación de versiones diferentes.

### Pitch, resolución y color: consistentes

`main.c:32..41` indexa:
`bitmap[(y+row)*JO_VDP2_WIDTH + x+column + (JO_TV_WIDTH-320)/2]`.

`jo/conf.h:139..143` fija bitmap512×256 aunque la salida sea352×224. El makefile consola establece352×224; la imagen lógica320×224 queda centrada con margen horizontal16. No hay evidencia de confusión entre ancho de salida352 y pitch512.

`arcade_draw.h` usa RGB555 con bit15, equivalente al formato de32768 colores elegido por el SDK. Las coordenadas de su dibujo son positivas y quedan dentro del lienzo lógico320×224; no llegan al último píxel del bitmap ni a las fuentes.

### Reserva y solapamientos: sin fallo encontrado

`vdp2.c:3217..3250` reserva NBG1 al comienzo de A0. Bitmap512×256×2 ocupa256KiB: A0+A1, offsets00000..3ffff.

La fuente Jo queda en offset60000..61fff y su mapa en76000..77fff, según el guard de `main.c:8`. No se solapan con ese bitmap.

El color de fondo ocupa la última palabra A1. Las rutinas de reserva/limpieza lo salvan y restauran (`vdp2.c:3082..3093`, `3238..3243`). El arte sólo cubre224 filas, por lo que sus propios rectángulos tampoco escriben ahí.

### No hay carrera de clear-DMA demostrada

`tools.c:886..902`: `jo_dma_fill32` espera explícitamente a terminar el DMA antes de volver; luego purga la caché destino. Por tanto, el siguiente dibujo CPU no corre mientras continúa aquel borrado.

### Acceso CPU y publicación

`vdp2.c:962..1079` recalcula ciclos VRAM y reserva slots CPU; `jo_vdp2_set_bitmap` configura color, modo, dirección y ciclos. El bootstrap no inventa sus propios ciclos.

El SDK aplica registros antes de `jo_core_run` en el siguiente VBlank. `main.c` espera un límite de presentación antes de su I/O largo. La carga no necesita un `jo_core_run` paralelo para mantener una imagen estática.

Hay una mejora localizada posible: actualmente `jo_core_init` solicita displayon antes de que el arte completo esté dibujado, por lo que se puede ver la construcción del primer cuadro si cruza VBlanks. Publicar el cuadro completo una vez dibujado evita esa exposición. No presentarlo como causa comprobada de temblor continuo o desaparición del césped. Las APIs `jo_core_tv_off/on` sólo modifican shadow: si se usa esta mejora, esperar una publicación de VBlank real, no asumir que dos llamadas consecutivas equivalen a apagar/encender inmediatamente.

## 4. Qué cambió desde v8 y qué implica

### Handoff de display

v8 apagaba VDP2 durante `twc_retail_handoff_reset`. v9:

- excluye ese apagado en consola (`handoff/twc_retail_handoff.c:109..114`);
- mantiene bitmap Jo visible durante `twc_console_boot`;
- apaga al terminar el bootstrap de filesystem, antes del init SGL (`kernel.c:270..286`).

`twc_retail_handoff_display_off` espera VBlank y escribe `TVMD = mode & 1`, conservando el bit del clock de puntos (`handoff.h:43..51`). La espera tiene timeout con fallo, no un bucle infinito.

Este retraso está probado. Por sí solo no demuestra el defecto físico: el apagado sigue antes de que SGL inicialice el display. Mantenerlo es compatible con un único loading inicial. Volver al apagado temprano también sería una intervención acotada, pero ampliaría negro inicial; no hay que elegirlo sin necesidad para eliminar el segundo renderer.

### Clock352 nuevo

v8 usaba el default Jo320. v9 empieza352 para coincidir con el clock requerido por SGL704×448. `core.c:686..693` explica que el cambio BIOS de clock resetea VDPs, SCU y slave antes de configurar Jo. El contrato `bootstrap_clock.json` guarda la comparación de clock original SGL y su modo0x1c.

Una hipótesis inicial era que al evitar el reset posterior quedasen registros Jo sin reset. La evidencia local la debilita: `loading_display.json` guarda la tabla SGL inicial completa de288bytes (`raw398856`), y la auditoría de v8 demuestra que el publicador SGL copia144palabras/288bytes de060ffcc0 a25f80000 antes del hook610. No hay base para declarar JoRAMCTL residual como causa permanente.

Recomendación: no cambiar clock a ciegas en el parche mínimo. Reservar la comparación clock0/1 como diagnóstico si subsiste el defecto después de retirar la intervención runtime. Conservar en cualquier ruta el fix de stack slave060002ac←literal SGL06064e80; hay prueba previa de corrupción de kernel sin él.

## 5. Propuesta mínima y comprobaciones útiles

1. Conservar un único loading en `jo_main`, con progreso del bootstrap.
2. Retirar la activación/renderizado de `TWC_LOADING_BOOT` y `TWC_LOADING_MATCH` en runtime. La ruta runtime no debe escribir TVMD, modo/color/zoom NBG, ventanas ni mapas para loading.
3. Conservar controles P2/pause/reset y no confundirlos con la lógica de loading eliminada.
4. Mantener un handoff único con displayoff antes de SGL; comprobar que ningún callback Jo ni loading nativo lo vuelve a activar después.
5. Si se cambia la presentación del primer cuadro, garantizar que se oculta durante el dibujo y se publica terminado, sin nuevos cambios de resolución durante el juego.

Verificación necesaria para esta regresión:

- Captura fría desde BIOS con el BIN exacto: un solo diseño, un solo intervalo de loading. No loaders en Tecmo/attract, selector, vista ni previa del partido.
- Cubrir transición hasta un partido con RBG/césped visible y varios ángulos, incluyendo vuelta a título y segunda entrada.
- Comparar por frame las escrituras TVMD y las diferencias hardware/shadow al hook después DMA: el loading retirado no debe alterar nada allí.
- Comprobar pause/resume y P2 porque comparten runtime y sus cambios no deben perderse.
- Distinguir host/SH2/emulador de validación física. La prueba decisiva de la pérdida de sincronía reportada requiere Saturn/MODE o captura de su señal; un emulador puede ayudar a detectar escrituras indebidas, no demostrar estabilidad eléctrica.
- Las pruebas existentes `test_boot_loading.py` verifican tamaño de chunks/FNV/progreso, no calidad del display. `test_handoff_display.py` verifica máscara y timeout; `test_kernel_display_handoff.py` codifica el orden actual. Sus resultados no sustituyen el escenario visual de regresión.

## Límite del informe

Se ha localizado y observado la duplicación y el cambio de fuente. No se declara identificada la causa física exacta del temblor ni la ausencia de césped desde esta revisión bootstrap. El renderer runtime posterior al DMA nativo es la superficie de riesgo más directa y está siendo auditado por separado.

## Apéndice: implementación posterior autorizada — handoff temprano

Después de cerrar el diagnóstico, el coordinador autorizó restaurar el apagado temprano también para consola. Se eliminaron solamente el `#if !TWC_CONSOLE_MODE` y su `#endif` alrededor del apagado al final de `twc_retail_handoff_reset`; se actualizó el comentario contractual del header. El coordinador retiró por su parte la llamada diferida en `twc_fs_init`.

Se conservaron sin cambios el reloj352, la máscara `mode & 1`, la espera de VBlank con timeout y la selección del stack del slave en060002ac. El orden elegido recupera el que usaba v8: apagar mientras SR continúa enmascarado, entregar SR=0 sólo después de éxito y dejar filesystem/SGL fuera de la propiedad del bootstrap. La consecuencia visible prevista es que el negro previo al logo puede durar más; no se añaden otros loaders para taparlo.

Pruebas escritas y ejecutadas antes del cambio productivo:

- `/tmp/twc_handoff_red.log`:9 pruebas,3 fallos esperados. En consola el reset liberaba interrupciones con TVMD encendido; el timeout no impedía esa liberación porque se omitía el helper; `fs_init` todavía accedía a vídeo.
- `/tmp/twc_handoff_green.log`:9 pruebas,0 fallos después de los cambios coordinados.
- `git diff --check` de los cuatro archivos asignados: sin errores.

La prueba nueva ejecuta el cuerpo C completo de reset y las copias reales de vectores sobre memoria MMIO mapeada. Sólo adapta instrucciones SH2 y endpoints BIOS/SMPC que el host no puede ejecutar. El helper real realiza espera, máscara de TVMD y retorno de error; la adaptación de la instrucción final comprueba el estado observable justo antes de liberar SR. La ruta timeout exige62803, modo original intacto e interrupciones aún enmascaradas. También comprueba que el stack del slave sigue siendo060ff700.

El test de `fs_init` ejecuta el cuerpo productivo partiendo del display ya apagado y exige cero accesos VDP2, tanto en éxito como en error CD. No se ejecutó emulador, compilación completa ni commit durante esta subtarea; el coordinador realizará la verificación integrada. Estos9 tests prueban el orden software, no la desaparición física del temblor informado.
