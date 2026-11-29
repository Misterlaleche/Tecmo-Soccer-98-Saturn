# v8 — Adaptación de Tecmo World Cup 98 a consola

## Petición y punto de partida

Petición directa del usuario: eliminar monedas y créditos; Tecmo debe decir
Press Start; el título conserva Press Start Button hasta START, después
New Game y Options; Options expone Difficulty, Play Time, Extra Time / V-Goal,
Penalty Shootout, Default, Save & Exit y CRT Adjust con centrado de imagen.
Los carteles del attract deben permanecer legibles más tiempo.

Base congelada: Git 9f5922fdeb747fc736260fb351a4c00cffa9e6dd, entrega v7,
BIN 66d46cf3baf13e7c1397d2a7976631232a3c0b34f6f32b1a412cb2300e98fba6.
Se trabaja en feat/console-menu-v8-20261129, dentro del worktree existente.
La autorización de implementación es la petición anterior; las elecciones de
navegación y organización que siguen son decisiones del implementador.

Checkpoint implementado y probado: **build C**, BIN SHA-256
`b19bef1cef7dd8ac846a5760d548ab706069908e05d0efd9fb2f58aa17e57e15`.
Las decisiones de memoria descritas abajo corresponden a su mapa final. El
commit y los paquetes definitivos de la entrega quedan a cargo del cierre de
publicación; la base v7 anterior no se presenta como commit final v8.

## Comportamiento

- START en Tecmo/demostración termina esa escena por su salida normal y lleva
  al título. START en el título abre New Game / Options.
- Cruceta arriba/abajo navega, A o START confirma, B vuelve. No se comienza
  partida ni se contabiliza un inicio al abrir o cancelar el menú.
- New Game usa los servicios de inicio ya existentes, con elegibilidad de
  consola independiente de monedas. Se conserva el soporte de ambos mandos.
- La tecla antes asociada a moneda no añade créditos, eventos ni partidas.
  Los tres renderers de créditos se desactivan en todas las escenas.
- Options muestra los campos reales del programa principal: cfg0 dificultad
  Easy/Normal/Hard/Very Hard; cfg1 duración 60/90/120/150; cfg4 V-Goal Off/30/60;
  cfg5 penaltis Off/Sudden Death/5 Kick & SD. No se inventan reglas de juego.
- Los ocho defaults fuente son `01 01 01 01 01 01 00 00`. Los campos no expuestos
  conservan los valores cargados: ampliación para dos personas y divisor del
  reloj. Default restaura también esos campos; cfg6/cfg7 deben ser cero.
- CRT Adjust muestra una referencia de bordes y centro y desplaza todos los
  planos usados por el juego y los sprites. El paso lógico corresponde a dos
  coordenadas en el modo 704×448 y una en RBG 352×224. El rango es −16..+16 en
  cada eje y el centro por defecto es `(0,0)`.
- Los ajustes se editan como borrador. B cancela; Default restaura defaults y
  centro. Save & Exit guarda y verifica primero un archivo propio en la memoria
  interna de Saturn; sólo después publica los valores y aplica la rutina
  original `0x0600506a`. Un error se muestra como error y
  permite volver; nunca se declara guardado si falla. No se formatea memoria.
- Los carteles de texto identificados del attract pasan a 180 periodos a brillo
  pleno; se preservan los demás waits, animaciones y reloj de partido.

## Decisiones de arquitectura

La UI usa la fuente, el impresor y el planificador del programa principal y
aplica sus opciones originales. Game Assignments es un overlay enlazado sobre
`0x06004000` que sustituiría ese programa; no se entra en él. Todas las reservas
se apoyan en regiones y referencias auditadas, con comprobación de preimágenes.

### Distribución final del build C

| Región | Colocación y límites |
| --- | --- |
| Kernel principal | Reserva `0x06000d00..0x06003d00`; 9.136 bytes inicializados; fin con estado `0x06003cbc`, 68 bytes libres |
| Ventana privada ST-V | `0x06003d00..0x06004000` |
| Auxiliar de consola | 258 bytes en `0x06008a9e..0x06008ba0`, código hasta `0x06008b90` y literales compartidos reubicados |
| Residente de consola | 1.604 bytes en `0x06008e88..0x060094cc`; código/datos hasta `0x06009474` |
| Estado de consola | ABI 1, 64 bytes en `0x06009480..0x060094c0` |
| Overlay temporal | Reserva `0x00200000..0x00210000`; 4.996 bytes inicializados, FNV-1a `0779bc58`, entrada `0x00200010`; fin con BSS `0x00201418` |
| BIOS BUP LIB | `0x00210000..0x00214000`, 16.384 bytes |
| BIOS BUP WORK | `0x00214000..0x00216078`, 8.312 bytes; fin reservado `0x00216100` |

Los tres renderizadores CREDIT quedan sustituidos por el código residente. De
19 callers auditados, tres pertenecen al poll retirado y los 16 restantes se
redirigen a un RTS/NOP conservado en `0x06008e88`, manteniendo el delay slot.
El auxiliar desplaza explícitamente los literales que también usa código
anterior. La primera implementación prevista de conservar tres entradas RTS
se reemplaza por este inventario de callers verificado.

El overlay reutiliza staging de recursos después del loader/DMA del título,
con espera explícita `0x0605d3cc`. Su cabecera, longitud y FNV se verifican antes
de ejecutarlo. El retorno y dispatcher permanecen en HWRAM antes de volver a
cargar recursos de juego. La carga inicial de preferencias ocurre al finalizar
CD init y publica los valores antes de que el programa llame normalmente a su
conversión original; no la adelanta sobre BSS aún en inicialización.

### Formato y protocolo del respaldo

`TWC98OPTION` tiene 20 bytes: magic `TWCO`, versión 1, cuenta 8, X/Y s8,
configuración de ocho bytes y FNV-1a32 big-endian. Se validan tamaño, cabecera,
hash y rangos. La consulta de directorio debe devolver un único nombre exacto y
tamaño 20 antes de Read. La sustitución exige que el archivo anterior sea un
paquete válido propio. Un archivo corrupto o incompatible con el mismo nombre
produce error, también después de elegir Default. Las rutinas sólo usan el
dispositivo interno 0 y no formatean ni borran datos.

La reserva WORK usa la corrección Sega STN-52 de 8.312 bytes. La BIOS verificada
instala su tabla de funciones en **WORK `0x00214000`**, mientras sus entradas
apuntan al código LIB; esta distinción corrige la primera guarda del adaptador.
El protocolo SMPC consulta el estado real de RESET mediante INTBACK, espera y
revalida SF/PDE antes de cada comando, deshabilita RESET durante BUP y lo vuelve
a habilitar sólo si estaba habilitado al entrar. Todas las esperas están
acotadas; se restauran SR y el puntero de tabla previo.

## Evidencia y límites

Los [contratos estáticos](../../evidence/console_v8_20261129/static/STATIC_AUDIT.md)
conservan EPR, BIOS, preimágenes, pruebas RED/GREEN y medidas de objetos. El
[índice runtime](../../evidence/console_v8_20261129/runtime/README.md) conserva
las capturas del build C y distingue continuaciones de arranques nuevos.

Ya observados en Mednafen: Tecmo `PRESS START`; título `PRESS START BUTTON`
durante su parpadeo; New Game/Options sin créditos; Hard/120/60/5 Kick & SD y
CRT `(4,-3)` guardados; `c_cold_restore24` recupera esos valores copiando sólo
BKR; cuatro esquinas CRT, cancelación y sobrescritura con Default; campo visible
en `c_field_controls3` con `starts=[1,0]`, monedas/créditos cero y desplazamiento
coherente en VDP1/NBG/RBG.

La duración de dos carteles se midió en vídeo: 180 fotogramas a brillo pleno
cada uno (3,003 s a 60000/1001 Hz). El partido termina JPN 0–KOR 3; el cierre
P1/sesión y el regreso visible a la demostración quedan registrados. START
desde el título posterior vuelve a abrir el menú sin iniciar otra partida.
El cierre de la suite de fuentes y las identidades de publicación/paquetes
se registran en la evidencia de entrega.
Las cuatro esquinas se ejecutaron en la pantalla CRT; la comprobación del campo
cubre el offset guardado `(4,-3)`. Cada build y estado conserva su identidad.
Las pruebas de host, Mednafen y Saturn físico se distinguen; v8 aún no tiene
confirmación física.
