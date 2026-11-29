# Modo consola v8: menú, opciones, centrado y guardado

Este módulo añade la interfaz **New Game / Options** al programa World Cup '98,
elimina el uso de monedas y conserva ocho bytes de opciones más el centrado de
imagen en la memoria interna de Saturn. Su activación es explícita mediante
`--console-mode`; el perfil histórico mantiene `TWC_CONSOLE_MODE=0` por defecto.

Este README describe el contrato de implementación. Las pruebas estáticas y de
host están en
[STATIC_AUDIT.md](../../../docs/evidence/console_v8_20261129/static/STATIC_AUDIT.md).
El informe de integración de la entrega determina qué comportamiento se ha
observado en el disco combinado, el emulador y Saturn físico.

## Uso del menú

El aviso de Tecmo pasa a **PRESS START**. El título conserva su aviso de Start;
al pulsarlo, el menú muestra **New Game** y **Options**. La primera pulsación
abre el menú y debe soltarse antes de aceptar una opción. **New Game** solicita
la operación real de inicio sin créditos; abrir el menú o volver al título no
la solicita. Si Start se pulsa durante la demostración, la escena termina su
limpieza original antes de volver al título y abrir el menú.

| Pantalla | Cruceta | A / Start | B |
| --- | --- | --- | --- |
| New Game / Options | Arriba/abajo selecciona | Abre la opción | Vuelve al aviso del título |
| Options | Arriba/abajo cambia de fila; izquierda/derecha cambia el valor | Avanza un valor o ejecuta la fila | Descarta el borrador y restaura el centrado aplicado |
| CRT Adjust | Mueve horizontal y verticalmente | Acepta el centrado en el borrador de Options | Restaura el centrado existente al entrar en CRT Adjust |

**Default** carga los valores por defecto en el borrador, incluido X=0/Y=0.
**Save & Exit** escribe y verifica el archivo; sólo tras el éxito aplica los
valores al juego y vuelve al menú. Si hay error, permanece en Options y muestra
un mensaje y código. Aceptar CRT Adjust por sí solo no escribe el archivo.

L carece de función de moneda en ambos mandos. El estado lógico conserva cero
créditos y el juego puede aceptar P1/P2 a través de la operación de inicio. La
UI recibe la máscara de jugadores que abrió el menú; el gateway comprueba la
máscara devuelta y la respuesta de cada operación de inicio antes de publicar
la selección de jugadores.

## Opciones y aplicación al juego original

| Fila visible | Byte `config[]` | Valores | Por defecto |
| --- | --- | --- | --- |
| Difficulty | 0 | Easy / Normal / Hard / Very Hard | Normal |
| Play Time | 1 | 60 / 90 / 120 / 150 sec | 90 sec |
| Extra Time / V-Goal | 4 | Off / 30 / 60 sec | 30 sec |
| Penalty Shootout | 5 | Off / Sudden Death / 5 Kick & SD | Sudden Death |
| CRT Adjust | X, Y | −16 a +16 en cada eje | 0, 0 |

Los valores completos por defecto son `01 01 01 01 01 01 00 00`. Los bytes 2 y
3 conservan **Extend Time for Person** y **Time Count**, aunque no aparezcan
como filas. El byte 2 admite 0/30/60/90 segundos nominales y su valor por defecto
añade 30 al periodo ordinario de dos jugadores. El byte 3 admite 54/60/66
actualizaciones por unidad del reloj y usa 60 por defecto. Los bytes 6 y 7 deben
ser cero en el perfil World Cup. Las etiquetas temporales corresponden al reloj
original y no son una garantía de tiempo de pared durante una carga bloqueante.

El estado residente y la ventana privada reciben los mismos ocho índices; la
ventana está en `0x06003e9e..0x06003ea6`. La rutina original `0x0600506a` convierte
esos índices en variables usadas por la partida. En el arranque, el módulo sólo
publica valores y deja la conversión a la llamada normal del programa. En
**Save & Exit**, publica y llama a `0x0600506a` después de verificar la escritura.

El overlay de servicio arcade se enlaza en la misma dirección que el programa
principal. Por ello se usa una UI propia con la fuente original y sus funciones
de impresión, limpieza y sincronización. El contrato y los consumidores exactos
de cada opción se documentan en
[game_options_contract.json](../../../docs/evidence/console_v8_20261129/static/options/game_options_contract.json).

## División de responsabilidades

| Archivo | Responsabilidad |
| --- | --- |
| `console_gateway.c` | Arranque, apertura desde título/attract, autorización de New Game y retorno al juego |
| `console_ui.c` | Menú, borrador de opciones, navegación, previsualización y mensajes |
| `console_settings.c` | Defaults, validación y codificación independiente del hardware |
| `console_storage.c` | BIOS BUP interna, protocolo SMPC y verificación del archivo |
| `console_crt.c`, `console_crt_hook.s` | Publicación de desplazamientos VDP1/VDP2 desde sombras originales |
| `crt_math.c`, `test_crt_math.c` | Modelo matemático y verificación de las coordenadas |
| `overlay_entry.c`, `overlay.ld`, `build_overlay.py` | Entrada, BSS, límites e identidad del módulo temporal |
| `kernel_console.ld` | Colocación residente y límites de memoria |
| `prepare_console.py`, `contracts/` | Parches con identificación de EPR, bytes previos y contratos |

`input/twc_native_input.c` y `input/twc_pad.c` aplican la política sin monedas
bajo el mismo flag. Conservan estructuras de 88 y 32 bytes, respectivamente.
La lógica de polling no genera inicios; la solicitud real de slot `0x664` sigue
siendo el punto de aceptación y contabilidad de la partida.

## Memoria y vida del módulo

Todos los extremos superiores son exclusivos. Las fronteras del kernel y de
la ventana privada ST-V se mantienen.

| Rango | Uso |
| --- | --- |
| `0x06000d00..0x06003d00` | Kernel residente, sus datos y estado |
| `0x06003d00..0x06004000` | Ventana privada ST-V |
| `0x06008a9e..0x06008ba0` | Región auxiliar auditada del antiguo poll; incluye literales reubicados |
| `0x06008e88..0x060094cc` | Antigua región de renderizadores de crédito, ahora gateway/CRT/estado |
| `0x06009480..0x060094c0` | `TwcConsoleState`, 64 bytes |
| `0x00200000..0x00210000` | Módulo temporal, incluidos datos y BSS |
| `0x00210000..0x00214000` | Biblioteca BIOS BUP, 16.384 bytes |
| `0x00214000..0x00216078` | WORK BUP, 8.312 bytes según STN-52 |
| `0x00216100` | Fin reservado para biblioteca y trabajo BUP |

El título ya ha importado sus recursos y completado el DMA antes de reutilizar
su staging para la UI. El gateway y las rutas de retorno permanecen en HWRAM.
El juego puede reutilizar LWRAM después de que la UI retorne. La entrada del
módulo borra su BSS en cada carga; el estado de 64 bytes tiene vida residente y
se inicializa explícitamente durante el arranque.

Los scripts de enlace rechazan cambios de entrada, desbordamiento de las
regiones, solapamiento con el estado y tamaños incorrectos de los dos búferes
CRT de 32 bytes. Los márgenes finales dependen del ELF de cada compilación y
deben tomarse de su mapa y manifiesto.

### Cabecera y llamada del módulo

`console_overlay.bin` empieza con cuatro palabras big-endian:

| Offset | Contenido |
| --- | --- |
| 0 | Magic `0x54434f38` |
| 4 | ABI 1 |
| 8 | Tamaño inicializado exacto del binario |
| 12 | Entrada fija `0x00200010` |

El build calcula el tamaño y FNV del módulo enlazado. El caller residente valida
la capacidad antes de cargarlo, su identidad completa y la entrada antes de
invocarlo. `twc_console_overlay(mode, players)` usa:

- `mode=0`: carga opciones o defaults durante la inicialización nativa de
  archivos. No dibuja ni ejecuta por adelantado la conversión original.
- `mode=1`: ejecuta la UI del título. Devuelve 0 al volver o máscara de jugadores
  1..3 al elegir New Game. El gateway valida el retorno antes de continuar.

### ABI del estado residente

`twc_console.h` fija `magic=0x54434338`, `version=1` y tamaño 64. Los enteros son
de 32 bits en el ABI SH-2; los campos de estado se leen desde el manifiesto del
mismo build. La estructura no es el formato del archivo guardado.

| Offset | Campo | Significado |
| --- | --- | --- |
| 0 | `magic`, u32 | Identidad del estado |
| 4 | `config[8]`, u8 | Índices aplicados |
| 12, 13 | `x`, `y`, s8 | Centrado actual; admite preview en Options/CRT |
| 14 | `screen`, u8 | 0 juego, 1 menú, 2 opciones, 3 CRT |
| 15 | `requested_players`, u8 | Máscara P1/P2 |
| 16 | `auto_open`, u32 | Solicitud de menú al volver del attract |
| 20 | `module_loads`, u32 | Cargas del módulo |
| 24 | `menu_opens`, u32 | Entradas al menú |
| 28 | `new_games`, u32 | Máscaras de inicio aceptadas completamente |
| 32 | `save_status`, s32 | Último resultado de escritura |
| 36 | `save_writes`, u32 | Escrituras que terminaron con éxito |
| 40 | `load_status`, s32 | Resultado de carga inicial |
| 44 | `last_action`, u32 | 1 boot; 2 Start en attract; 3 abrir; 4 volver; 5 New Game; 6 retorno de partida |
| 48 | `version`, u32 | ABI 1 |
| 52 | `scene_returns`, u32 | Retornos del controlador original de partida |
| 56 | `crt_applies`, u32 | Publicaciones CRT |
| 60 | `reserved`, u32 | Reservado |

## Archivo de opciones y API de almacenamiento

Archivo **`TWC98OPTION`**, dispositivo interno 0. Se guarda únicamente al
confirmar Save & Exit. El paquete mide 20 bytes:

| Bytes | Campo |
| --- | --- |
| 0..3 | ASCII `TWCO` |
| 4 | Versión 1 |
| 5 | Cuenta 8 |
| 6..7 | X/Y con signo |
| 8..15 | Ocho índices de configuración |
| 16..19 | FNV-1a32 big-endian de los primeros 16 bytes |

FNV usa base `2166136261` y multiplicador `16777619`. El vector por defecto es
`5457434f0108000001010101010100004cd45fcd`. La validación exige exactamente
20 bytes, cabecera/hash correctos, X/Y en −16..16 e índices menores que
`[4,4,4,3,3,3,1,1]`. `decode()` y `preferences_valid()` devuelven 1 si el dato es
válido y 0 si no. Un fallo de decodificación conserva el destino.

```c
int twc_console_storage_load(TwcConsolePreferences *p);
int twc_console_storage_save(const TwcConsolePreferences *p);
```

Ambas funciones devuelven 0 en éxito. `load()` devuelve 1 cuando falta el archivo;
los demás errores son negativos y una carga fallida deja `*p` intacto. La UI
establece defaults, publica opciones y actualiza contadores. Storage se limita
a la transacción y no escribe `TwcConsoleState`.

`BUP_Dir` realiza búsquedas por prefijo. Se exige coincidencia completa del campo
de nombre, una sola entrada y tamaño 20 antes de `Read`, porque la BIOS no
recibe un tamaño máximo de destino. Para reemplazar un archivo existente debe
ser además un paquete válido de este formato. Un archivo corrupto o incompatible
con ese nombre produce error y se debe retirar desde el gestor de memoria de
Saturn antes de volver a guardar. El adaptador no ofrece Format ni Delete.

La escritura exige éxito de `Write`, `Verify`, nueva consulta de directorio,
lectura y comparación de todos los bytes. El acceso usa el inicializador BIOS
`0x06000358` y la tabla en `0x06000354`. La tabla debe apuntar al comienzo físico
de WORK `0x00214000`; sus entradas deben apuntar a LIB. Se aceptan alias ordinario
y cache-through válidos y se restaura el vector previo al terminar.

La transacción obtiene el estado real de RESET por INTBACK, espera SF/PDE
inactivos, vuelve a comprobarlos bajo máscara de interrupciones y deshabilita
RESET antes de Init/Write. Sólo lo habilita al terminar si estaba habilitado al
entrar. Toda espera es acotada y todo retorno restaura SR. Un fallo de hardware
al restaurar RESET puede dejarlo deshabilitado y se informa como error.

| Código | Significado |
| --- | --- |
| `0` | Éxito |
| `1` | Archivo ausente al cargar |
| `-0x7101` | Argumento inválido |
| `-0x7102` | Paquete inválido |
| `-0x7103` | Puntero, tabla o respuesta de driver inválidos |
| `-0x7104` | Timeout SMPC |
| `-0x7105` | Respuesta SMPC incorrecta |
| `-0x7106` | Directorio incompatible |
| `-0x7107` | Archivo ajeno/incompatible con ese nombre |
| `-0x7108` | Verificación de contenido fallida |
| `-0x7109` | Transacción ya activa |
| `-0x7200 - status` | Error 1..255 devuelto por una función BIOS |

El error BIOS 4 se muestra como falta de espacio. Los códigos visibles se
imprimen en hexadecimal de 32 bits con complemento a dos.

## CRT y textos de demostración

El ajuste utiliza pasos lógicos −16..16. En el modo auditado 704×448 entrelazado,
VDP1 y NBG usan dos unidades de salida por paso; RBG usa su resolución lógica
de 352×224. Cada publicación deriva del estado y de las sombras originales,
evitando sumar desplazamientos sobre desplazamientos anteriores. Options y
CRT muestran la fuente original con el resto del fondo temporalmente oculto.

La cobertura matemática comprende todas las 1.089 parejas X/Y. Los contratos
incluyen el line-scroll horizontal observado y la segunda ventana SGL. Los
bordes NBG expuestos pueden continuar el mapa original; la validación visual
de alineación, recorte y campos entrelazados pertenece a la ejecución integrada.

Los 112 carteles de texto de los cuatro scripts attract conservan sus recursos,
fades y secuencia. Sólo sus esperas clasificadas pasan a un objetivo de 180
periodos de brillo completo, más el presupuesto del fade-in. Es aproximadamente
tres segundos a 60 Hz sin bloqueos del planificador; no modifica el reloj de la
partida ni las esperas de replay. Cada operando se comprueba contra sus bytes
originales y contexto antes de parchear.

## Construcción y pruebas de host

Antes de reconstruir, conservar juntos el disco, manifiestos y estados que se
quieran inspeccionar. El perfil completo, desde la raíz del repositorio, es:

```sh
python3 native_cd_r03/original_boot/build_original.py \
  --retail-handoff --game-adapters --native-input --native-backup \
  --rtc-io-rebase --compact-diagnostics \
  --start-edge-latch --action-edge-latch --timing-full \
  --transient-boot --input-before-intback --console-mode \
  --region-word 0x4000
```

`--console-mode` exige los flags funcionales del perfil completo y añade
`TWC_CONSOLE_MODE=1` a las unidades compiladas. `build_overlay.py` construye
primero el módulo y deriva su cabecera de identidad; `prepare_console.py` aplica
los parches sólo sobre el EPR verificado. Una compilación aislada de input sin
flag mantiene el comportamiento histórico.

Pruebas de formato y almacenamiento, con binarios temporales fuera del árbol:

```sh
cc -std=c99 -O2 -Wall -Wextra -Wshadow -Werror \
  native_cd_r03/original_boot/console/test_console_settings.c \
  native_cd_r03/original_boot/console/console_settings.c \
  -o /tmp/twc-console-settings-test
/tmp/twc-console-settings-test

cc -std=c99 -O2 -Wall -Wextra -Wshadow -Werror \
  -DTWC_CONSOLE_STORAGE_HOST_TEST -DTWC_CONSOLE_STORAGE_WAIT_LIMIT=32 \
  native_cd_r03/original_boot/console/test_console_storage.c \
  native_cd_r03/original_boot/console/console_storage.c \
  native_cd_r03/original_boot/console/console_settings.c \
  -o /tmp/twc-console-storage-test
/tmp/twc-console-storage-test

python3 -m unittest discover -s native_cd_r03/original_boot/tests \
  -p test_console_gateway.py -v
python3 -m unittest discover -s native_cd_r03/original_boot/tests \
  -p test_console_ui.py -v
```

El bus de host sustituye MMIO y llamadas BIOS, manteniendo el código real de
protocolo, propiedad de archivo y tratamiento de errores. Las pruebas de UI
utilizan el códec real y modelan almacenamiento y hardware. Los recibos
[RED/GREEN y SH-2](../../../docs/evidence/console_v8_20261129/static/STATIC_AUDIT.md)
distinguen esas capas de una ejecución real y conservan sus limitaciones.
