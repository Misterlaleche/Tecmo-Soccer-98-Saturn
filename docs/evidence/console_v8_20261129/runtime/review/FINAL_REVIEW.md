# Revisión final de integración — consola v8, build C

## Dictamen y alcance

No quedan bloqueantes detectados en la revisión estática ni en los grupos de
host ejecutados. La única incidencia bloqueante identificada durante esta
revisión, la validación de la tabla BIOS BUP dentro de LIB en lugar de WORK,
está corregida y confirmada por guardado y carga en los estados del emulador.

Build revisada: `/tmp/tecmo-console-v8/build_c`.

- BIN SHA-256: `b19bef1cef7dd8ac846a5760d548ab706069908e05d0efd9fb2f58aa17e57e15`.
- Overlay SHA-256: `cf28baf0206db92d743360baac6c450e3a3f5459f007523ce3a5480b5f112d24`.
- Las fuentes de producción usadas por los grupos de host coinciden con las
  copias disponibles en el snapshot congelado C.

La revisión no ejecutó emuladores, no cambió producción ni manifiestos y no
ejecutó el gate global `check_sources`. Las comprobaciones runtime aquí citadas
son lecturas independientes de estados/capturas generados por el integrador.
El cierre real del partido, regreso posterior y medición visual del attract
permanecen pendientes de esa evidencia integrada al escribir este informe.
No se ha probado v8 en Saturn físico.

## Grupos de host ejecutados

Receta: `run_final_host_review.py`. Recibo completo con comandos, resultados
individuales e identidad de fuentes: `final_host/results.json`.

| Grupo | Resultado |
|---|---|
| Formato y preferencias | 7.344 checks, 4/4 casos |
| Almacenamiento BIOS modelado | 142 checks, 11/11 casos |
| Entrada consola | 1.276 checks, 7/7 casos |
| Entrada legacy compilada con fuentes v8 | 362 checks |
| Bridge legacy compilado con fuentes v8 | 128 checks |
| Mando/SMPC legacy compilado con fuentes v8 | 12 escenarios |
| Matemática CRT | 1.089 combinaciones X/Y |
| UI real con frontera hardware modelada | 11/11 casos |
| Gateway real con frontera EPR modelada | 12/12 casos |
| Parches y límites del payload | 8/8 tests Python |
| Captura en frío con respaldo | 2/2 tests Python |
| Perfiles de compilación | 15/15 tests Python |

Todos pasan. Los grupos legacy usan las implementaciones actuales de
`original_boot/input`, sin activar `TWC_CONSOLE_MODE`; no se limitaron a probar
una copia histórica del código.

### Memoria llena y fallos de guardado

Los casos existentes de almacenamiento verifican que la ausencia de capacidad
para crear un archivo devuelve el error de memoria llena sin escribir; que el
archivo propio existente puede solicitar sobrescritura aunque `datanum` sea
cero; y que cualquier error devuelto por el driver se conserva como fallo.
La posibilidad efectiva de sobrescribir en un dispositivo físico lleno sigue
dependiendo del resultado real del BIOS; el código no convierte ese resultado
en éxito.

También pasan los casos de nombre/tamaño inesperados, paquete propio corrupto,
versión desconocida, errores Stat/Write/Verify/Read, verificación que miente,
lectura posterior diferente, límites/alias inválidos del driver, SMPC ocupado,
timeout, carrera al adquirir la exclusión, respuesta SMPC incorrecta y fallo
durante la restauración. Se comprueban la restauración de SR/vector BIOS y la
conservación del estado previo del botón reset donde la operación permite
completarla.

El caso UI `save_error_does_not_apply` comprueba que un Save fallido permanece
visible, no llama al aplicador de opciones, conserva configuración original y
deja `save_writes=0`. `defaults_cancel` y `crt_cancel` confirman que cancelar
restaura la configuración/centrado aplicados. Estas son pruebas de host con
fronteras hardware modeladas; no afirman una prueba de agotamiento real de la
RAM de respaldo del emulador o Saturn.

## Retorno del controlador de escena 5

Recibo: `scene5_return_audit_c.json`, 10/10 comprobaciones. Se contrastaron los
bytes originales con la memoria del estado C `c_field_controls3`, además del
dispatcher enlazado y las pruebas de host.

1. El controlador original `06005a88` inicializa un byte local de retorno en
   `SP+12`. La cola `06006380..06006394` recupera ese byte y restaura su frame,
   PR y R8..R14. Esos tramos permanecen iguales en el estado ejecutado.
2. El dispatcher conserva la condición original `(signed char)resultado == 1`.
   El destino es `06005878` para 1 y `060057a6` para los demás resultados.
   Ambas continuaciones originales se conservan.
3. La condición `scene != TITLE` se evalúa antes de entrar en el controlador
   original. No vuelve a evaluarse al salir del juego con `scene=5`; por tanto,
   el retorno no abre el menú ni llama otra vez al controlador por sí mismo.
4. El trampolín de `06005884` ejecuta JSR al dispatcher y, al volver, JMP al PC
   recibido. No modifica SP ni acumula un frame en cada vuelta del ciclo.
5. `06005878` llama a la presentación original `06052da0`, que conserva su
   limpieza y consulta el gateway nuevo mediante el literal `06052e9c`. Un
   START aceptado guarda la solicitud; la reentrada pasa después por el título.
   El camino `060057a6` retoma la secuencia original de attract.
6. El estado de elegibilidad sin monedas no inicia partidas por sí mismo. El
   poll requiere START o una solicitud explícita pendiente; el menú debe
   devolver New Game antes de la transacción 664. Abrir/cancelar el menú no
   consume esa transacción.
7. Todo el retorno del juego está en high RAM. El overlay low RAM ya terminó
   antes de las cargas del juego, de modo que no queda una dirección de retorno
   hacia código temporal sobrescrito.

El caso de host `dispatch_game_return` hace que el controlador modelado cambie
la escena a 5 y prueba los resultados 0 y `0x101`, incluido el truncamiento al
byte original. `dispatch_to_title` y `dispatch_cancel` cubren la reentrada y
cancelación. No se detecta un cambio de semántica del retorno provocado por
el modo sin monedas. La observación del retorno real sigue siendo un requisito
separado del integrador.

## Memoria, persistencia y evidencia visual ya revisadas

`integration_review_build_c.json` conserva la revisión inicial de ABI, límites,
trampolines, publicación CRT y vida temporal del overlay. El kernel termina en
`06003cbc` (68 bytes libres), el código/datos de la cueva en `06009474` (12 bytes
antes del estado) y el auxiliar exactamente en `06008b90` (sin hueco antes de
sus literales compartidos). El overlay completo termina en `00201418`.

`backup_ram_state_audit_c.json` demuestra que el paquete TWCO existe físicamente
en el campo BackupRAM del estado posterior a Save. `cold_persistence_audit_c.json`
comprueba por separado el arranque nuevo con solo un BKR copiado: 16/16 checks;
se recuperan Hard/120/60/penalty2 y CRT(+4,-3), con `load_status=0`,
`module_loads=1`, `menu_opens=0` y `save_writes=0`. El vector BIOS y reset vuelven
a su estado previo.

El título muestra PRESS START BUTTON en el fotograma 131 del vídeo C, a
2,185517 s; identidad y extracción en `title_blink_c/title_prompt_audit.json`.
El menú C no invade el copyright. El campo C observado carece de Credits y
mantiene PRESS START BUTTON para la entrada del segundo jugador.

La revisión del agente CRT está en
`/tmp/tecmo-console-v8/crt_validation/field_crt_report.json`: compara el estado
de campo con sus sombras originales, confirma RBG activo y el mismo
desplazamiento lógico (+4,-3) en VDP1, NBG y tablas RBG. Su alcance es ese
desplazamiento en emulación; no es una comparación física ni un certificado
de todos los modos de vídeo.

## Límites pendientes del cierre integrado

- Fin real del partido y regreso visible desde C, con la identidad del estado.
- Tiempo observado de los carteles del attract y correspondencia con sus
  periodos de scheduler.
- Incorporación de la revisión CRT de extremos/cancelación del agente dedicado.
- Gate global de fuentes y estado final del repositorio, a cargo del integrador.
- Prueba física de Saturn v8 y comportamiento de centrado en el televisor.

No se propone ningún cambio adicional de producción a partir de esta revisión.
