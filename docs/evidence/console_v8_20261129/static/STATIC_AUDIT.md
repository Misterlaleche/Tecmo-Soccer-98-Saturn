# Auditoría estática de la adaptación a consola v8

Fecha: 29 de noviembre de 2026. Base de investigación: commit
`9f5922fdeb747fc736260fb351a4c00cffa9e6dd`, rama
`feat/console-menu-v8-20261129`.

Esta carpeta conserva los contratos del programa original, las pruebas de host,
las mediciones de objetos SH-2 y la justificación del guardado de opciones. El
resultado principal es una política de inicio sin monedas, con ajustes propios
que se aplican mediante la rutina original del juego y un archivo de 20 bytes en
la memoria interna de Saturn. La auditoría corrigió una premisa del primer
adaptador de respaldo: **la tabla de funciones BUP reside en WORK; sus funciones
residen en LIB**. La prueba de esa distinción está incluida y es reproducible.

Este informe no acredita una partida, una duración física de carga ni un ciclo
de guardado en consola. Su autor no ejecutó Mednafen ni Saturn para estas tareas.
La aceptación del build combinado y sus capturas corresponde al informe de
integración de esta misma entrega.

## 1. Qué se conserva y cómo interpretar la identidad

El [inventario](research_inventory.json) identifica 43 archivos de investigación
seleccionados, con tamaño, SHA-256 y procedencia. Se conservan recibos históricos
sin sustituir sus hashes por los de una compilación posterior. Los informes de
investigación describen distintas fases: una frase como «pendiente de integrar»
en uno de ellos pertenece a esa fase, aunque la integración exista ya en las
fuentes actuales.

La [identidad actual de fuentes](source_identity.json) es una instantánea del
árbol de trabajo, incluidos archivos aún sin commit. Su `base_commit` identifica
la base Git; los SHA-256 de cada archivo identifican el contenido efectivamente
documentado. No se presenta ese commit base como el commit de la entrega v8.
Los archivos generados de disco y los manifiestos de builds congelados mantienen
sus propias identidades fuera de esta instantánea.

| Área | Informe | Contrato o recibo principal |
| --- | --- | --- |
| Entrada sin monedas | [INPUT_POLICY_REVIEW.md](input_policy/INPUT_POLICY_REVIEW.md) | [input_policy_contract.json](input_policy/input_policy_contract.json) |
| Opciones originales | [GAME_OPTIONS_REVIEW.md](options/GAME_OPTIONS_REVIEW.md) | [game_options_contract.json](options/game_options_contract.json) |
| Formato y BIOS de respaldo | [STORAGE_REVIEW.md](storage/STORAGE_REVIEW.md) | [storage_contract.json](storage/storage_contract.json), [bup_table_audit.json](storage/bup_table_audit.json) |
| Flujo y vida del módulo | [FLOW_AUDIT.md](flow/FLOW_AUDIT.md) | [flow_contract.json](flow/flow_contract.json), [IMPLEMENTATION_VERIFICATION.md](flow/IMPLEMENTATION_VERIFICATION.md) |
| Centrado y textos de demostración | [CRT_ATTRACT_REVIEW.md](crt_attract/CRT_ATTRACT_REVIEW.md) | [crt_contract.json](crt_attract/crt_contract.json), [crt_runtime_patch_contract.json](crt_attract/crt_runtime_patch_contract.json) |

La única adaptación de un script copiado es
[`crt_attract/analyze_attract.py`](crt_attract/analyze_attract.py): recibe rutas
explícitas por CLI y emite solamente el JSON de operandos y su tabla. Se retiró
la salida redundante de todos los comandos de las cuatro escenas. El análisis,
los predicados y los bytes previos conservan el algoritmo de investigación; la
reproducción coteja los 112 registros con el contrato histórico.

No se incluyen ROM, BIOS, bytes expandidos de BIOS, estados de emulador, imágenes
de disco, archivos comprimidos, ejecutables, objetos, ELF ni desensamblados
completos. Los JSON de estados v7 son extractos textuales ya existentes, útiles
para investigar geometría y tareas. No prueban código v8.

## 2. Entrada verificada y opciones originales

La entrada es **World Cup**, `intake_r02/recovered/epr20819.24`, de 1.048.576 bytes,
SHA-256
`01fffeb510af9b3d37ff0c702f91f12562096a091a81e8afe1cef30f5dec7f2c`.
Las direcciones de programa citadas usan `0x06000000 + offset EPR`; los límites
superiores de los rangos de memoria son exclusivos. Los contratos guardan los
bytes previos y rechazan otra revisión. La auditoría original de opciones
registra 68 comprobaciones: 65 sobre EPR y tres sobre un `PROGRAM.BIN` preparado
de v7, cuya identidad queda en el propio recibo. Una reproducción sólo con EPR
realiza las primeras 65. Véase el
[script de opciones](options/audit_game_options.py).

Los ocho bytes de configuración están en `0x06003e9e..0x06003ea6`, dentro de la
ventana privada ST-V. Los valores guardados son índices, con esta interpretación:

| Índice | Significado | Índices y valores | Destino derivado por el juego |
| --- | --- | --- | --- |
| 0 | Difficulty | 0 Easy; 1 Normal; 2 Hard; 3 Very Hard | byte `0x06076520` |
| 1 | Play Time | 0: 60; 1: 90; 2: 120; 3: 150 segundos nominales | palabra `0x06076522` |
| 2 | Extend Time for Person | 0: 0; 1: 30; 2: 60; 3: 90 segundos nominales | palabra `0x06076524` |
| 3 | Time Count | 0: 54; 1: 60; 2: 66 actualizaciones por unidad de reloj | palabra `0x06076526` |
| 4 | Extra Time / V-Goal | 0 Off; 1: 30; 2: 60 segundos nominales | palabra `0x06076528` |
| 5 | Penalty Shootout | 0 Off; 1 Sudden Death; 2 5 Kick & SD | byte `0x0607652a` |
| 6 | Variante del título | 0 World Cup en este perfil | byte `0x0607652b` |
| 7 | Reservado | 0 en este perfil | no consumido por `0x0600506a` |

El menú propio expone los índices 0, 1, 4 y 5. Los índices 2 y 3 conservan el
valor cargado; **Default** restaura los ocho bytes a
`01 01 01 01 01 01 00 00`. El tiempo adicional por persona se suma al periodo
ordinario cuando el campo de jugadores vale 3. Time Count determina el
subcontador del reloj; no es una segunda duración de partido. La configuración
de V-Goal controla el periodo extra y sus condiciones originales. Estas
relaciones están comprobadas en los consumidores del juego, no deducidas sólo
de las etiquetas del menú de servicio.
[Evidencia: contrato de opciones](options/game_options_contract.json).

La rutina principal `0x0600506a` copia y deriva los valores mediante el servicio
`0x634`, ya relocalizado a `0x06003d34`. Tras un guardado correcto, la UI publica
los ocho bytes y llama a esa rutina. Al arrancar, el modo 0 publica la
configuración antes de la llamada normal que ya hace el programa; no la adelanta
sobre BSS todavía en inicialización. El menú de servicio original procede del
overlay EPR `0x0e0000`, enlazado también en `0x06004000`: cargarlo sobre el juego
principal lo reemplazaría. La UI de consola utiliza el programa principal y su
fuente, sin invocar ese overlay ni su escritura ST-V `0x630`.
[Evidencia: flujo implementado](flow/IMPLEMENTATION_VERIFICATION.md).

## 3. Inicio sin monedas y conservación del ABI

`TWC_CONSOLE_MODE` vale 0 por defecto. Con valor 1, P1 y P2 publican estado 2 de
elegibilidad en los offsets privados `0x143` y `0x147`; créditos y resto siguen
valiendo cero. El polling no autoriza una partida. La operación de inicio se
registra cuando el caller real de `0x664` la solicita después de **New Game**.
Se conserva la contabilidad de inicios, continuaciones y reinicio de tiempos de
esa operación aceptada. Abrir el menú o cancelarlo no consume un inicio.
[Contrato de entrada](input_policy/input_policy_contract.json).

El botón L de ambos mandos no genera una moneda. También se suprimen los dos bits
lógicos de moneda, por lo que una entrada sintética directa no evita la
política. El tick de créditos valida y reconoce la secuencia de polling, pero
no crea colas, eventos, pulsos, repeticiones, créditos ni marcas de contabilidad
por monedas. Los perfiles inválidos, colas inconsistentes y errores SCSP siguen
produciendo errores. Un contador de créditos no nulo en modo consola se rechaza;
no se corrige silenciosamente ni se rellena con créditos ficticios.
[Informe y pruebas](input_policy/INPUT_POLICY_REVIEW.md).

La estructura `TwcNativeInputState` conserva 88 bytes, el pad 32 y el frame del
puente 48. La semántica firmada de jugador `-1` también se conserva: retorna 0 si
el byte privado `0x13f` no vale 2, y `BAD_PLAYER` si vale 2. Los objetos SH-2 sin
flag y con `TWC_CONSOLE_MODE=0` resultaron idénticos byte a byte a sus objetos
previos congelados, bajo el mismo compilador y opciones.
[Mediciones](input_policy/sh2_results.json).

## 4. Guardado: paquete, propiedad del archivo y fallos

`TwcConsolePreferences` ocupa 10 bytes en RAM. El formato de disco es explícito
y ocupa 20 bytes; no se vuelca una estructura C. El vector por defecto completo
es `5457434f0108000001010101010100004cd45fcd`.

| Bytes | Contenido |
| --- | --- |
| 0..3 | ASCII `TWCO` |
| 4 | Versión 1 |
| 5 | Número de bytes de configuración: 8 |
| 6..7 | X e Y, enteros de 8 bits con signo, de −16 a +16 |
| 8..15 | Los ocho índices de configuración |
| 16..19 | FNV-1a de 32 bits, big-endian, calculado sobre bytes 0..15 |

El hash utiliza base 2.166.136.261 y multiplicador 16.777.619. Los límites
exclusivos de los ocho índices son `[4, 4, 4, 3, 3, 3, 1, 1]`. El decodificador
exige tamaño exacto, cabecera, versión, cuenta, hash y rangos. Un fallo deja el
destino intacto. La prueba de formato recorre los 256 valores posibles de cada
byte de configuración y de cada eje, además de tamaños y cabeceras erróneos.
[Contrato](storage/storage_contract.json),
[recibo de host final](storage/host_results.json).

La API ofrece `load(preferences)` y `save(preferences)`: 0 es éxito, 1 indica
archivo ausente al cargar y los negativos son fallos explícitos. El módulo no
toca los contadores de la UI. La UI conserva valores por defecto ante un fallo
de carga y sólo publica opciones y registra un guardado tras `save()==0`.

El único destino es dispositivo 0, archivo ASCII de 11 caracteres
`TWC98OPTION`, con terminador en el campo de 12 bytes. `BUP_Dir` busca por
prefijo; el adaptador exige una sola coincidencia, nombre completo exacto y
tamaño 20 **antes de llamar a Read**, cuya API no recibe una capacidad de destino.
Un archivo existente sólo se sobrescribe si contiene un paquete válido propio.
Un paquete corrupto o incompatible con el mismo nombre bloquea la escritura.
La recuperación de ese caso requiere retirar ese archivo mediante el gestor
de memoria de Saturn; **Default** no elude la comprobación de propiedad.
[Implementación de guardado](storage/STORAGE_REVIEW.md),
[API Sega BUP](https://docs.exodusemulator.com/Archives/SSDDV25/segahtml/prgg/sysg/bkup/hon/p02_11.htm).

El módulo no llama a Format ni Delete. Para declarar un guardado correcto exige
Write, Verify de BIOS, una nueva consulta de directorio, Read y comparación de
los 20 bytes. Se comprueba capacidad para crear un archivo; una sustitución del
archivo propio existente permite que la BIOS determine si puede completarla.
La fecha de un archivo nuevo se inicializa a 0; una sustitución conserva sus
metadatos. Esta verificación prueba la transacción actual, no sustituye la
prueba posterior de persistencia tras apagar y arrancar.
[Contrato de almacenamiento](storage/storage_contract.json).

## 5. Corrección confirmada: tabla BUP en WORK

La nota técnica Sega STN-52 exige 16.384 bytes para LIB y **8.312 bytes para
WORK**, alineados, frente a los 8.192 de ejemplos anteriores. La reserva elegida
es la siguiente:

| Región | Rango | Tamaño y función |
| --- | --- | --- |
| Módulo UI temporal | `0x00200000..0x00210000` | hasta 65.536 bytes, incluidos datos y BSS |
| LIB | `0x00210000..0x00214000` | 16.384 bytes de biblioteca BIOS expandida |
| WORK | `0x00214000..0x00216078` | 8.312 bytes de trabajo BIOS |
| Fin reservado | `0x00216100` | incluye redondeo de la reserva |

[Fuente: STN-52](https://docs.exodusemulator.com/Archives/SSDDV25/segahtml/info/hon/stn52.htm).

La BIOS suministrada tiene SHA-256
`96e106f740ab448cf89f0dd49dfbac7fe5391cb6bd6e14ad5e3061c13330266f`.
Su inicializador está en `0x0007d600` y los datos comprimidos en `0x0007d660`.
El [script de auditoría](storage/audit_bup_table.py) expande sólo los primeros
336 bytes en memoria para examinar instrucciones y literales; no emite una
BIOS ni un archivo de código expandido.

La llamada del wrapper entrega WORK en R4. En LIB+`0x14`, `de41` carga en R14 el
literal `0x06000354`; en LIB+`0x18`, `2e42` guarda R4 en ese vector. Así queda
probado que `*(u32*)0x06000354` apunta al comienzo de WORK. La tabla ocupa sus
primeros 44 bytes y la tabla de acceso a bloques comienza en WORK+120. El recibo
contiene seis comprobaciones positivas y las cinco entradas utilizadas:

| Función | Offset de tabla | Destino en LIB para esta colocación |
| --- | --- | --- |
| Stat | `0x0c` | `0x00210672` |
| Write | `0x10` | `0x00210a78` |
| Read | `0x14` | `0x0021135a` |
| Dir | `0x1c` | `0x002118b4` |
| Verify | `0x20` | `0x00211acc` |

[Evidencia exacta](storage/bup_table_audit.json).

La primera guarda exigía erróneamente que la tabla estuviera en LIB. La prueba
con tabla válida en WORK falló con esa versión, y pasó tras exigir la dirección
física exacta `0x00214000`; cada función continúa limitada al rango de código
LIB. Otra prueba rechaza alias SH-2 ajenos al acceso ordinario o cache-through,
antes de llamar al puntero. Se conserva el valor previo del vector BIOS
`0x06000354` en todos los caminos posteriores a Init.
[RED de WORK](storage/storage_work_table_red_result.json),
[GREEN de WORK](storage/storage_work_table_green_result.json),
[RED de alias](storage/storage_alias_red_result.json),
[GREEN de alias](storage/storage_alias_green_result.json).

El [recibo independiente del build C](storage/integration_review_build_c.json)
incluye una observación de arranque creada por el integrador. Es una referencia
histórica externa a la ejecución de esta auditoría y no representa el cierre
runtime del último build.

## 6. Protocolo SMPC y RESET

Antes de Init y de la escritura, el adaptador consulta el estado real de RESET
con INTBACK de estado: comando `0x10`, IREG0/1/2 = `01 00 f0`. Espera `SF=0` y
`PDE=0` con el estado de interrupciones del caller; después guarda SR, enmascara,
recomprueba y reintenta si hubo una carrera. La finalización exige `SF=0` y
OREG31 igual al comando. OREG0 bit 6 determina si RESET ya estaba deshabilitado.
Se emite RESDIS `0x1a` antes del trabajo BUP y RESEN `0x19` al terminar sólo si
RESET estaba originalmente habilitado. No se depende de las banderas internas
de Jo Engine ni se aborta un INTBACK de SGL.
[Contrato estático SGL](storage/storage_sgl_contract.json).

Las esperas son acotadas; todos los caminos restauran SR. Si falla la restauración
hardware de RESET, puede quedar deshabilitado y la API devuelve un error. El
modelo de bus prueba la carrera entre primera comprobación y máscara, ambos
estados iniciales de RESET, timeout, respuesta incorrecta, errores de BIOS,
reentrada y fallo durante limpieza. Estas pruebas acreditan el orden del código
y su tratamiento de errores; la latencia de los comandos y la interacción real
con las interrupciones requieren el build ejecutado.
[Pruebas de almacenamiento](storage/host_results.json).

Fuentes Sega: [condiciones de respaldo y RESET](https://www.infochunk.com/saturn/segahtml_en/prgg/sysg/bkup/hon/p01_10.htm),
[emisión de comandos SMPC](https://www.infochunk.com/saturn/segahtml_en/hard/smpc/hon/p02_20.htm)
y [estado INTBACK](https://www.infochunk.com/saturn/segahtml_en/hard/smpc/hon/p02_40.htm).

## 7. Flujo residente, centrado y duración del attract

La UI es temporal y vuelve a código residente antes de iniciar la partida. El
coordinador deja que una escena de demostración termine su limpieza original
antes de cargar el título y abrir el menú. El estado de 64 bytes permanece en
`0x06009480..0x060094c0`. El módulo ocupa una parte del staging ya consumido del
título y sus retornos no pueden apuntar a ella después de que el juego la
reutilice. El inventario identifica 19 llamadas a los antiguos renderizadores
de crédito: tres desaparecen con el poll sustituido y las otras 16 apuntan al
RTS conservado en `0x06008e88`, manteniendo sus delay slots.
[Auditoría de flujo](flow/FLOW_AUDIT.md),
[referencias de créditos](flow/credit_region_refs.json).

La lectura de 31 estados v7 existentes encontró modo 704×448 entrelazado,
recorte físico VDP1 703/447 y origen 352/224. El desplazamiento lógico utiliza
escala 2 en VDP1/NBG y escala 1 en los parámetros RBG. Se deriva de las sombras
originales cada vez, evitando acumulación; se conserva el system clipping físico.
Dos búferes residentes de 32 bytes trasladan las fuentes de la segunda ventana
VDP1. La UI de Options/CRT conserva la capa de texto y la siguiente publicación
original restablece el resto al salir.
[Contrato CRT](crt_attract/crt_runtime_patch_contract.json),
[extracto de 31 estados](crt_attract/display_31_states.json).

La matemática recorre las 1.089 parejas X/Y de −16 a +16 bajo ASan/UBSan. La
implementación contempla el line-scroll horizontal `SCRCTL=0x0202` observado;
no se observó una ventana por línea activa en esos estados. Al desplazar NBG
pueden aparecer celdas adyacentes del mapa en los bordes expuestos. La alineación
visual en selección, campo, HUD y ambas ventanas necesita comprobarse en el
build integrado. Fuentes: [VDP1](https://antime.kapsi.fi/sega/files/ST-013-R3-061694.pdf),
[VDP2](https://antime.kapsi.fi/sega/files/ST-058-R2-060194.pdf)
y [STN-24 sobre rotación](https://docs.exodusemulator.com/Archives/SSDDV25/segahtml/info/hon/stn24.htm).

Los cuatro scripts de attract `0x1f..0x22` contienen 28 carteles cada uno. Se
seleccionaron exclusivamente 112 operandos WAIT `0x3b` dentro de la secuencia
de texto con fade-in, espera, fade-out, negro y descarga del recurso MOJI. Las
esperas antiguas de 10 a 32 periodos pasan a 181 o 184, según el fade; el objetivo
es **180 periodos de brillo completo**, aproximadamente tres segundos a 60 Hz
si el planificador avanza sin bloqueos. Es una duración nominal derivada del
script, no un cronometraje de Saturn. La tabla conserva cada dirección,
operando previo y contexto, sin cambiar el reloj global ni las esperas de replay
o animaciones.
[112 operandos y guardas](crt_attract/attract_text_wait_candidates.json).

## 8. Resultados de pruebas y tamaños

Los recibos incluyen comandos, salidas y códigos de retorno. RED identifica el
comportamiento ausente o incorrecto antes de la implementación; GREEN identifica
la versión que cumple el contrato. Las cifras de objetos no se suman para
deducir el margen de un kernel enlazado, que depende de secciones, alineación y
otras unidades del build.

| Comprobación | Resultado registrado | Evidencia |
| --- | --- | --- |
| Política sin monedas | RED 0/7; GREEN 7/7, 1.276 checks | [RED](input_policy/red_result.json), [host](input_policy/host_results.json) |
| Regresión histórica de entrada | 362 checks | [host](input_policy/host_results.json) |
| Regresión histórica del puente | 128 aserciones | [host](input_policy/host_results.json) |
| Regresión histórica de pad | 12 escenarios | [host](input_policy/host_results.json) |
| Formato de opciones | RED 1/4 con stub; GREEN 4/4, 7.344 checks | [RED](storage/settings_red_result.json), [host final](storage/host_results.json) |
| Guardado | RED 0/11 con stub; GREEN final 11/11, 142 checks | [RED](storage/storage_red_result.json), [host final](storage/host_results.json) |
| Gateway y UI | 12 y 11 escenarios de host, respectivamente | [verificación de implementación](flow/IMPLEMENTATION_VERIFICATION.md) |
| Matemática CRT | 1.089 parejas X/Y, ASan/UBSan PASS | [contrato CRT](crt_attract/crt_contract.json) |
| Inicialización BIOS BUP | 6/6 verificaciones estáticas | [auditoría BUP](storage/bup_table_audit.json) |

| Objeto SH-2 aislado | Texto antes | Texto consola | BSS consola |
| --- | --- | --- | --- |
| `twc_native_input.c` | 1.578 B | 1.220 B | 0 B |
| `twc_pad.c` | 392 B | 372 B | 0 B |
| `console_settings.c` | nuevo | 526 B | 0 B |
| `console_storage.c` | nuevo | 1.265 B | 146 B |

Los dos objetos de entrada reducen 378 bytes bajo `-m2 -mb -Os`. La cota
conservadora de pila de funciones propias del guardado es 88 bytes, compuesta
por save 8 + transaction 48 + decode 32. Excluye la BIOS, la UI llamante y las
interrupciones; no es una cota completa de la pila del título, de 1.024 bytes.
Los informes de flujo conservan los marcos individuales de gateway y UI para
la revisión combinada.
[Objetos de entrada](input_policy/sh2_results.json),
[objetos y pila de almacenamiento](storage/sh2_results.json).

## 9. Reproducción de la evidencia estática

Desde la raíz del repositorio, con las entradas originales suministradas:

```sh
python3 docs/evidence/console_v8_20261129/static/reproduce_static.py \
  --repo . \
  --bios /ruta/local/02-mpr-17933-2-.bin \
  --output-dir /tmp/twc-v8-static-check
```

La receta ejecuta las auditorías copiadas de opciones, flujo y tabla BIOS,
reproduce los candidatos de attract, coteja sus 112 registros y verifica los
siete tramos SGL y diez tramos CRT de EPR. No construye un disco, no modifica
entradas y no ejecuta un emulador. Produce JSON de resultados en el directorio
elegido. El [recibo de esta consolidación](reproduction_results.json) conserva
el resultado realizado sobre las fuentes disponibles. Las pruebas C de host y
sus comandos exactos están en los recibos de cada área; el
[README del módulo](../../../../native_cd_r03/original_boot/console/README.md)
incluye comandos breves para formato y almacenamiento.

## 10. Límites y evidencia que debe aportar la integración

Quedan fuera de esta auditoría la demostración de persistencia tras un arranque
en frío, la navegación y legibilidad observadas del menú, la alineación CRT en
una partida y la duración medida de cada cartel. Tampoco se aporta una prueba
física v8. Esas comprobaciones deben identificar disco, firmware, manifiesto y
fuentes del mismo build; un estado v7 o un guardado en RAM de host no las cubre.

La corrección de WORK está probada sobre la BIOS identificada; no se ha hecho
una matriz de todas las revisiones de BIOS Saturn. La reserva, la tabla y las
funciones se validan antes de usarlas. Los fallos de BIOS/SMPC se propagan y se
muestran como error de guardado o carga, conservando los valores aplicados.

Los scripts de reproducción necesitan EPR y BIOS locales, deliberadamente
excluidos de Git. Los recibos RED históricos conservan el hash del test y los
resultados, pero los ejecutables y objetos de aquellas ejecuciones tampoco se
versionan. Los informes de investigación pueden mencionar dumps auxiliares de
scratch que se han omitido por tamaño; los contratos compactos y scripts
seleccionados contienen las direcciones y bytes necesarios para repetir las
comprobaciones declaradas aquí.
