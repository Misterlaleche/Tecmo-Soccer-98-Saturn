# Console Menu v8 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Convertir el arranque arcade y sus ajustes a un flujo de consola sin monedas, con centrado CRT y attract legible.

**Architecture:** Gateway y CRT residentes en las regiones auditadas del antiguo poll y renderizadores de crédito; interfaz temporal en LWRAM con retorno en HWRAM. Se reutilizan el renderer, el planificador y las opciones originales; el guardado usa la BIOS interna de Saturn.

**Tech Stack:** C freestanding y ensamblador SH-2 big-endian, Python para parches/inspección, Jo Engine2026.7 para bootstrap, Mednafen1.32.1 para ejecución.

**Spec:** docs/superpowers/specs/2026-11-29-console-menu-v8-design.md

## Checkpoint de implementación

Build C congelado: BIN SHA-256
`b19bef1cef7dd8ac846a5760d548ab706069908e05d0efd9fb2f58aa17e57e15`.
El estado de las casillas refleja la evidencia existente en este checkpoint,
incluido el cierre del partido y el regreso visible a la demostración. El índice
[runtime](../../evidence/console_v8_20261129/runtime/README.md) identifica las
capturas, y [STATIC_AUDIT.md](../../evidence/console_v8_20261129/static/STATIC_AUDIT.md)
los contratos y pruebas de componentes.

| Elemento | Distribución final del build C |
| --- | --- |
| Kernel | 9.136 bytes inicializados; fin `0x06003cbc`, 68 bytes libres antes de `0x06003d00` |
| Auxiliar | 258 bytes, `0x06008a9e..0x06008ba0`; literales desde `0x06008b90` |
| Residente consola | 1.604 bytes, `0x06008e88..0x060094cc`; código/datos termina en `0x06009474` |
| Estado consola | 64 bytes, ABI 1, `0x06009480..0x060094c0` |
| Overlay | 4.996 bytes inicializados, FNV-1a `0779bc58`, entrada `0x00200010`; fin con BSS `0x00201418` dentro de reserva hasta `0x00210000` |
| BIOS LIB / WORK | LIB `0x00210000..0x00214000`, WORK de 8.312 bytes desde `0x00214000`; reserva termina en `0x00216100` |

La revisión de BIOS corrigió la guarda de tabla: `0x06000354` apunta a WORK,
mientras las funciones apuntan a LIB. Las pruebas RED/GREEN y seis guardas
estáticas de la BIOS exacta están conservadas. Los 16 callers de crédito que
permanecen se redirigen al único RTS de `0x06008e88`; los otros tres desaparecen
con el poll sustituido.

## Global Constraints

- EPR World Cup verificado `01fffeb510af9b3d37ff0c702f91f12562096a091a81e8afe1cef30f5dec7f2c`.
- Kernel `0x06000d00..0x06003d00`; ventana privada hasta `0x06004000`; ningún aumento implícito.
- Feature `--console-mode` explícita; v7 y sus recibos no se sobrescriben.
- No guardar ROM/BIOS/discos completos en Git ni modificar los recursos de juego ajenos al cambio.
- No formatear backup, no escribir fuera del archivo propio y no simular éxito.

## Review Focus

- Una pulsación mantenida que abre menú no debe elegir New Game inmediatamente.
- B/cancelación y Default deben restaurar/editar el borrador sin consumir partidas.
- Datos persistidos truncados, de otra versión o fuera de rango no deben propagarse al juego.
- El buffer temporal no debe seguir ejecutándose cuando la siguiente carga lo reutilice.
- CRT debe mover también RBG0 del campo y las tablas de scroll, sin acumular desplazamiento cada frame.

### Task1: Contratos y política de entrada sin moneda

Files: input/twc_native_input.c, input/twc_pad.c, nuevo test_console_input.c.

- [x] Conservar contratos estáticos de flujo, opciones y guiones con preimágenes.
- [x] Añadir caso host que falle: Start elegible sin monedas; L y sus releases nunca suman crédito ni eventos.
- [x] Implementar política bajo TWC_CONSOLE_MODE; mantener perfiles históricos sin flag.
- [x] Verificar ambos mandos, colas inválidas, inicio/cancelación y cero contadores de moneda en host.

Resultado: 7/7 escenarios y 1.276 checks de consola; regresiones históricas de
input/bridge/pad conservadas. La estructura de entrada sigue midiendo 88 bytes.

### Task2: Estado, módulo temporal y guardado

Files: nuevo directorio original_boot/console/, build_original.py, prepare_payload.py.

- [x] Definir ABI del estado y formatos del módulo/archivo persistido antes de conectar callbacks.
- [x] Probar serialización, rangos, archivo ajeno/truncado, errores de driver y ausencia de Format/Delete.
- [x] Integrar carga de código con tamaño/FNV, regiones ELF acotadas y bytes previos verificados.
- [x] Implementar lectura y Save & Exit mediante BIOS con WORK de 8.312 bytes y reset protegido.
- [x] Comprobar mapa y marcos de pila de compilación, y que el retorno quede fuera del módulo reutilizable.

Resultado: formato 4/4 y 7.344 checks; almacenamiento 11/11 y 142 checks. La
cota de 88 bytes corresponde sólo a funciones propias de almacenamiento, no
a BIOS/caller/IRQ. `c_cold_restore24` recupera el paquete personalizado y CRT
desde sólo el BKR interno, con `resume_requested=false` y `load_status=0`.

### Task3: Menú New Game/Options

Files: console/UI y gateway; prepare_payload.py con manifest de parches.

- [x] Fijar preimágenes del poll `0x06008a9e`, dispatcher `0x06005884` y todos los callers de crédito afectados.
- [x] Integrar salto al título por limpieza normal y apertura/cancelación sin servicio `0x664`.
- [x] Dibujar menú con impresor `0x0603e110` y clear `0x06009f58`, con fuente y marcador originales.
- [x] Editar los cuatro campos y Default; guardar antes de publicar y llamar `0x0600506a`.
- [x] Verificar captura real de título/menú/opciones y un inicio aceptado al confirmar New Game.

Resultado: Tecmo `PRESS START`; título `PRESS START BUTTON` visible en el
fotograma 131 de `c_title_ready4`; menús sin créditos; edición Hard/120/60/
5 Kick & SD, guardado y cancelación observados. El host cubre la liberación de
la pulsación de apertura y los retornos inválidos. El campo registra un único
inicio P1 y cero monedas/créditos.

### Task4: CRT Adjust

Files: console/CRT y contrato del publicador VDP.

- [x] Auditar preimágenes del publicador y los planos activos observados.
- [x] Probar matemáticamente identidad, signo, límites y ausencia de acumulación.
- [x] Integrar X/Y sobre NBG, VDP1 y parámetros RBG, con referencia de bordes y centro.
- [x] Capturar centro, cuatro esquinas, cancelación y restauración; comprobar `(4,-3)` al llegar al campo.

Resultado: `crt_extremes_report.json`, `overwrite_defaults_report.json` y
`field_crt_report.json` conservan las observaciones. El campo comprueba sombras
y ecuaciones RBG para un offset guardado; no es una comparación de píxeles de
dos simulaciones idénticas ni una prueba física Saturn.

### Task5: Pausas de carteles del attract

Files: contrato de 112 operandos y console/prepare_console.py.

- [x] Verificar que todos los originales coinciden con el EPR y se clasifican como cartel de texto.
- [x] Cambiar a 184/181 ticks según fade 4/1 para 180 periodos a brillo pleno.
- [x] Conservar los waits excluidos mediante parches acotados con guardas.
- [x] Medir una secuencia representativa real con traza y vídeo, separando espera nominal y duración observada.

Resultado: dos carteles grabados mantienen exactamente 180 fotogramas de
brillo completo (3,003 s a 60000/1001 Hz); START desde el cartel abre el menú
sin aumentar los inicios ni New Game.

### Task6: Validación integrada y entrega

- [x] Arranque propio, ausencia de monedas, New Game, filas de Options, B y Default.
- [x] Guardar cambios y comprobarlos desde un nuevo arranque con sólo BKR persistido, sin savestate.
- [x] Verificar parámetros derivados y entrada al campo con la misma imagen; comprobar CRT y contadores de inicio/moneda.
- [x] Revisar contratos de código y mapa del build C; conservar revisión estática y recibos de componentes.
- [x] Completar partido, verificar cierre y regreso a la demostración del build C.
- [x] Cerrar la suite completa de host y los contratos de fuentes exigidos para la entrega.
- [x] Actualizar ESTADO, RECUPERAR y ARQUITECTURA para v8 conservando el registro v7.
- [x] Regenerar el manifiesto final y registrar commit/identidades de publicación.
- [x] Preparar y verificar los paquetes BIN/CUE y respaldo.
- [x] Publicar Git y guardar los entregables finales.

Fuentes del respaldo: `69823a3ac042b2eb42e220106ad5d38494c96f1b`. La
verificación del paquete y la extracción en otra carpeta pasan; el respaldo
contiene 706 archivos y 49 MCA (47 válidos y dos excluidos documentados).
Las identidades de ambos entregables están en
[release_artifacts.json](../../evidence/console_v8_20261129/release_artifacts.json).

La confirmación física v8 queda separada de esta aceptación en Mednafen.
