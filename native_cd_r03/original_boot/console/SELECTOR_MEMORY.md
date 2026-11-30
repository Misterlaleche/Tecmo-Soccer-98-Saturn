# Reserva temporal de equipaciones del selector

## Alcance

La caché toma prestado `002c0000..002f0000` únicamente mientras el selector
original de un jugador está suspendido en una de sus dos esperas conocidas.
No modifica mandos, temporizadores, datos de movimiento, modelos ni importadores.
Guarda tres archivos originales de equipación de 55.668 bytes, con reemplazo
FIFO, y entrega cada acierto al mismo buffer que recibiría la lectura de CD.
El lector debe comprobar el FNV de la copia antes de permitir el importador.

La demostración es estática y corresponde al EPR original cuyo SHA-256 es
`01fffeb510af9b3d37ff0c702f91f12562096a091a81e8afe1cef30f5dec7f2c`.
No constituye una medición de rendimiento ni una validación en Saturn física.
Las evidencias y preimágenes están en
[selector_cache_memory.json](contracts/selector_cache_memory.json); el auditor
[audit_selector_memory.py](audit_selector_memory.py) vuelve a comprobar las
preimágenes, los recursos y sus estructuras internas.

## La tarea 2 también presenta la pantalla VS

La entrada `060085e6` llama a `060521d4`, que prepara el contador del selector y
ejecuta `06051ab8` para P1 o `06051c3e` para P2. Al regresar, la misma tarea
continúa con la presentación de los equipos. Por eso su dirección de entrada
no basta para autorizar la reserva.

La condición de acceso exige simultáneamente:

| Campo original | Dirección | Valor requerido |
|---|---:|---:|
| Escena | `060792a5`, byte | `5` |
| Estado de tarea 2 | `06078058`, word | `0080`, suspendida |
| SP guardado | `0607805c`, long | `060c77a8` |
| Entrada de tarea | `06078060`, long | `060085e6` |
| Límite inferior de su pila | `06078064`, long | `060c7400` |
| PR guardado, leído en dirección fija | `060c77a8`, long | `06051bb8` o `06051d30` |

El estado `0090`, que el scheduler publica al reanudar la tarea, se rechaza:
su marco guardado puede seguir conteniendo el PR de una espera anterior.
El código valida el SP antes de leer la dirección fija; nunca desreferencia
un SP arbitrario. Los PR posteriores a la confirmación y los de la pantalla
VS tampoco pasan. No se deduce compatibilidad del selector simultáneo de dos
jugadores a partir de estos marcos: ese caso conserva la lectura normal.

Las direcciones de las esperas se contrastan con la evidencia histórica
`boot_analysis/input_injection/team_selection_audit.json`, el registro de P2
`boot_analysis/input_injection/RECOVERY_P2_20261129.md` y el verificador
`diagnostics/verify_title_team_confirm.py`. Esos archivos prueban el marco
original, no la ejecución de esta nueva caché.

## Distribución mientras espera el selector

Los intervalos siguientes tienen límite final exclusivo.

| Recurso o uso | Intervalo | Vida útil y evidencia |
|---|---|---|
| `TEXGM.DAT`, 281.216 B | `00200000..00244a80` | Temporal; 333 texturas importadas antes de cargar MOTION. Llamador `060072b8`. |
| `MOTION.DAT`, 547.512 B | `00200000..00285ab8` | Vivo durante la animación del selector. Llamador `060078a4`, puntero global `060764f8`. |
| Kit P1, 55.668 B | `0028c000..00299974` | Buffer original de `060072d6`; tres bancos de paleta y 49 texturas. |
| Kit P2, 55.668 B | `0029a000..002a7974` | Buffer original de `06007310`; misma estructura. |
| `CEL_OUT.DAT`, 82.140 B | `0028c000..002a00dc` | Importado antes de sobrescribir el staging con kits; descriptor en `002a00ac`. |
| `CUP_CEL.DAT`, 25.392 B | `002a8000..002ae330` | 57 texturas importadas; su staging es reemplazado por POL_CUP. |
| `POL_CUP.DAT`, 5.912 B | `002a8000..002a9718` | Modelo vivo; descriptor en `002a9704`, global `06076500`. |
| `MSG_OUT.DAT`, 12.640 B | `002b0000..002b3160` | Punteros absolutos y texto del selector; buffer completo excluido. |
| Copia de repetición | `002bb000..002bbfd0` | 4.048 B; llamadas en `06016bfc..06016c3c`. |
| Marcadores | `002bfa00..002c0000` | Buffers originales de `0603cd04..0603cdbe`. |
| Tres copias de kits | `002c0000..002e8c5c` | Reserva nueva, 167.004 B exactos. |
| Metadatos | `002effc0..002effe0` | 32 B; sólo durante esta reserva. |
| ACCT original | `002f0000..002f6648` | Se conserva; no forma parte de la reserva. |
| Runtime residente | `002f6648..002f7000` | Reserva independiente, auditada en `runtime_memory.json`. |
| CAPA original | `002f7000..002ff000` | Se conserva. |
| Scratch CD/TRANSFER consumido | `002ff000..002ff800` | Se conserva para el lector y el préstamo de pausa. |
| Paletas originales | `002ff800..00300000` | Se conserva; CEL_OUT publica aquí su copia de paletas. |

Los slots son `002c0000..002cd974`, `002cd974..002db2e8` y
`002db2e8..002e8c5c`. La reserva completa mide 196.608 B. Después de los tres
kits quedan 29.604 B, de los cuales sólo 32 B se usan para los metadatos.
El único estado fuera de ella es el indicador residente de 4 B
`twc_kit_cache_active`.

### Punteros indirectos y publicaciones

MOTION contiene una tabla de 178 entradas en `002857f0`, con 79 streams únicos.
Cada stream empieza con un contador de frames y ocupa `2 + contador × 114`
bytes. El auditor comprueba todos sus punteros, tamaños y solapamientos; ningún
stream alcanza la reserva y el máximo termina justo al empezar la tabla.
El consumidor `0600a370` vincula esos streams a actores en RAM alta y
`0600a48e` usa el stride `0x72`.

POL_CUP contiene 138 puntos de 12 B, 132 polígonos de 20 B, 132 atributos de
12 B y un descriptor final de 20 B. Sus tres arrays quedan dentro del archivo;
no retienen punteros hacia el intervalo de caché.

Las equipaciones se cargan cuando `06007e0e` detecta que cambiaron sus IDs.
El original ya evita releer la equipación que sigue cargada. La caché permite
recuperar otras equipaciones recientemente cargadas que aún estén en sus tres
slots; no puede asegurar que cada movimiento sea un acierto. La reasignación
de colores puede solicitar el kit de ambos equipos.

Los importadores originales `06009ce0` y `06009d84` publican paletas en CRAM y
texturas en VDP1, con descriptores en RAM alta. CEL_OUT publica sus tres bloques
gráficos en VDP2 y mantiene la copia de paletas en `002ff800..002fff80`.
Ninguna de estas publicaciones normales tiene como destino la reserva.

El inventario conservador de instrucciones MOV.L con posibles literales en
el intervalo arroja cuatro candidatos, clasificados en el contrato: dos son
constantes numéricas de coordenadas y dos son datos o literales interpretados
como instrucciones. Esta búsqueda apoya el análisis; por sí sola no excluye
direcciones calculadas. Los límites de los buffers, punteros de recursos e
importadores, y la condición exacta de vida son la parte determinante.

## Contrato del lector

`twc_kit_cache_get` debe ejecutarse para **cada lectura de archivo antes de
cualquier escritura en su destino**. Cualquier archivo distinto de los 38
nombres exactos `TEXTM0..18.DAT` y `TEXHM0..18.DAT`, cualquier otro staging o
un estado fuera de la espera autorizada elimina sólo el indicador residente.
Esto cubre `MSG_OUT.DAT`, los cambios de escena y todas las lecturas cuyo
destino pueda sobrescribir la reserva. `twc_fs_init` también debe reiniciarlo.
Esas invalidaciones nunca leen ni escriben los metadatos prestados.

Para un kit sólo se admiten las bases originales `0028c000` y `0029a000`, ambas
alineadas. El tamaño efectivo es 55.668 B. La capacidad que calcula el kernel
llega hasta `002f6648` y por tanto atraviesa el intervalo de caché: **capacidad
no equivale a tamaño escrito**. Las pruebas usan esas capacidades reales, no
sólo una capacidad artificial igual al archivo. Un acierto copia exactamente
los 55.668 B y mantiene intactos los canarios del destino.

`put` sólo se llama después de producir y verificar el archivo lógico completo;
un tamaño distinto de 55.668 B invalida la propiedad. El FNV almacenado es el
de esa salida verificada. Un acierto devuelve ese FNV anterior, y el lector
calcula de nuevo el FNV del destino; no se acepta como referencia un hash
recién calculado a partir de la propia copia de caché. La prueba de corrupción
altera un byte almacenado y comprueba que esa comparación falla.

Cada línea de metadatos ocupa 8 B: FNV de 32 bits en `+0` y clave de 32 bits
en `+4`. El indicador residente combina propiedad y cursor FIFO: cero significa
inactivo; los valores 1–3 indican el próximo slot más uno.
Los contadores de aciertos y fallos están en `002effd8` y `002effdc`; tienen
sentido únicamente mientras `twc_kit_cache_active` sea distinto de cero.
La primera entrada válida tras una invalidación pone a cero los 32 B de
metadatos antes de publicar la nueva propiedad; no reutiliza claves antiguas.

## Destinos adicionales comprobados para el codec

La descompresión mediante escrituras byte a byte es compatible con estos
destinos RAM. El importador posterior mantiene las escrituras particulares
que requiere cada chip de vídeo. Los tamaños y hashes individuales están en
`codec_ram_targets` del contrato.

| Archivos | Destino | Capacidad del llamador | Llamada original al lector |
|---|---:|---:|---:|
| `FIELD6.DAT`, 189.892 B | `00200000` | `40000` | `06006f2a` |
| `SORA0..4.DAT`, 27.108–40.996 B | `00220000` | `b000` | `06007128` |
| `TEXSTDM1.DAT`, 52.000 B | `00267800` | `18000` | `06007258` |
| `STDM1.DAT`, 3.328 B | **`060bc000`, RAM alta** | `2000` | `06007286` |
| `CEL_VIEW.DAT`, 56.924 B | `0028c000` | `18000` | `06007904` |
| `CEL_VS.DAT` | `0028c000` | `18000` | `0605291e` |
| `TEXGK0..2.DAT`, 30.044 B cada uno | `002a8000` | `8000` | `06007640` |
| `BG_TM00..18.BIN`, 6.036–9.908 B | `0028c000` | `20000` | `060076ca` |

Los seis llamadores del constructor BG_TM (`06006db6`, `06006dc4`,
`060528fc`, `0605290c`, `06052ad2` y `06052ae2`) transmiten `0028c000` como
R5. El constructor conserva ese registro y lo entrega al lector. TEXGK tiene
un llamador original (`060073de`) que transmite `002a8000`.

## Límites y verificación

Existe una excepción destructiva original: el rechazo RTC de
`06036bd4..06036bea` borra toda la RAM baja y después toda la RAM alta.
Es una terminación fatal del programa original, no un escritor ordinario del
selector. Esta caché no intenta sobrevivirla ni modifica esa protección.

No debe añadirse un escritor o DMA que eluda el contrato del lector sin
volver a comprobar la propiedad. Tampoco se extiende esta conclusión a otras
escenas por el hecho de no encontrar punteros literales.

Verificación reproducible desde la raíz del repositorio:

```sh
python3 -m unittest native_cd_r03/original_boot/tests/test_kit_cache.py -v
python3 -m unittest native_cd_r03/original_boot/tests/test_selector_cache_memory.py -v
python3 native_cd_r03/original_boot/console/audit_selector_memory.py --output /tmp/selector-memory.json
```

Las pruebas C usan el módulo real, buffers con canarios, las capacidades
nativas de P1/P2, todos los nombres permitidos, los límites de los slots,
reemplazo FIFO, invalidación, referencias SP rechazadas y un consumidor FNV
independiente. Las pruebas del auditor rechazan cambios de vida/reserva,
punteros MOTION y POL_CUP fuera de rango y descriptores que exceden el kit.
