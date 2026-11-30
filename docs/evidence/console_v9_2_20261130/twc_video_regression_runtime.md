# Diagnóstico de vídeo / runtime LOADING — v9.1 N

Fecha: 2026-11-30. Inspección de solo lectura de `/workspace/scratch/2f91e6fc1137/tecmo-v9`, commit `f2a8e6e054ca219539e5d30d0bcec7d90ad0bad1`, y estados Mednafen ya existentes. No se han modificado fuentes ni ejecutado emulador. No hay reproducción en Saturn/MODE ni prueba del sincronismo físico.

## Resultado principal

Hay una escritura concreta y prescindible que merece máxima atención: **cada frame de LOADING nativo escribe TVMD=0 y después TVMD=sombra|0x8000**. La sombra real del juego es `0x81c3`, correspondiente a 704×448 entrelazado doble. Por tanto, la primera escritura no se limita a ocultar la imagen: también borra transitoriamente los bits de resolución y entrelazado. Es un candidato fuerte para el síntoma de sincronismo, pero la inspección estática no demuestra cómo ni cuándo los captura el hardware real. El mismo patrón ya existía en M; no fue introducido por el ajuste de ámbito de N.

La petición actual permite retirar por completo esa ruta: **conservar solamente el loader del bootstrap que sustituye a Jo Engine y eliminar ambos ámbitos BOOT y MATCH del loader nativo**. Conservar BOOT nativo seguiría dando una segunda presentación de carga con otra fuente.

## Evidencia y alcance

### 1. TVMD transitorio

`native_cd_r03/original_boot/console/console_runtime.c`:

- Líneas 66–76: último elemento de `loading_offsets` es `0`, último de `loading_values` es `0`.
- Líneas 79–89: el bucle escribe todos los elementos, incluido `R16(0x25f80000)=0`; luego escribe CHCTLA y `R16(0x25f80000)=R16(0x260ffcc0)|0x8000`.
- Líneas 163–167: se ejecuta tras borrar 256 celdas y dibujar texto/barra, en todos los ticks activos.
- Líneas 130–131: TVSTAT.VBlank se comprueba solamente al entrar. No hay comprobación final ni presupuesto temporal que pruebe que el último write sigue en VBlank.

La semántica de bits está documentada en el SDK local `cd_environment/sdk/joengine-2026.7/jo_engine/vdp2.c`, líneas 150–159 y 1325–1355. Su implementación normal de display off preserva los bits de modo; no equivale a TVMD=0.

Lectura independiente de MCA existentes mediante `tecmo-v9-work/final_review/verify_chain.py:mca_memories`:

| Estado congelado | TVMD en sombra nativa | BGON en sombra y dispositivo | ffc13 / ffc1b |
|---|---|---|---|
| n_cold35 | 0x81c3 | 0x1003 | 0 / 0 |
| n_attract12 | 0x81c3 | 0x1013 | 0 / 0 |
| n_attract20 | 0x81c3 | 0x1003 | 0 / 0 |
| n_confirm | 0x81c3 | 0x1013 | 0 / 0 |
| n_match | 0x81c3 | 0x1013 | 0 / 0 |
| m_match | 0x81c3 | 0x1013 | 0 / 0 |
| s_match | 0x81c3 | 0x1013 | 0 / 0 |

En los estados de partido, el dispositivo conserva RBG0 habilitado. Son estados finales de emulación, no trazas de escrituras transitorias ni prueba de que una Saturn mantenga sincronismo.

### 2. Propiedad del publicador y coste en IRQ

`kernel.c:142–156` ejecuta primero `twc_console_crt_apply`, después `twc_console_runtime_tick`, desde native610. `kernel.c:321–324` arma el loader en `read_file`.

El publicador original de SGL copia 288 bytes de sombra VDP2 y, cuando procede, las tablas de rotación, antes de native610. Los contratos y la preimagen de `prepare_payload.py` conservan esa secuencia. El callback corre también por el camino en el que se omite la publicación SGL. El runtime normalmente respeta `ffc13` y `ffc1b`; su fase inicial con log_sequence1/FONT_MODE0 **omite expresamente el guard ffc13**. La justificación documentada es que SGL ya terminó de inicializar VRAM/fuente/VDP1 antes de habilitar IRQ, aunque su contador inicial sigue en 5.

Esto no prueba una carrera nueva concreta. Sí introduce más accesos CPU a VRAM y cambios de hardware después de SGL y antes de que termine el ISR; los tiempos de arbitraje reales no están cubiertos por el modelo host. La secuencia de VBlank/input ya existía antes de este loader y se necesita para controles; no debe revertirse al quitarlo.

### 3. Césped / RBG

El overlay pone BGON=1, de modo que oculta RBG0 mientras se muestra. También cambia formato, mapas y scroll de NBG0, ventanas, prioridades y offsets de color. No escribe CRAM, RAMCTL ni los registros de ciclos VRAM. Su mapa ocupa solamente x92–123/y10–17 de la segunda página de texto `0x25e7e000`; no hay evidencia de escritura directa en los datos de textura o tablas RBG.

Al salir, `registers(0)` repone todos los registros de su lista desde la sombra nativa actual y reaplica CRT. Por inspección no falta un registro sobrescrito en la lista de restauración, ni queda BGON desactivado en las MCA de partido inspeccionadas. Es razonable investigar pérdida/retardo de publicación o sincronización antes de concluir que los assets de césped se han corrompido. No hay prueba aquí de que la compresión de CD produzca este síntoma.

`console_crt.c:90–147` deriva scroll/ventanas/RBG desde las sombras y no escribe TVMD. El diff exacto desde v8 `69823a3ac042b2eb42e220106ad5d38494c96f1b` solo acota la ocultación de fondos a OPTIONS..CRT, evitando que se aplique a PAUSE. Su matemática RBG y publicador VDP1 no cambiaron. Conservarlos es la corrección mínima.

### 4. Por qué las verificaciones previas no excluyen el fallo físico

`console/tests/test_runtime.c:11–38` representa MMIO y VRAM mediante arrays: solo conserva el último valor escrito, no la secuencia de TVMD, el tiempo, scanout, arbitraje ni latencia de IRQ. `setup` fija además TVMD=0x8103 (línea 94), sin los bits de entrelazado del valor real 0x81c3. Los tests comprueban límites de mapa y restauración final, pero no cubren este modo de fallo. Las capturas y MCA finales tampoco lo descartan.

## Hipótesis jerarquizadas

1. **TVMD=0 transitorio en cada tick de LOADING.** Escritura y cambio de bits comprobados; relación con pérdida de sincronismo físico pendiente. Se elimina totalmente suprimiendo la ruta nativa.
2. **Accesos de overlay/publicación que exceden la ventana efectiva de VBlank o interfieren con el primer estado de SGL.** Hay solo un guard inicial y un bypass temprano de ffc13; no hay medición física. Compatible con corrupción visible/transiciones, pero aún hipótesis.
3. **Restauración/visibilidad RBG en transición.** Overlay deshabilita RBG0 y lo restituye; no aparece pérdida persistente en los estados inspeccionados. Eliminarlo retira ese segundo propietario de BGON, pero no autoriza a afirmar que el césped quede validado físicamente.
4. **CRT heredado o publicación original.** Menor prioridad por ausencia de cambios sustanciales desde v8. Considerar solo si persiste el síntoma con el loader nativo retirado.

La doble pantalla de carga es un incumplimiento directamente explicado por las dos rutas de render distintas; no depende de confirmar ninguna hipótesis de sincronismo.

## Eliminación mínima propuesta

1. Quitar `twc_console_runtime_tick` de native610 y `twc_console_loading_begin` de read_file.
2. Dejar sin parchear/restaurar los cinco punteros originales: 0x06006d78, 0x06008068, 0x060082c8 y 0x060084f0 → 0x0603c7e0; 0x0600890c → 0x0600a19c. Retirar los requisitos de símbolos y el parcheo `console_loading_scope_pointer` asociados en `prepare_payload.py`/`console/prepare_console.py`.
3. Eliminar tabla de registros, tick, begin, wrappers y ámbitos BOOT/MATCH. Conservar las funciones de texto/mapa que usa PAUSE, `twc_console_pause_*`, `twc_console_join_poll`, cambios P2 y controles de vuelta al título/BIOS. Mantener la estructura de estado si su ABI/lectores actuales lo requieren; no necesita rediseño para solucionar esto.
4. Mantener native610 y su orden de entrada, CRT, publicador VDP1, kernel/CD/compresión/caché ya existentes. No cambiar fades, modos ni esperas originales de juego para esconder el problema.
5. Verificar estáticamente que no quedan hooks/call sites de LOADING nativo y que los cinco punteros tienen sus destinos originales en el payload final. Reejecutar las pruebas significativas de pausa/P2/controles, renderer y cadena de construcción modificadas por esta eliminación.
6. Una nueva prueba en emulación puede acreditar una única carga inicial, selección/attract/partido sin overlay, RBG0 y pausa/P2. La estabilidad de Saturn/MODE y su sincronismo requieren la prueba física posterior y deben seguir marcadas como pendientes hasta tenerla.

No he revisado en profundidad el bootstrap Jo/clock handoff, asignado a otro diagnóstico paralelo; este informe cubre el runtime nativo.
