# v8: contrato de centrado CRT y duración de carteles

Investigación sobre EPR verificado y estados congelados v7. No se ejecutó
Mednafen ni se modificaron kernel, build o patchers. Por autorización posterior
del coordinador se añadieron únicamente `console/crt_math.{c,h}` y su prueba
host `console/test_crt_math.c` al repositorio.

## Identidad y límites

- Repositorio: `/tmp/tecmo-title-select-worktree`.
- Base v7: `9f5922fdeb747fc736260fb351a4c00cffa9e6dd`.
- EPR: `intake_r02/recovered/epr20819.24`, 1,048,576 bytes.
- SHA256: `01fffeb510af9b3d37ff0c702f91f12562096a091a81e8afe1cef30f5dec7f2c`.
- Offset EPR N -> RAM `0x06000000 + N`; PROGRAM empieza en `0x06004000`.
- No se considera libre un rango por contener ceros. El kernel y la ventana
  privada mantienen las fronteras acordadas. La presente investigación no
  asigna ninguna región residente nueva.

Las preimágenes exactas de diez spans, offsets y hashes están en
`crt_contract.json`. `epr_annotated_disasm.txt` y `epr_disasm_index.json`
contienen la descompilación con literales resueltos para reproducir las búsquedas.

## 1. Carteles del attract: causa concreta y cambio acotado

El intérprete es `0x06017400`; tabla de61 handlers en `0x060174b4`. El opcode
`3b` lee un entero BE16 y llama al planificador `0x06005634`. El planificador
guarda el contador en `TCB+2`; `0x0600546a..76` lo decrementa una vez por
iteración principal. Una espera cero es infinita, no cero frames.

El bucle principal llama `slSynch` en `0x06004178`, ejecuta el scheduler en
`0x0600417c`, y actualiza el fade en la llamada `0x0600418a` -> `0x0603c4dc`
-> `0x0603df20`. Los estados observados tienen intervalo de sincronización
`u8[0x060ffc12] = 1`. Son periodos lógicos sincronizados con VBlank, no bytes
de CD ni milisegundos.180 periodos equivalen nominalmente a unos3 segundos a
60 Hz; los bloqueos pueden prolongar el tiempo real.

El selector del attract de texto está completamente identificado:

| Índice | Inicio RAM | Fin exclusivo RAM | Carteles con espera corta |
|---|---|---|---:|
| 1f (también1b) | 06073c41 | 06073fa3 | 28 |
| 20 | 06073fa3 | 0607433c | 28 |
| 21 | 0607433c | 060746ad | 28 |
| 22 | 060746ad | 06074a3a | 28 |

`0x06006a2c..36` carga `u8[0x060792be] + 0x1f` y llama a `0x060171d6`.
`0x06006b24..2e` incrementa ese contador y lo limita con `AND #3`.
Por tanto, modificar únicamente el primer guion dejaría tres vueltas rápidas.

En cada cartel el patrón es `2c ARG`, preparación, `1b` (iniciar fade-in),
`3b NN NN`, `1c` (fade-out), `1d` (esperar a negro), `2d` (descargar).
Los operandos cortos son10,20,22,23,24,25 o32. No hay `1d` entre fade-in
y la espera; parte de esa pausa transcurre con la imagen todavía oscura.

`2c` llama a `0x06052600`, que utiliza el cargador MOJI `0x060076ce`.
Este genera nombres decimales mediante el conversor BCD `0x0605d3dc` y la
cadena `MOJI` en `0x060650c2`. ARG no es siempre un número directo de fichero:
los grupos1e..25 y26..2d comparten recursos con distintas composiciones, por
lo que el manifiesto conserva el argumento del guion y no inventa nombres.

### Deltas propuestos y verificables

`attract_text_wait_candidates.json` contiene112 entradas con dirección del
operando, offset EPR, offset PROGRAM, bytes previos, sustitución y guard del
patrón completo. `analyze_attract.py` reproduce el manifiesto, valida el SHA
fuente, los cuatro punteros y el final exacto de cada guion.

- Fade4: sustituir la espera por184 (`00b8`).
- Fade1: sustituirla por181 (`00b5`).
- Objetivo:180 periodos a brillo pleno más el presupuesto del fade.

El fade original divide4096 por el argumento y suma ese incremento a partir
de`0x1000` hasta superar`0x1ff0`. Con4 necesita4 actualizaciones; con1,una.
No hace falta cambiar el intérprete ni añadir un opcode, y se conserva la
espera a negro antes de descargar/cargar recursos.

Se dejan intactos los waits de preparación1/2, las pausas de replay, los
opcodes27/28/29 de reproducción/cámara, los holds60/65/90 de copas o efectos,
el guion23 y todos los relojes del partido. El ritmo global no se toca.

## 2. CRT: unidades reales, fuentes y publicación

En31 estados v7, `TVMD=0x81c3`. Las listas VDP1 usan system-clip final
`(703,447)` y origen local`(352,224)`. La salida es704×448 entrelazada,
no el tamaño640×480 de algunas capturas escaladas.

El fondo rotatorio conserva resolución horizontal normal (Sega STN-24).
El código local de Mednafen confirma352 muestras horizontales y un incremento
vertical por línea de campo, sin duplicarlo por el modo entrelazado; los
centros del terreno original concuerdan con352×224. La escala a usar es:

| Elemento | Desplazamiento por unidad guardada X/Y |
|---|---|
| VDP1: origen y user-clip | 2 coordenadas X,2 coordenadas Y |
| VDP2 NBG0/1: scroll y ventanas | 2 dots X,2 líneas Y |
| VDP2 RBG0 A/B | 1 muestra X,1 línea de campo Y |

Rango inicial aconsejado y adoptado por la especificación: -16..+16 pasos
lógicos, equivalente a±32 coordenadas de la salida. Se evita un desfase de
media muestra del terreno y cambios de paridad de la imagen entrelazada.
El par X/Y es un único ajuste: no se calibra cada plano por separado.

### Publicador VDP2 y hook tras DMA

`0x0605e672` salvaR0..R7,PR,GBR,MACH,MACL,SR y establece
`GBR=0x060ffc00`. Publica solo cuando:

```c
u8[0x060ffc13] == 0 && (u8[0x060ffc1b] & 1) == 0
```

El bloque`0x0605e6b2..6dc` configura DMA desde la sombra de registros
`0x060ffcc0` a`0x25f80000`,144 palabras =288 bytes. Si procede, copia
los dos parámetros de rotación. La espera final de DMA está en
`0x0605e6fe..706`; la ruta posterior empieza en`0x0605e708`.

**Hook compatible con v7:** su llamada nativa610 ya está en
`0x0605e74c` (retorno`0x0605e750`), después de ese DMA. El span vivo
`0x0605e748..74f` es`d0776002400b0009`; el literal
`0x0605e928` apunta al slot privado`0x06003d10`. No usar aquí las
direcciones de la llamada610 del EPR original, porque v7 la adelantó.

Es viable llamar a CRT apply desde610 **con el guard de publicación anterior**.
Sin el guard se puede adelantar un fondo desde sombras todavía no publicadas
mientras VDP1 conserva la imagen anterior. El callback intermedio
`0x06009b7c` solo vacía trabajos de paleta, y el despachador posterior de
comandos no cambia esos dos bytes en la ruta analizada. Un hook dedicado
justo tras el DMA puede utilizar el mismo contrato si el coordinador prefiere
evitar depender de610. No se ha insertado ninguno en esta investigación.

La aplicación debe derivar siempre de sombras originales; escribir
`offset += CRT` sobre la sombra cada frame produciría deriva y afectaría
a llamadas SGL posteriores. En los intervalos en que el publicador no corre,
se conserva lo ya publicado. El cambio de ajustes debe llegar en el siguiente
frame publicado.

### Direcciones VDP2 exactas

La sombra sigue la misma distribución que MMIO:
`shadow = 0x060ffcc0 + offset`, `MMIO = 0x25f80000 + offset`.

| Dato | Offset de registro | Sombra |
|---|---|---|
| NBG0 X/Y (pares entero/fracción) | 70/74 | 060ffd30/060ffd34 |
| NBG0 incrementos X/Y | 78/7c | 060ffd38/060ffd3c |
| NBG1 X/Y | 80/84 | 060ffd40/060ffd44 |
| NBG1 incrementos X/Y | 88/8c | 060ffd48/060ffd4c |
| NBG2 X/Y | 90/92 | 060ffd50/060ffd52 |
| NBG3 X/Y | 94/96 | 060ffd54/060ffd56 |
| SCRCTL | 9a | 060ffd5a |
| LSTA0/LSTA1 | a0/a4 | 060ffd60/060ffd64 |
| W0 x0/y0/x1/y1 | c0/c2/c4/c6 | 060ffd80..060ffd86 |
| W1 x0/y0/x1/y1 | c8/ca/cc/ce | 060ffd88..060ffd8e |
| WCTLA/B/C/D | d0/d2/d4/d6 | 060ffd90..060ffd96 |
| LWTA0/LWTA1 | d8/dc | 060ffd98/060ffd9c |

En31 estados: NBG0/1 incrementos=1; NBG0/1 y RBG0 son los planos activos;
SCRCTL=0202; RPRCTL=0; ambas tablas de horizontal line-scroll contienen448
ceros. Las tablas se inicializan a cero en`0x0603cb68..7a`, y el único
setter SCRCTL identificado se llama con2 para ambos NBG en`0x0603cb58..66`.

**No se puede omitir line-scroll por estar a cero en estas capturas:**
`0x0603e7a8/7ae` selecciona las tablas`0x25e5e800` y`0x25e5f000`, y
`0x0603e7b0..ca` puede escribir rangos de filas para efectos gráficos.
Para el modo02 real (horizontal por cada línea), al mover Y hay que rebasar
LSTA hacia atrás. LSTA contiene dirección en PALABRAS: restar
`4 * dyLogical` equivale a restar`8 * dyLogical` bytes. Además se resta
`2*dyLogical` al scroll Y global y`2*dxLogical` al X global (multiplicados
por sus incrementos si no son1). Esto conserva el efecto por fila.

Las funciones puras cubren las fracciones, wrap y tamaño de dato. Si se
añadiera line-scroll vertical o zoom por fila, la estrategia requeriría
compensación específica; no debe reutilizarse ciegamente el caso02.

### RBG0: trasladar también perspectiva y coeficientes

El campo activa`BGON=0x1013`; título/selección tienen`0x1003`. Ignorar RBG0
dejaría el terreno quieto mientras se desplazan los futbolistas.

- Puntero de destino VRAM:`u32[0x060ffe14]`.
- Sombra A:`0x060ffe1c`; sombra B:`0x060ffe84` (stride0x68).
- Destino B:`destinoA + 0x80`.
- Copia original:0x60 bytes por tabla.
- Destinos observados: campo`0x25e3fe00`, título`0x25e3ff00`.

No hardcodear uno de estos destinos ni interpretar RPTA como puntero directo.
Debe usarse el puntero original que el publicador acaba de usar.

Para un desplazamiento lógico`(x,y)`, se transforman **las dos tablas**:

```text
Xst'  = Xst  - x*DX   - y*DXst
Yst'  = Yst  - x*DY   - y*DYst
KAst' = KAst - x*DKAx - y*DKAst
```

Es la sustitución de la coordenada de salida`(H,V)` por`(H-x,V-y)`
en las ecuaciones de muestreo. Conserva A..F, Mx/My, Kx/Ky, centros y la
perspectiva. No basta con modificar Mx/My: esos términos están después de
la expansión por el coeficiente.

Offsets de tabla: Xst00,Yst04,DXst0c,DYst10,DX14,DY18,
KAst54,DKAst58,DKAx5c. Los seis bits bajos de todos estos parámetros se
ignoran. DX/DY y DXst/DYst son valores con signo de13 bits después de
desplazar seis; DKAst/DKAx,20 bits. KAst es unsigned16.10.

Ejemplo capturado: DKAst raw`00040cac` equivale a`00040c80`. Multiplicar
el raw sin enmascarar hace una compensación ligeramente incorrecta. El
helper`twc_crt_transform()` conserva bits ignorados del destino, interpreta
correctamente los incrementos y cambia solo Xst/Yst/KAst.

## 3. VDP1, clipping y bordes

Las31 listas congeladas se recorrieron mediante CMDLINK y tipos de salto hasta
END, no buscando opcodes dentro de texturas. Todas tienen un único origen:

| VRAM | Comando | Dato |
|---|---|---|
| 25c00000 | system-clip 1009 | extremo703,447 |
| 25c00020 | user-clip 1008 | rectángulo |
| 25c00040 | local-coordinate 100a | origen352,224 |

El origen VDP1 se copia antes de arrancar el DMA/lista:

```text
06064342: R6 = 060ffefc
06064346: R7 = 25c00020
0606434a: R1 = u32[R6+0c]  // user-clip start
0606434c: R2 = u32[R6+14]  // user-clip end
06064350: u32[R7+0c] = R1
06064352: u32[R7+14] = R2
06064354: R0 = u32[R6+2c]  // local header
06064356: R1 = u32[R6+38]  // packed center
06064358: u32[R7+20] = R0
0606435a: u32[R7+2c] = R1
```

**Hook recomendado:** traducir los tres pares de coordenadas en esa
publicación. No sumar el par packed con una única suma32bit: si Y cruza cero,
el carry modificaría X. Extraer cada signed16, sumar por separado y volver a
empaquetar. User-clip debe limitarse a la zona física válida; system-clip
permanece en703,447. Trasladar solo el origen no desplaza el recorte.

Fuentes primera ventana: clip inicio`060fff08`, clip fin`060fff10`,
centro`060fff34`. Fuentes segunda ventana: inicio`060fff0c`,
fin`060fff14`,centro`060fff38`.

### Segunda ventana SGL

Aunque no aparece en los31 estados, el publicador puede insertarla. Los
descriptores DMA usan `060fff00` (user-clip) y`060fff2c` (local-coordinate),
mediante literales`06064398` y`060643a0`, en las rutas
`060642b6..c0` y`0606431a..22`.

Para cubrirla sin modificar las sombras originales, una implementación puede
mantener dos copias de32 bytes con esos comandos, trasladar sus campos
CMDXA/YA y CMDXC/YC según corresponda, y redirigir aquellos dos literales
hacia las copias. Deben prepararse **antes del consumo DMA**, en el mismo
paso que el primer origen. La ubicación de esas64 bytes debe decidirla el
coordinador dentro de una región probada; esta investigación no la asigna.
El centro también se inicializa en`06062d1c/1e` y lo reescribe el setter
`06062e4e`, por lo que parchear una sola constante inicial no persiste.

### Ventanas VDP2 y zona expuesta

Trasladar W0/W1 junto con los planos mantiene los recortes originales.
Sus sombras usan coordenadas de salida; se suma2*x,2*y y se conservan
WCTL y la lógica existente. En31 capturas no hay line-window activada;
si apareciera, no bastaría con sus registros X: requeriría trasladar las
coordenadas de cada línea y la dirección de tabla.

No se debe reclamar W1 como libre solo por estar desactivada en esas capturas:
el intérprete gráfico `0603bde8` puede llamar al setter W1 `0605bb90`, y
`0603bd08` puede programar WCTL desde los datos gráficos.

El desplazamiento por scroll puede mostrar la continuación/repetición del
mapa en una franja recién expuesta. Es distinto del desalineado de planos y
debe inspeccionarse en límites±16. Si se requiere una franja necesariamente
negra, hace falta un recorte global adicional compatible con las ventanas
que la escena utilice; no forzar WCTL o robar W1 sin comprobarlo. No se
promete una máscara de borde que aún no esté implementada.

## 4. Pruebas puras ya realizadas y validación pendiente

`crt_math.c` no tiene direcciones de hardware, estado compartido, divisiones
de32/64 bits ni asignación dinámica. El wrapper de target debe publicar con
anchos16/32 legales: el helper BE de RAM no es un escritor de bytes a VRAM.

Prueba host compilada con:

```sh
cc -std=c99 -O2 -Wall -Wextra -Werror -fsanitize=undefined,address \
  crt_math.c test_crt_math.c -o test_crt_math
ASAN_OPTIONS=detect_leaks=0 ./test_crt_math
```

PASS:1089 pares X/Y, ecuaciones de muestreo afines y de coeficientes,
campos ignorados, conservación del resto de tabla, overflow modular,
scroll normal con fracciones, unidades de LSTA, fase representable y
rechazo de fase no representable. LeakSanitizer no puede funcionar bajo
ptrace en este ejecutor; se desactivó solo la detección de fugas. ASan y
UBSan sí ejecutaron las pruebas.

No se ha demostrado todavía la ejecución conjunta del wrapper MMIO con el
render original ni el comportamiento en Saturn física. La integración debe
comprobar misma traslación de HUD, sprites, terreno y efectos por fila; cancel
y reset al centro deben restaurar sin deriva; y debe probarse arranque nuevo
con ajustes guardados, extremos de ambas coordenadas y el ciclo de attract.

## 5. Runtime implementado y compilado para integración v8

Por asignación posterior del coordinador se añadieron `console_crt.c` y
`console_crt_hook.s` en `native_cd_r03/original_boot/console/`. El contrato
reproducible está en `crt_runtime_patch_contract.json`; el coordinador ya
integró sus tres parches. Esta sección sustituye únicamente el estado de
implementación pendiente de las secciones anteriores, no sus límites de
validación.

El publicador VDP1 se intercepta en `06064342..0606435b` y vuelve a
`0606435c`. Se comprueban los 26 bytes originales antes de sustituirlos.
El shim conserva PR, MACH/MACL y los registros que debe dejar intactos;
reproduce el decremento de R4 y los valores originales R6/R7. La ventana
física system-clip permanece intacta. Se desplazan el origen local y el
user-clip de la primera ventana; dos buffers de 32 bytes conservan los
comandos de la segunda, actualizados antes de su consumo por DMA. Los
literales `06064398` y `060643a0` apuntan a estos buffers.

`twc_console_crt_apply()` publica VDP2 después del DMA original y deriva
cada resultado de las sombras originales. No acumula desplazamientos ni
modifica esas sombras. Solo trabaja con magic de estado válido, TVSTAT
VBlank activo, `u8[260ffc13] == 0` y bit0 de `u8[260ffc1b] == 0`. Las
lecturas compartidas usan alias uncached; el SH-2 escribe la caché en
write-through, por lo que los buffers de comandos quedan visibles para el
DMA al terminar el publicador.

La rutina mueve NBG0/1 con sus incrementos de escala, NBG2/3 por su scroll
entero, ambas tablas RBG y sus índices de coeficiente, las dos ventanas
rectangulares, y el origen de las tablas de line-scroll. La fase de estas
últimas corresponde al modo original comprobado `SCRCTL=0202`: componente
horizontal cada línea nativa. La transformación general de fase queda
cubierta por el helper puro, pero el runtime usa el modo específico del
juego para caber en el espacio residente auditado.

El impresor `0603e110` escribe `25e7c000`, mapa NBG0. En `screen >= OPTIONS`
se conserva solo ese plano y se publican las ocho prioridades de sprite a
cero. No se alteran las sombras BGON/prioridad; al volver al menú o al juego,
la siguiente publicación original restaura las capas. El marco de CRT debe
dibujarse en las coordenadas normales del impresor, sin sumar otro offset.

Compilación aislada SH-2 big endian, GCC 8.2.0, `-m2 -mb -Os` y advertencias
como errores: **correcta, sin warnings**. Tamaños de secciones antes de
padding entre ellas:

| Sección | Bytes |
|---|---:|
| clip_pair | 54 |
| rotation_value | 78 |
| twc_console_vdp1_publish | 268 |
| twc_console_crt_apply | 700 |
| twc_crt_vdp1_hook | 60 |
| Buffers mutables de segunda ventana | 64 |
| Total CRT | 1224 |

Los dos helpers suman 132 bytes y pueden ir en el kernel residente; los
otros 1092 bytes van en el espacio de créditos auditado. `crt_math.c` no es
una dependencia runtime y se mantiene para sus pruebas puras. El reparto
final y los asserts de límites pertenecen al enlazador del coordinador.

Se corrigió el campo informativo `synch` de `display_31_states.json` para
leer exactamente el byte `060ffc12`; todos los 31 estados contienen 1. Se
añadieron también los bytes `publish_skip` y `sgl_flags_1b`. Los campos de
VDP2, ventanas y rotación de esa evidencia no cambiaron.

**Pendiente de ejecución, no demostrado por la compilación:** desplazamiento
coherente en los cuatro extremos; restauración al cancelar/recentrar;
restauración tras reinicio con ajustes guardados; ocultación correcta de
fondos en Options/CRT; funcionamiento de la segunda ventana si se usa; y
persistencia del movimiento conjunto al pasar de título a selección,
partido y attract. Las franjas NBG recién expuestas pueden mostrar
continuación del mapa porque sus WCTL originales son cero. No se ha
reservado W1 ni implementado una máscara global que pudiera interferir con
efectos originales. No hay line-window activa en los 31 estados; si se
encuentra una durante validación, habrá que tratar su tabla antes de
considerar ese efecto cubierto.

Este agente no ejecutó Mednafen ni realizó una prueba de Saturn física.
La ejecución integrada queda a cargo del coordinador.

## Fuentes primarias y evidencia local

- Sega VDP2 User's Manual,§2.4,§5.1/5.3,§6.1/6.3:
  https://antime.kapsi.fi/sega/files/ST-058-R2-060194.pdf
- Sega VDP1 User's Manual,§7.3, coordenadas locales y clipping:
  https://antime.kapsi.fi/sega/files/ST-013-R3-061694.pdf
- Sega STN-24, resolución del fondo rotatorio en modo hi-res:
  https://docs.exodusemulator.com/Archives/SSDDV25/segahtml/info/hon/stn24.htm
- Sega VDP2,§8.2, composición y área efectiva de ventanas:
  https://docs.exodusemulator.com/Archives/SSDDV25/segahtml/hard/vdp2/hon/p08_20.htm
- SDK local JoEngine:`jo_engine/vdp2.c`, estructura de tabla de rotación,
  y`jo_engine/jo/sega_saturn.h`, direcciones de registros.
- Fuente local Mednafen:`/tmp/smw_toolchain_build/src/mednafen/src/ss/vdp2.cpp`
  y`vdp2_render.cpp`, lectura de parámetros, RBGPP y line-scroll. Se leyó
  código; no se ejecutó el emulador.
- `display_31_states.json`, `vdp1_31_command_lists.json` y
  `display_state_evidence.json` guardan los datos medidos de estados existentes.

