# Tecmo World Cup ’98 v9.4 — arranque crudo y cargas reducidas

Las imágenes CD/MODE y SAROO de esta entrega han pasado sus pruebas propias
en Mednafen. La v9.4 responde al error físico `CODE 00000022 / STAGE 00000032`
comunicado al arrancar v9.3 CD/MODE, elimina la exposición prematura del primer
fotograma y reduce tres intervalos casi negros. **La prueba en el equipo físico
afectado sigue pendiente.** La causa exacta de su lectura incorrecta y del
parpadeo sostenido todavía no está demostrada.

## Discos e instalación

| Perfil | ZIP | SHA-256 de TecmoWorldCup98.bin |
| --- | --- | --- |
| CD/MODE | TecmoWorldCup98_v9.4_CD_MODE.zip | `d878419782d9e7825c4d7cfcb44c3ff43be9a65bc13e7e98d2452d3a20f97d92` |
| SAROO | TecmoWorldCup98_v9.4_SAROO.zip | `8d55d7501aeff13e4cad70b66389bf4ef2cda864f4c82fd7fdb9b9aba6e5e5d4` |

Cada BIN tiene **16.607.472 bytes**. Cada ZIP contiene BIN, CUE, LEEME y
MANIFEST. Descomprimir el perfil correspondiente, conservar juntos
`TecmoWorldCup98.bin` y `TecmoWorldCup98.cue`, y abrir el CUE en Mednafen o
usar la carpeta de la imagen en el flujo habitual de MODE/SAROO. El perfil
CD/MODE no necesita expansión de RAM. SAROO tiene sus propios valores de
hardware y respaldo; no es una copia renombrada de CD/MODE.

El empaquetador verifica los bytes del freeze y de las fuentes comprometidas,
la cabecera de cada perfil y los informes finales de identidad, ejecución y
vídeo. El CUE conserva una pista MODE1/2352 y cambia únicamente el nombre del
BIN. Los paquetes no contienen una reconstrucción posterior de los discos
probados.

## Qué significa el error y qué cambia en el arranque

En v9.3, el error `22 / 32` corresponde a un `jo_fs_open` correcto seguido de
un tamaño lógico inesperado al abrir `BOOTPG.BIN`. El kernel ya había sido
cargado e instalado; aún no se había entrado al programa del juego. En AE,
BOOTPG ocupa 405.764 bytes y su cabecera JOLZ declara 1.015.808 bytes lógicos.
La pantalla antigua no conservaba el tamaño que realmente observó el equipo.

Se reprodujo esa rama en una copia diagnóstica de AE alterando únicamente el
primer byte de la cabecera. La prueba mostró el mismo código y etapa. Esto
verifica el diagnóstico; no demuestra que el archivo del usuario estuviera
corrupto. En el emulador la pantalla de error terminó estable, sin reproducir
el parpadeo sostenido descrito. El AE intacto también arrancó con emulación
completa de caché. El código enlazado espera DMA e invalida caché antes de
interpretar la cabecera: una purga ausente no está demostrada.

**La entrega vuelve a `PROGRAM.BIN` sin comprimir para el bootstrap.** Conserva
las comprobaciones completas de tamaño y FNV, la instalación del kernel y
los límites de memoria. El ISO final no incluye BOOTPG. La compresión de los
recursos nativos TWZ1/TWZ2 continúa activa y es independiente del transporte
del programa inicial. JOLZ queda disponible sólo con la opción diagnóstica
explícita `--console-boot-jolz`.

El panel de error mantiene CODE/STAGE/FLAGS y añade SIZE, WANT, HEADER y
WORD1. Guarda tamaño observado, esperado y las primeras dos palabras antes
de cerrar el archivo, con comprobación previa de puntero y longitud. WORD1
representa un tamaño JOLZ sólo si HEADER vale `4a4f4c5a`. Los nuevos campos
usan los offsets libres `0xa0..0xac` del informe TWB4. Si el problema continúa
en hardware, una foto completa del panel distinguirá mejor la ruta fallida.

## Franja blanca previa al LOADING

La causa de su exposición quedó aislada en emulación: `jo_core_init` pedía
encender la imagen antes de terminar la inicialización de archivos. Una copia
de AE con un único byte lógico cambiado para mantenerla apagada conservó
los primeros 910 PTS y sólo cambió el fotograma 686 anterior al loader: la
franja quedó negra. El primer LOADING completo, cuadro 707, permaneció idéntico
píxel por píxel. La procedencia exacta de los 32 píxeles nativos del banco VDP1
sigue siendo una inferencia, distinta del encendido prematuro demostrado.

La producción deriva `core.c` del SDK mediante preimagen y SHA verificados;
conserva el SDK instalado intacto y publica el LOADING cuando está preparado.
Los errores tempranos de Jo pueden mostrar su panel completo y recuperar el
estado previo de visibilidad al salir. El objeto derivado se recompila en
cada build y sus bytes y fuente se conservan en el freeze. La derivación final
es `99ba8e02eb00f8596e4f1cefe8dbeaa9909685603c2b4f044e21b07155dcb47c`.

## Tiempos visibles finales

Se analizaron **7.968 fotogramas de ocho vídeos**, vinculados a los dos BIN
exactos. Ambos perfiles dieron las siguientes duraciones; los comienzos de
cada clip y los rivales difieren y están registrados por separado.

| Pantalla o intervalo | v9.3 AE/AF | v9.4 CD/MODE y SAROO | Diferencia |
| --- | ---: | ---: | ---: |
| LOADING inicial | 3,169834 s / 190 cuadros | 4,571234 s / 274 cuadros | +1,401400 s |
| Casi negro entre LOADING y Tecmo | 5,422083 s / 325 cuadros | 4,954950 s / 297 cuadros | −0,467133 s |
| Casi negro entre menú y selector | 7,457450 s / 447 cuadros | 7,123783 s / 427 cuadros | −0,333667 s |
| Casi negro previo al partido | 6,339667 s / 380 cuadros | 5,972634 s / 358 cuadros | −0,367033 s |

**Los negros no han desaparecido.** La lectura cruda del programa alarga el
LOADING; el primer contorno de Tecmo aparece 56 cuadros, 0,934267 segundos,
más tarde que en AE/AF, aunque el negro posterior se acorta. No se presenta
esta recuperación como una mejora del tiempo total de arranque.

Se conserva la definición de v9.3: «casi negro» admite hasta 25 píxeles de
640 × 480 con algún componente RGB superior a 12; «negro estricto» exige cero.
Los intervalos usan el siguiente PTS como final exclusivo. Las grabaciones
finales sólo tienen LOADING en los cuadros 707–980, ninguna detección de la
franja derecha en el arranque y ninguna coincidencia del loader en los seis
vídeos posteriores. El attract, la selección, VIEW y el partido mantienen
sus pantallas y fundidos originales.

CD/MODE muestra Brasil–Estados Unidos y SAROO Brasil–Escocia en sus vídeos de
partido. Son observaciones de ejecuciones independientes en Mednafen; no un
A/B global con equipos y entrada idénticos ni tiempos de Saturn física.
[Informe completo y límites de cada vídeo](evidence/console_v9_4_20261130/visual/visible_durations.md).

## Índice de archivos y MOTION

El perfil comprimido añade TECMO.DAT, CEL_IN.DAT y TITLE_W.BIN al primer escaneo
validado. Conserva los errores de directorio, la ausencia certificada, el
fallback por extents no representables y las 38 claves de equipación. El
perfil sin compresión retiene su tabla y layout previos.

TWZ2 aplica una predicción reversible de segundo orden sobre palabras BE16,
con retardos de 114 y 228 bytes. Cada archivo o tramo reinicia el predictor,
conserva sus primeros 228 bytes y reconstruye hacia delante tras LZ. El FNV
sigue correspondiendo al contenido lógico original. Sólo MOTION usa TWZ2;
el audio y los destinos directos a VRAM mantienen sus rutas y recursos.

| Lectura MOTION | v9.3 bytes útiles / sectores | v9.4 bytes útiles / sectores |
| --- | ---: | ---: |
| Completa | 466.312 / 228 | 294.620 / 144 |
| Dos tramos de restauración | 248.728 / 123 | 160.596 / 80 |

Los bytes útiles excluyen el relleno de sectores. La comparación intermedia
AG midió 151/152 → 132 cuadros en la solicitud completa y 100/101 → 91 en la
parcial, incluida la pasada inversa. Se mantiene separada de las mediciones
visibles finales. La auditoría final comparó los **547.512 bytes originales**
de MOTION en selección, partido individual y partido con P2 incorporado de
cada perfil: seis estados idénticos al SHA original
`fa90cc203f727ecca1c07508625c7da18f264bff9b349896569dfbd7d508a24e`.

## Validación y límites

- 55 grupos del gate de host pasados; la integridad del manifiesto se vuelve
  a comprobar tras incorporar los informes y la documentación finales.
- 20 capturas por perfil con identidad del disco, estados padres y ejecución
  comprobadas. Los controles cubren pausa, mantenimiento de la pausa,
  reanudación, retorno por menú, combinación a título, incorporación de P2
  y estado de partido con ambos jugadores activos.
- Combinación mantenida: título nativo activo durante 273 cuadros observados
  en CD/MODE y 272 en SAROO, sin reinicio repetido mientras se mantiene pulsada.
- Salida terminal a BIOS verificada con los píxeles de sus vídeos propios:
  título inicial y reproductor de CD de Saturn final.
- Reloj y temporizador congelados en pausa y avance al reanudar; señal PCM y
  secuencia 7 activa en los estados de partido, pausa y reanudación; secuencias
  inactivas y cola de silencio tras las salidas comprobadas.
- Revisión visual de loader, Tecmo, selección, presentación, VIEW, césped,
  líneas y marcador. No es una prueba de todos los estadios ni de un partido
  completo con movimiento independiente de ambos jugadores.

La música y el controlador original se conservan. Las pruebas breves nuevas
no vuelven a acreditar por sí mismas la demo completa ni constituyen una
audición exhaustiva o una medición de sincronía audiovisual. La evidencia
larga de v9.3 permanece atribuida a sus discos históricos.

Las capturas fallidas CD de BIOS y el primer tramo largo de espera de demo
conservan sus recibos originales. Se aceptaron los reintentos nuevos con sus
propios nombres y pruebas; no se cambiaron resultados de rechazo a éxito.
La primera ejecución del gate de host fue terminada por SIGKILL; el gate
completo posterior, sin capturas simultáneas, finalizó correctamente.

## Memoria, procedencia y reconstrucción

No se amplía ninguna reserva. El kernel acaba en `0x06003cf8` en CD/MODE
(8 bytes libres) y en `0x06003cf4` en SAROO (12 libres). El runtime termina en
`0x002f6ffc`, con 4 bytes libres. Las funciones trasladadas se instalan antes
de su uso. Se enlazaron y validaron también el perfil de recursos crudos y el
perfil comprimido sin bucle de demo para cubrir sus layouts de compatibilidad.

Cada freeze final conserva 200 entradas: 113 fuentes del repositorio y su
cabecera generada propia, además de artefactos y verificaciones. El módulo
host `cd_environment/audit_disc.py`, dependencia del verificador EDC/ECC, se
vincula en un suplemento con su SHA exacto. Los freezes originales permanecen
intactos; las congelaciones futuras incluyen ya ese módulo directamente.

Preparar originales, SDK y herramientas como explica [RECUPERAR](RECUPERAR.md).
Desde la raíz del repositorio:

```bash
python3 native_cd_r03/original_boot/build_original.py \
  --retail-handoff --config634 --game-adapters --native-input \
  --native-backup --rtc-io-rebase --compact-diagnostics \
  --start-edge-latch --action-edge-latch --timing-full \
  --transient-boot --input-before-intback --console-mode \
  --console-cd-compression --console-kit-cache \
  --console-audio-reuse --console-demo-loop
```

Para SAROO, añadir `--saroo`. No añadir `--console-boot-jolz` a la receta de
entrega. Congelar cada perfil antes de compilar el siguiente:

```bash
python3 tools/freeze_console_build.py \
  --repo "$PWD" --work /ruta/de/congelados --label build_cd_raw
```

Las marcas de tiempo ISO pueden cambiar el SHA del disco reconstruido.
Cualquier imagen con otro hash necesita sus propias capturas. El
[índice de evidencia](evidence/console_v9_4_20261130/README.md) enlaza los
informes finales, los intentos diagnósticos y sus límites.
