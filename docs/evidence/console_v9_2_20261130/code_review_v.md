# Revisión independiente de V tras retirar el LOADING nativo

Fecha: 2026-11-30. Revisión de solo lectura, sin cambios de producción y sin ejecutar el emulador. Base de comparación: `f2a8e6e054ca219539e5d30d0bcec7d90ad0bad1` (v9.1). Candidato V: BIN `e1d9cde6fbc3a550cdccb54feb522ed22f6ca02f524e22c97fc35fe54a71909d`.

## Resultado y bloqueos

**No encuentro un bloqueo nuevo de implementación para los requisitos revisados.** La ruta que pintaba LOADING durante el juego y alteraba VDP2 se ha retirado por completo. La corrección y la evidencia no demuestran todavía estabilidad de sincronismo en Saturn/MODE físico.

Queda una imperfección visual concreta: **un cuadro previo al loading con una franja blanca a la derecha**, documentado por la revisión del arranque V en `visual_v_cold/observations.json`. Dura unos 16,7 ms y es anterior al primer cuadro de loading, que ya se publica completo. No se debe presentar la entrega como si tampoco existiese ese destello, ni asignarle una causa sin prueba. No he encontrado evidencia que vincule ese cuadro aislado con el temblor persistente o la pérdida de césped durante el juego.

## Coherencia entre fuentes y candidato

`code_review_identity_v.json` comprueba que las **98 fuentes compiladas no derivadas** del árbol actual coinciden con la instantánea congelada de V. El header generado de identidad de payload se excluye de esta comparación del árbol actual porque depende del perfil; los bytes y hashes propios de V se verifican en su congelación.

Las ocho funciones retenidas de `console_runtime.c` —`cell`, `glyph`, `text`, `pause_map`, las tres de pausa y `twc_console_join_poll`— son **textualmente idénticas** a v9.1. Los módulos de controles, ensamblador de salida de controles, CRT, caché de equipaciones y empaquetado de recursos tampoco cambiaron. Por tanto, esta corrección no introduce un rediseño de esos comportamientos.

## Requisitos revisados

### Un único loading en el bootstrap

- `main.c` pide apagar la salida y espera una publicación VBlank efectiva antes de limpiar/dibujar el primer bitmap. Solo solicita encender tras terminar el diseño. El callback conserva un primer ciclo sin lectura pesada para permitir su presentación.
- El nuevo test de presentación ejecuta las funciones reales del bootstrap con una publicación Jo diferida; incluye encendido pendiente, contador que desborda y VBlank detenido. La revisión de vídeo V confirma que el primer loading visible está completo.
- `twc_retail_handoff_reset` apaga la salida antes de liberar SR y antes de entrar en la inicialización original. `twc_fs_init` ya no vuelve a tocar display al finalizar.

### Ningún loading nativo tras el handoff

- `kernel.c` no llama al tick de loading desde el servicio VBlank ni arma un ámbito al leer un archivo.
- Se retiraron `twc_console_runtime_tick`, `twc_console_loading_begin`, los wrappers mode/view y sus tablas de registros. Ya no existe en ese renderer la secuencia de `TVMD=0` seguida de restauración, ni la escritura temporal de `BGON=1`.
- La preparación conserva y valida los cinco punteros originales de modo/vista y sus consumidores vivos. El consumidor retirado de estadísticas sigue cubierto por la instalación previa de su región, sin reutilizar el literal vivo `6d78`.
- La auditoría lee el ELF compilado y `PROGRAM.BIN` congelados: rechaza símbolos antiguos, parches de loading y punteros desviados. No se limita a buscar nombres en fuentes.

### Pausa, P2 y regresos

El código retenido conserva el mapa original de texto, las anchuras de fuente, el backup/restauración de 864 bytes en scratch y las restauraciones de los tres punteros y estilo usados por P2. Los controles de Start, acorde A+B+C+Start y salida BIOS no se modificaron. La comprobación de comportamiento de cada control y BIOS pertenece a la auditoría específica del root; la auditoría nativa siguiente acredita la continuidad y el estado del motor alrededor de esas acciones.

## Auditoría completa de las capturas V sin BIOS

`acceptance_native_v.json`: **PASS** para los 16 endpoints solicitados y su cadena de procedencia. Se verificaron 14 controles estáticos y 75 de estado, además de las identidades de disco, BIOS, código instalado, entradas SDL, snapshots y vídeos comprobadas por `verify_chain`.

- `v_pause`: estado runtime `[0,1,0,0,0,0,0,0]`; solo la palabra de pausa está activa.
- Los otros 15 endpoints tienen `[0,0,0,0,0,0,0,0]`.
- `v_match`, `v_resume` y `v_p2_confirm` tienen tarea de partido activa `0600d114`, `TVMD=81c3`, `BGON=1013`, coherencia entre dispositivo y sombra nativa de los registros de RBG/mapas/ciclos, VRAM/CRAM no borradas y última lectura con tamaño/FNV esperado.
- La identidad de `FIELD6.DAT` y el bloque original del importador FIELD/SORA/estadio permanecen intactos.

BIOS está excluida deliberadamente: al entrar en ella termina la continuidad nativa y esa memoria puede reutilizarse. Su endpoint necesita su verificación terminal separada.

## Límites materiales

La grabación y los snapshots prueban el resultado observado de Mednafen y la eliminación del código conflictivo. No son una medición eléctrica de sincronismo ni una traza de cada escritura durante el barrido. La revisión visual del partido V sí muestra el césped y líneas completos en las muestras, y el marcador queda alineado verticalmente en los 73 fotogramas finales medidos, pero es un fragmento inicial de un partido. No debe extrapolarse a todos los estadios, vistas o duración completa.

W necesita sus propias capturas y auditoría antes de atribuirle esos resultados. La comprobación física de ambos perfiles y la correlación del destello previo siguen pendientes. No propongo ampliar el parche a reloj, SDK, CRT, caché o importadores sin nueva evidencia.
