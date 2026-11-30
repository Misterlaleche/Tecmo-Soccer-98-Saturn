# Tecmo World Cup ’98 v9.2 — un único LOADING inicial

V para CD/MODE y W para SAROO corrigen la publicación incompleta del loader
inicial y retiran por completo el loader añadido al juego nativo. Ambos
perfiles tienen verificaciones propias de identidad, vídeo y controles en
Mednafen. **La estabilidad de la señal física en Saturn/MODE y SAROO sigue
pendiente de comprobar con estas imágenes exactas.**

Esta revisión responde a la regresión comunicada con v9.1 N: primer LOADING
mal representado, otro de aspecto distinto, temblor vertical y ausencia
ocasional de césped. N deja de ser la recomendación vigente. Sus resultados
anteriores quedan en la [guía histórica](CONSOLE_V9_1.md).

## Imágenes y nombres

| Perfil | BIN distribuido | CUE distribuido |
| --- | --- | --- |
| CD/MODE, V | `CD_MODE/TecmoWorldCup98.bin` | `CD_MODE/TecmoWorldCup98.cue` |
| SAROO, W | `SAROO/TecmoWorldCup98.bin` | `SAROO/TecmoWorldCup98.cue` |

Cada BIN mide **16.595.712 bytes**. Identidades SHA-256:

- **V:** `e1d9cde6fbc3a550cdccb54feb522ed22f6ca02f524e22c97fc35fe54a71909d`.
- **W:** `f7122de00b200061e7125c4063dde86909891e9795e8fe8e2ac4ade1aabc2f2b`.

Cada CUE apunta al BIN de su carpeta. Los freezes técnicos mantienen los
nombres `game.bin` y `game.cue` para preservar los recibos y sus herramientas;
el cambio de nombre de distribución no modifica el contenido del BIN.
Las identidades se comprueban en
[V](evidence/console_v9_2_20261130/identity_v.json) y
[W](evidence/console_v9_2_20261130/identity_w.json).

## Política de carga actual

| Momento | Comportamiento |
| --- | --- |
| Arranque inicial, sustituyendo Jo Engine | Un único diseño azul con LOADING amarillo-naranja y barra de avance |
| Después de retirar el bootstrap y antes de Tecmo | Negro original; no aparece otro loader |
| Attract y sus fundidos | Pantallas y negros originales |
| Título, selección de equipos y VIEW | Sin superposición de carga añadida |
| Entrada al partido | Negro y presentación originales, sin LOADING |
| Partido, pausa y entrada P2 | Sin LOADING |

Esta política recoge la última indicación del usuario: **sólo la carga
inicial**. El negro anterior al partido se conserva deliberadamente; no debe
reactivarse el renderer retirado para cubrirlo.

## Qué se ha corregido y qué demuestra el diagnóstico

El renderer nativo anterior escribía temporalmente `TVMD=0` durante cada
actualización del loader, borrando los bits de modo de vídeo antes de
restaurarlos. También escribía `BGON=1`, dejando visible NBG0 y ocultando RBG0,
que interviene en el campo. Son escrituras demostradas por el código anterior.
Su relación con los síntomas físicos comunicados es una hipótesis técnica:
no se ha capturado una traza de la señal de la Saturn del usuario.

v9.2 elimina ese renderer y sus llamadas desde el kernel, además de restaurar
los cinco punteros originales de modo/vista. El código original vuelve a
controlar esas transiciones. La auditoría comprueba que no hay símbolos de
entrada del renderer retirado ni hooks instalados, y que permanecen los datos
del campo y su ruta original de importación. El contrato actualizado está en
[loading_display.json](../native_cd_r03/original_boot/console/contracts/loading_display.json);
la auditoría de las imágenes está en
[V](evidence/console_v9_2_20261130/acceptance_native_v.json) y
[W](evidence/console_v9_2_20261130/acceptance_native_w.json).

En el arranque se pide apagar el display tras `jo_core_init` y se espera un
VBlank real antes de limpiar y dibujar. Se solicita encenderlo cuando el arte
está completo; el primer tick existente lo presenta antes de continuar la
E/S. La espera tiene límite y se prueba frente a un modelo de publicación
diferida de Jo Engine. Al entregar el control, el bitmap se apaga en el reset
de handoff antes de liberar interrupciones y antes del vídeo original. Se
mantienen el reloj de 352 y la corrección de pila del slave; no se ha añadido
un parche especulativo de SDK. Véanse
[main.c](../native_cd_r03/original_boot/main.c),
[handoff](../native_cd_r03/original_boot/handoff/twc_retail_handoff.c) y
[prueba de presentación](../native_cd_r03/original_boot/tests/test_boot_presentation.py).

## Funciones conservadas

Se mantienen la compresión sin pérdida de **83 recursos**, la caché de
equipaciones y las optimizaciones de lectura/transición anteriores. Esta
revisión no presenta una nueva comparación de tiempos físicos ni promete
igualar la respuesta del arcade. Se conservan también las opciones de consola
y el centrado CRT.

Durante el partido, `P2 Press Start` aparece en amarillo-naranja. Start del
jugador activo abre `PAUSED`, con `RESUME` para continuar y `RETURN TO TITLE`
para volver al título. `A+B+C+Start` durante el juego lleva al título; al soltar
y repetir la combinación desde el título se entra en la BIOS. Start de P2
sigue permitiendo incorporarse, sin pausar indebidamente el selector. Los seis
casos comprobados por perfil se detallan en el
[índice de controles](evidence/console_v9_2_20261130/README.md#controles-y-bios).

W se construye mediante el perfil SAROO propio; no es un renombrado de V.
Se mantienen sus contratos de acceso al cartucho y la selección del respaldo
interno. La ejecución en Mednafen verifica la identidad y el comportamiento
del build W, pero no sustituye una prueba del cartucho SAROO real.

## Verificación realizada

Pasan **43 grupos de host** y **seis comprobaciones de disposición/enlace por
candidato**. Cada freeze verifica 174 archivos y 99 fuentes: las mismas 98
fuentes no generadas y un header derivado propio. El
[informe de host](evidence/console_v9_2_20261130/host_gate_final.json) y las
auditorías conservan los resultados; cada captura usa el disco exacto de su
perfil.

| Comprobación | CD/MODE V | SAROO W |
| --- | --- | --- |
| Identidad y procedencia de capturas | 17/17 PASS | 17/17 PASS |
| Estados nativos auditados | 16 PASS | 16 PASS |
| Casos de controles | 6 PASS | 6 PASS |
| Título → BIOS | Reproductor de CD inspeccionado | Reproductor de CD inspeccionado |
| Primer loader | Completo desde el fotograma 707 | Completo desde el fotograma 707 |
| Diseños de loader antes de Tecmo | Uno | Uno |
| Inicio de partido 1P | Césped texturado, bandas y líneas visibles | Césped texturado, bandas y líneas visibles |
| Distintivo fijo del marcador | 73 fotogramas, desplazamiento vertical 0 px | 67 fotogramas, desplazamiento vertical 0 px |

Las ventanas del marcador abarcan los fotogramas 778–850 de V y 810–876 de W,
con búsqueda de desplazamiento de −8 a +8 píxeles. Es una medida de una zona
fija del framebuffer grabado durante aproximadamente un segundo; no mide la
sincronía eléctrica de Saturn. La inspección visual del partido tampoco
certifica todos los estadios, cámaras o condiciones.

Por perfil se revisaron además **160 muestras de diez clips y diez imágenes
finales** de attract, selección, VIEW, pausa, Resume y entrada/confirmación P2.
No se observó LOADING nativo en esas muestras. Es un muestreo visual, no una
inspección de todos los fotogramas; no excluye cualquier destello aislado entre
muestras. Los informes de arranque, partido y flujos están enlazados en el
[índice de evidencia](evidence/console_v9_2_20261130/README.md).

## Límites y observaciones que permanecen

Antes del primer LOADING sigue apareciendo una **franja blanca derecha de un
fotograma** en ambas grabaciones. Su causa no está demostrada. Es anterior a
la publicación del arte; no se debe describir el arranque entero como libre
de cualquier destello.

Entre la retirada del loader y el primer contorno de Tecmo hay **6,29 s casi
negros**: 377 fotogramas, de los que 375 son estrictamente negros y dos tienen
un único píxel iluminado. Antes del partido se miden **8,88 s negros en V** y
**8,91 s en W**. Estos valores sitúan intervalos de las capturas; no comparan
rendimiento de MODE y SAROO físicos. Se conservan los negros originales por
la política de carga inicial única.

Faltan la comprobación de las dos imágenes en hardware, los tiempos reales y
una partida simultánea completa de dos jugadores con revisión de su campo.
La entrada P2, selección y cinemática inicial sí están cubiertas; una pequeña
franja de césped en una introducción no valida el partido 2P completo. Estas
capturas tampoco acreditan audio audible. La corrección del mecanismo de
vídeo y sus resultados de software no se presentan como una solución física
ya confirmada.

## Reconstrucción

Con las dependencias y recursos locales descritos en
[RECUPERAR.md](RECUPERAR.md), desde la raíz del repositorio:

```sh
python3 native_cd_r03/original_boot/build_original.py \
  --retail-handoff --config634 --game-adapters --native-input \
  --native-backup --rtc-io-rebase --compact-diagnostics \
  --start-edge-latch --action-edge-latch --timing-full \
  --transient-boot --input-before-intback --console-mode \
  --console-cd-compression --console-kit-cache
```

Para SAROO se añade `--saroo`. Se debe congelar cada resultado con sus
manifiestos y header antes de construir el siguiente perfil. Las marcas de
tiempo de la ISO pueden cambiar la huella de una reconstrucción posterior;
esa imagen necesita capturas propias. No se deben mezclar MCA, ELF, payloads
ni recibos de V/W, ni reutilizar los de N/S como aceptación nueva.
