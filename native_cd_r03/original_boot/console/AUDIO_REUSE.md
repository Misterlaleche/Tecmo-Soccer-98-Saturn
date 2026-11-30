# Reutilización acotada de SE_06

## Resultado y alcance

La recarga de `SE_06.BIN` al entrar en VIEW puede evitar el CD si el banco
actual de muestras supera una comprobación completa de contenido. Esta es
una integración opcional mediante `--console-audio-reuse`, que requiere
`--console-kit-cache`. Las pruebas de host ejecutan el helper de producción
con los bytes originales. Las mediciones de ejecución se registran por
separado contra cada BIN congelada; la auditoría estática no las sustituye.

Se conservan `SG_DRV.DAT`, el reinicio original de sonido, todos sus comandos
y esperas DMA, y la lectura posterior de `SE_06.SEQ`. No se reserva otra copia
del banco ni se añade metadata persistente. Las preimágenes y los límites se
recogen en [audio_reuse.json](contracts/audio_reuse.json); el auditor es
[audit_audio_reuse.py](audit_audio_reuse.py).

## El solapamiento de dos bytes

La rutina `06009884` selecciona el perfil6 y usa `R13=0x6623a` como tamaño
del banco nativo. El archivo del catálogo mide `0x6623c`: tiene dos bytes
físicos más. `06009990` llama al lector con destino `25a0b000` y retorna a
`06009994`. La llamada siguiente suma el tamaño **nativo** a la base para
cargar la secuencia.

| Intervalo | Bytes | Contenido |
|---|---:|---|
| `25a0b000..25a7123a` | 418.362 | Prefijo completo del banco nativo |
| `25a7123a..25a7123c` | 2 | Final físico de BIN: `ff37` |
| `25a7123a..25a714ea` | 688 | SEQ; comienza con `0008` y pisa esos dos bytes |

Por ello, el FNV completo del banco residente después de cargar SEQ es
`fe0f5c8b`, y no el FNV del archivo BIN, `78ab7ea1`. Un intento que exigiera
este último sobre todo el intervalo residente nunca acertaría en ese estado.
El prefijo de418.362 bytes tiene FNV `49bf93fb` y no incluye el solapamiento.

## Propiedad del reinicio de sonido

Los callers originales `06008414` (selector) y `06008708` (VIEW) invocan
`06009884` con perfil6. Primero leen el driver de23.920 bytes en `0028c000`,
y `0605d450` lo instala y reinicia la CPU de sonido. El código SH2 protegido
por diez preimágenes realiza estas escrituras de RAM:

| Intervalo | Operación |
|---|---|
| `25a00000..25a05d70` | Copia de SG_DRV |
| `25a05d70..25a0b000` | Limpieza después del driver |
| `25a0a000..25a0a012` | Mapa de18 bytes para el perfil |
| `25a004e0..25a00741` | Envolvente de los comandos y canales inicializados; no es un relleno completo |
| `25a78000..25a80000` | Limpieza del buffer superior de32KB |

Ninguna cruza el prefijo del banco de muestras. El mapa del perfil contiene
base `0000b000`, tamaño `0006623a`, dirección de secuencia `1007123a`, tamaño
`000002b0` y terminador `ffff`. Los comandos SNDOFF/SNDON originales se
mantienen. Los consumidores DMA y sus esperas también se mantienen.

Esto acota las escrituras del reinicio SH2; **no demuestra la inmutabilidad
de todo el programa68000 ni de cada escritura DSP**. La propuesta no usa
esa suposición: vuelve a calcular el FNV del prefijo actual en cada intento.
El driver tiene datos de trabajo mutables y no se reutiliza por una bandera
de «ya cargado».

## Criterio y operación

El helper enlazado está en [audio_reuse.c](audio_reuse.c). Recibe el
registro real de petición después del lookup y del control de capacidad;
se llama sólo para archivos raw sin otro acierto de caché. La búsqueda
de kits anterior mantiene su invalidación para toda lectura no-kit.
El helper exige todos estos valores:

- Nombre exacto `SE_06.BIN`, con terminador y sin sufijos ni cambio de caja.
- Lectura ordinaria `kind=1`, caller `06009994`, destino `25a0b000` y tamaño
  físico418.364.
- Word32 en destino+`0x0c` igual a `008e00b2`.
- FNV del prefijo completo418.362 igual a `49bf93fb`.

La huella corta permite rechazar frío u otro banco antes de recorrer cientos
deKB. No sustituye al FNV. El primer word no sería suficiente: SE06 y SE07
comparten `001c002e`.

| Archivo | Word32 en `+0x0c` |
|---|---|
| SE_00.BIN | `011a015e` |
| SE_03.BIN | `00000000` |
| SE_04.BIN | `008800ac` |
| SE_05.BIN | `01b001d4` |
| SE_06.BIN | `008e00b2` |
| SE_07.BIN | `008e0112` |

Si cualquier condición falla, el helper no escribe RAM y el lector debe
seguir su ruta CD habitual. Si todas coinciden, repone únicamente el
halfword `ff37` en `25a7123a`. Después, el FNV completo común del lector debe
seguir comprobando `78ab7ea1`, y la lectura normal de SEQ vuelve a escribir
sus688 bytes. Las rutas de error y la compensación RTC común deben
conservarse. Un acierto puede contabilizar un archivo lógico satisfecho;
no debe inventar comandos, sectores ni bytes de FIFO físicos.

## Evidencia ya existente y pruebas

Se inspeccionaron en sólo lectura los MCA y las trazas J `j_select` y
`j_confirm`, cotejando también las tres entradas raw del manifiesto congelado
`build_j`. En ambos estados, cada uno de los418.362 bytes iniciales coincide
con el recurso original. Sólo difieren los dos bytes de solapamiento,
`ff37→0008`; SEQ coincide por completo. En cambio, el driver residente tiene
377 y340 bytes distintos respectivamente, coherente con datos de trabajo
mutables.

| Captura J | Secuencia BIN | Bracket inicial, frames | Bracket de finalización | Duración acotada |
|---|---:|---|---|---|
| j_select | 11 | 1359..1359 | 1523..1524 | 164..165 frames |
| j_confirm | 33 | 2657..2657 | 2820..2821 | 163..164 frames |

Son observaciones asíncronas del contador nativo; no tiempos de reloj del
host ni instrumentación exacta de la llamada. La propuesta no se ejecutó
en esas capturas. El informe reproducible de sus hashes y diferencias está
en `recovery_analysis/selector_ram/audio_reuse_state_evidence.json`, generado
por `analyze_audio_states.py --repo ... --work ... --output ...`.

`tests/test_audio_reuse.py` pasa cinco grupos tras observar el rojo inicial.
Su ejecutable C recorre21 casos de acierto y rechazo con el archivo real:
incluye canarios, nombre/caller/destino/tamaño incorrectos, todas las huellas
de otros bancos, corrupción fuera de la huella y reconstrucción exacta del
halfword final. Los tests estáticos rechazan cambiar el reinicio, el recurso,
la palabra final o una envolvente que invadiera el banco. Esto no sustituye
una captura nueva con el helper integrado ni una prueba de audio audible.

## Integración y espacio

El acierto marca `record.lba=0` y devuelve `78ab7ea1` al lector. El lector
conserva la comprobación FNV completa, la contabilización lógica, el
tratamiento de errores y la salida RTC; no llama al lector físico del banco.
El lookup ISO sigue realizándose, y SG_DRV/SEQ conservan sus lecturas.

El código vive en el runtime instalado antes del arranque original. Para
no superar el pequeño margen del kernel, este perfil materializa `fnv`
y la sitúa en ese mismo runtime. Las dos llamadas de boot siguen a la
copia completa del runtime desde el carrier de PROGRAM; la tercera
pertenece al lector posterior. No se añade BSS de audio ni buffer de muestras.
