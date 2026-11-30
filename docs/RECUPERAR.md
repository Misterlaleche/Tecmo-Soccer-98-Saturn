# Recuperar el proyecto y reconstruir los discos

## Checkpoint vigente v9.4

La entrega vigente usa los discos CD/MODE `d8784197…f97d92` y SAROO
`8d55d750…a6e5e5d4`, con 20 capturas propias aceptadas por perfil en Mednafen.
[CONSOLE_V9_4](CONSOLE_V9_4.md) contiene los SHA-256 completos y la receta;
la [evidencia final](evidence/console_v9_4_20261130/README.md) conserva los
recibos de las imágenes exactas y los intentos fallidos por separado.
La prueba en el equipo físico que falló con v9.3 CD/MODE sigue pendiente.

Usar la rama `perf/v9-4-loading`. El bootstrap lee PROGRAM crudo por defecto;
la compresión de recursos sigue habilitada. No añadir `--console-boot-jolz`
a la receta de entrega. Conservar los freezes originales antes de compilar
otro perfil. Un nuevo SHA de imagen necesita nuevas capturas, aunque las
fuentes o los payloads coincidan.

El archivo técnico separado conserva los freezes completos, estados,
vídeos, PCM, trazas, verificadores e informes. Su manifiesto usa rutas
relativas; los recibos interiores mantienen sus rutas absolutas históricas.
Para reejecutar los auditores hay que restituir esas rutas con enlaces
verificados o usar un adaptador de rutas explícitamente validado. No se
reescriben recibos de una ejecución para asignarlos a otro disco o estado.
Las fuentes del repositorio se obtienen de Git; no se necesita un bundle
nuevo de recuperación para esta entrega publicada.

## Checkpoint histórico v9.3


La entrega histórica es **AE CD/MODE y AF SAROO**, aceptada en software y
pendiente de hardware físico. [CONSOLE_V9_3](CONSOLE_V9_3.md) contiene el
comando completo y las identidades; su
[evidencia](evidence/console_v9_3_20261130/README.md) distingue todas las
capturas finales de las comparaciones históricas.

El checkpoint v9.3 ya está publicado en `feat/console-v9-recovered`, commit
`310cdf023f8d716f3de919aa61691ceacb5b52b1`. Su árbol
`6c5f4f16c2408f57dc833317e80d0a6d621c6d47` coincide exactamente con el local
`c62f8aa92ba1280f101035ec45c86b5ee19fb617`. La primera autorización había sido
rechazada; la autorización posterior permitió completar y verificar la subida.
El ZIP histórico de recuperación conserva el bundle incremental desde
`ee69ea8d067e82644ea250226f0c9de2ac742662`; ya no es necesario para obtener
esas fuentes del remoto. No incluye ROM, BIOS ni SDK.

El respaldo de evidencias separado conserva freezes AE/AF, estados, vídeos,
PCM, trazas, scripts y eventos con manifiesto relativo. Los recibos retienen
sus rutas absolutas históricas y no se reescriben. El auditor actual no ofrece
un mapa de relocalización: hay que restaurar las rutas originales o enlaces
equivalentes verificados antes de ejecutarlo. Otra ubicación requiere un
adaptador de rutas y validación propia. La prueba del bundle aislado verifica
las fuentes, no esa relocalización de estados. Para reanudar las capturas
se necesitan sus discos exactos y el mismo emulador/BIOS aportados. Una
reconstrucción con otro hash requiere capturas nuevas, aunque sus payloads
coincidan.

Los flags sobre la receta v9.2 añaden `--console-audio-reuse` y
`--console-demo-loop`; el perfil SAROO añade `--saroo`. El transporte nuevo
BOOTPG/STREAMS se prepara con los scripts actuales al habilitar la compresión.
Congelar cada perfil antes de compilar el siguiente. Los límites de kernel y
runtime permanecen sin ampliar.

## 1. Qué conserva este repositorio

El código fuente, los scripts, los contratos de hardware, los mapas de memoria, los manifiestos de parches, las comprobaciones y el historial técnico están versionados. `docs/source_manifest.json` registra el SHA-256 de los archivos de este checkpoint. Los informes de las ejecuciones anteriores conservan sus rutas y hashes originales como evidencia histórica.

Los binarios que contienen ROM, BIOS o recursos del juego se reconstruyen con los archivos locales indicados abajo. El checkpoint completo de trabajo R03 también se guardó por separado; su nombre y huella están en `docs/checkpoints.json`. Los informes conservados aquí permiten comprobar la identidad de cada disco y estado original cuando se dispone de ese checkpoint.

### Recuperación exacta y audio posterior

Después de perder los temporales del entorno, se reconstruyeron V/W hasta
obtener exactamente los SHA-256 históricos de sus ISO y BIN. V reproduce
los cinco payloads anteriores; sus fechas ISO se recuperaron a
2026-11-30 13:23:39 UTC. W conserva los artefactos y usa 13:27:40 UTC.
Ambos usan offset ISO +4 cuartos de hora y centésimas 00. Esas fechas sólo
reproducen los contenedores; no fechan las pruebas nuevas.

Los recibos y la herramienta están en
[evidence/audio_v9_2_20261130](evidence/audio_v9_2_20261130/README.md).
Los freezes recuperados tienen inventarios nuevos: se verifican contra sus
propios manifiestos, sin reemplazar hashes de evidencia histórica. El paquete
completo vuelve a incluir ambos discos y artefactos, con 28 checkpoints de
audio nuevos y WAV/MP4. La [revisión de audio](AUDIO_V9_2.md) distingue
implementación y recursos completos de validación auditiva exhaustiva.

### Elegir la identidad antes de reconstruir

La entrega anterior **v9.2: V para CD/MODE y W para SAROO** conserva su identidad. Ambos perfiles
tienen identidad 17/17, auditoría de 16 estados nativos y seis casos de
controles correctos en software. La [guía v9.2](CONSOLE_V9_2.md) reúne las
instrucciones de compilación, límites y resultados; su
[evidencia propia](evidence/console_v9_2_20261130/README.md) identifica los
discos y las capturas. Sólo hay LOADING durante el bootstrap inicial.
La prueba física de estas dos imágenes sigue pendiente.

**v9.1 N tiene una regresión de vídeo comunicada en Saturn/MODE y no es la
recomendación vigente.** No se deben atribuir sus capturas ni su aceptación
anterior a V/W. Tampoco los resultados de V/W demuestran retrospectivamente
que N fuese estable en hardware.

La entrega histórica **v9.1, N CD/MODE y S SAROO**, tiene BIN/CUE denominados
`TecmoWorldCup98`. La [guía v9.1](CONSOLE_V9_1.md) contiene los perfiles,
identidades y reconstrucción. Su [evidencia propia](evidence/console_v9_1_20261130/README.md)
reúne 17 capturas por imagen.

El histórico **v9, build M**, conserva carga arcade, compresión, caché
de equipaciones y controles de pausa/retorno. Su paquete incluye BIN/CUE,
fuentes y 20 capturas/estados de aceptación. La identidad exacta está en
[CONSOLE_V9.md](CONSOLE_V9.md) y en
[evidence/console_v9_20261130](evidence/console_v9_20261130/README.md).

El **build C v8** es el checkpoint anterior del menú de consola sin monedas,
opciones y centrado CRT persistentes. Su identidad y resultados están en
[ESTADO.md](ESTADO.md) y en el
[índice de ejecución v8](evidence/console_v8_20261129/runtime/README.md).
La base v7 reduce la espera del título a la selección; su método,
resultados y límites históricos están en
[OPTIMIZACION_CARGA_SELECCION.md](OPTIMIZACION_CARGA_SELECCION.md).
El candidato anterior B incorpora cambios de CD y diagnóstico visible a raíz de
la incidencia descrita en [INCIDENCIA_CD_Y_ARRANQUE.md](INCIDENCIA_CD_Y_ARRANQUE.md).
No sustituye retrospectivamente las imágenes de los estados históricos.

| Imagen | SHA-256 de `game.bin` | Uso |
| --- | --- | --- |
| v9.4 CD/MODE | `d878419782d9e7825c4d7cfcb44c3ff43be9a65bc13e7e98d2452d3a20f97d92` | Bootstrap crudo, encendido inicial corregido, TWZ2; 20 capturas propias |
| v9.4 SAROO | `8d55d7501aeff13e4cad70b66389bf4ef2cda864f4c82fd7fdb9b9aba6e5e5d4` | Perfil SAROO independiente; 20 capturas propias |
| v9.3 AE CD/MODE | `cad7f87c6b5b7abaa1ac6e604b328d482ed09e2851d5768b66a44a6a0e65f247` | Cargas reducidas, demo completa y 27 capturas propias verificadas |
| v9.3 AF SAROO | `a0f4113cb75a5980f7d590414344a3d4b89c9f17aafa15ac5d3d566bace590ce` | Perfil SAROO independiente, demo completa y 20 capturas verificadas |
| v9.2 V CD/MODE | `e1d9cde6fbc3a550cdccb54feb522ed22f6ca02f524e22c97fc35fe54a71909d` | Loader inicial único y completo; 17 capturas propias verificadas en software |
| v9.2 W SAROO | `f7122de00b200061e7125c4063dde86909891e9795e8fe8e2ac4ade1aabc2f2b` | Perfil SAROO con la misma corrección; 17 capturas propias verificadas en software |
| v9.1 N CD/MODE, histórico | `77025c5922c4696af13871fc15bb760ed4da27ff78d6cda3825cd2541aa11851` | Regresión física comunicada; conserva 17 capturas históricas |
| v9.1 S SAROO, histórico | `37b8af9afdd7952e33d9afb0b7a90bee1fb0bf754a547d5aea91d3024bd4e20f` | Perfil previo; 17 capturas históricas en Mednafen |
| v9 consola, build M congelado | `1b2beab775605147d1bc5f59034cb6f059aaddcf714a0339cfc5f9ffa6d725e8` | Carga, caché, compresión, pausa, P2 y BIOS verificados en Mednafen |
| v8 consola, build C congelado | `b19bef1cef7dd8ac846a5760d548ab706069908e05d0efd9fb2f58aa17e57e15` | Menú, opciones, guardado/carga fría, CRT y entrada al campo sin monedas |
| v5 histórico | `c4127690f727b2f5c946ec4e04c3c1eb669c5a04d96d1237f306542ebf31560f` | Sesiones/P2 y estados anteriores a los cambios de CD |
| v7 de carga de selección | `66d46cf3baf13e7c1397d2a7976631232a3c0b34f6f32b1a412cb2300e98fba6` | Nueva transición título → selector, controles y continuación propia |
| B congelado y ejecutado | `fabd1bc77da8c3883618a3815b25e87b80a7ba3e4cbb460dfb060f3df2ed8608` | Capturas `csct_cache_*` y comparación controlada de navegación |
| Reconstrucción posterior de B | `375ef20fa7894b8d14eda31b9bf75d1489798de8a20a1b7174632c3345884019` | Cinco ejecutables/payloads iguales, imagen ISO con identidad distinta |

La [comparación de reconstrucción](evidence/cd_latency_20261129/after_t_clobber_binary_comparison.json)
no reasigna los recibos de `fabd…` a `375…`. Las marcas de tiempo del CD pueden
dar otro hash en una reconstrucción futura. Para inspeccionar o continuar una
captura, conserva su disco exacto, su ELF/kernel y sus manifiestos; el nombre de
la carpeta o el formato v5/208 del informe no bastan. Los metadatos del B
ejecutado están en [build_b/](evidence/cd_latency_20261129/build_b/build_report.json).
Para validar una imagen nueva, inicia una captura nueva desde su propio disco.

La ampliación de [sesiones sucesivas y P2](VALIDACION_SESIONES_Y_P2.md) reutiliza
el candidato histórico v5 exacto y añade un suplemento de estados. Para revalidar el cierre,
extrae también el archivo padre de 32 estados, conserva sus manifiestos/kernel
y usa `verify_session_delta.py close` con `--baseline-run` apuntando a
`recovered/repeat_late`, el estado final `recovered/repeat_close`, `--build-dir`
al `native_cd_r03/original_boot` del padre y `--epr` al programa original
verificado. El informe de salida debe quedar fuera de las capturas. No cambies
los recibos históricos para adaptar sus rutas; los inspectores reciben las
ubicaciones actuales y comprueban la relación por hashes.

### Checkpoint v9.2 y continuidad de perfiles

Las carpetas técnicas `build_v` y `build_w` conservan `game.bin` y `game.cue`,
sus ELF, manifiestos, informes y header generado de cada perfil. Cada freeze
verifica 174 archivos y 99 fuentes; 98 fuentes no generadas son comunes, pero
el header derivado pertenece a su build. No se sustituye uno por el otro al
recuperar una captura. Los entregables usan `TecmoWorldCup98.bin` y
`TecmoWorldCup98.cue` dentro de `CD_MODE` y `SAROO`; la línea FILE de cada CUE
debe apuntar al BIN de su misma carpeta.

Para recuperar una ejecución se necesita el disco exacto de la tabla, el
freeze correspondiente y los recibos del mismo perfil. Los informes
`identity_v.json` / `identity_w.json` incluyen 17 capturas por perfil, con el
regreso terminal a BIOS. Las auditorías nativas cubren 16 estados del juego;
la BIOS se comprueba aparte porque ya no ejecuta su kernel. Los informes de
controles y visuales están enlazados en el
[índice v9.2](evidence/console_v9_2_20261130/README.md).

La [guía de reconstrucción v9.2](CONSOLE_V9_2.md#reconstrucción) contiene la
orden de CD/MODE y la variante `--saroo`. Congela los resultados de un perfil
antes de construir el otro. Una reconstrucción con otra identidad de ISO
requiere capturas nuevas; no se reanudan MCA de V con W, ni de N/S con V/W.
Los recibos conservan sus rutas de origen como procedencia: no se reescriben
para que parezcan capturas nuevas. En una recuperación a otra carpeta se
aportan las rutas actuales al verificador y se comprueban los hashes.

La revisión actual acredita el primer loader completo, la ausencia del
renderer nativo, controles, BIOS y el inicio de partido 1P con césped. No
certifica sincronía física, tiempos reales de MODE/SAROO, una partida completa
2P ni audio audible. El destello anterior al loader y los negros originales
siguen documentados; no son motivo para restaurar el loader retirado.

### Checkpoint v8 y recuperación de opciones

El build congelado se encuentra en `/tmp/tecmo-console-v8/build_c/`. Sus capturas
usan ese BIN/CUE y su `payload_manifest.json`; no se reanudan con un build v7 ni
con una reconstrucción posterior que tenga otro hash. Los entregables finales
están verificados y guardados:

- `Tecmo_World_Cup_98_V8_MODE_Consola_20261129.zip`: BIN/CUE C, LEEME,
  SHA256SUMS y manifiesto; 9.632.615 bytes.
- `Tecmo_World_Cup_98_V8_Evidencia_Consola_20261129.tar.xz`: 706 archivos,
  incluidos 49 MCA distintos (47 válidos y dos intentos descartados), disco
  exacto, outputs de compilación, vídeos, entradas y verificaciones;
  128.227.260 bytes.

Las identidades completas están en
[release_artifacts.json](evidence/console_v8_20261129/release_artifacts.json).
La [verificación de paquetes](evidence/console_v8_20261129/delivery_packaging_verification.json)
comprueba todos los miembros y el final del flujo XZ. La
[prueba de recuperación](evidence/console_v8_20261129/relocated_verification.json)
vuelve a validar las 47 capturas desde otra carpeta y contrasta los 96 archivos
de compilación con su código Git.

El respaldo incluye `RECUPERAR.txt`, `MANIFEST.json`, `work/capture_index.json`
y los directorios `work/build_c` y `work/<captura>`. Las fuentes y verificadores
se recuperan del commit **`69823a3ac042b2eb42e220106ad5d38494c96f1b`**, árbol
`594dc145a335071ca67a10607bddfbf37721f1b6`; no se duplica el checkout dentro
del archivo binario. Tras clonar y seleccionar ese commit limpio, ejecutar:

```sh
python3 "$TWC_REPO/docs/evidence/console_v8_20261129/reverify_archive.py" \
  "$TWC_RECOVERED" --repo "$TWC_REPO" --output NUEVO_INFORME.json
```

`TWC_RECOVERED` debe apuntar a la carpeta extraída
`Tecmo_World_Cup_98_V8_Evidencia_Consola_20261129`. No se modifican los recibos
históricos ni se ejecuta el emulador durante esa comprobación.

`c_saved3` conserva el primer guardado de Hard, 120 sec, V-Goal 60 sec,
5 Kick & SD y CRT `(4,-3)`. `c_cold_restore24` arrancó otra instancia copiando
sólo `sav/game.fba69f59a54c10c181e5b8b10e98d439.bkr`, de 32 KiB. El runner
comprobó su identidad y no copió MCA, archivo SMPC ni historial de respaldos.
La observación recupera `load_status=0`, los ocho índices y los valores
derivados originales. El [índice runtime](evidence/console_v8_20261129/runtime/README.md)
conserva los recibos de esa prueba y los de CRT/cancelación/Default.

Los contratos de fuentes, ABI y BIOS se recuperan de
[static/STATIC_AUDIT.md](evidence/console_v8_20261129/static/STATIC_AUDIT.md).
Incluyen una receta que sólo lee el EPR/BIOS locales y reproduce las guardas
sin ejecutar un emulador. La guía de controles, memoria y paquete persistido
está en el [README de consola](../native_cd_r03/original_boot/console/README.md).

### Entrega histórica v7 y respaldo incremental de la transición

`Tecmo_World_Cup_98_V7_MODE_Carga_Seleccion_20261129.zip` contiene la carpeta
`Tecmo_World_Cup_98_V7/` con el BIN/CUE combinado, LEEME y SHA256SUMS. Para
MODE se usan juntos los dos archivos de imagen. El respaldo
`Tecmo_World_Cup_98_V7_Evidencia_Carga_20261129.tar.xz` conserva los builds
exactos de referencia, control y v7, además de las capturas y trazas de esta
comparación: 31 capturas nuevas y el antecesor `csct_cache_boot60`, 32 estados
distintos en total. Su `MANIFEST.json` identifica cada miembro; no sustituye
el respaldo histórico completo de v6. La receta
[REVERIFY_ARCHIVE.md](evidence/title_selection_20261129/REVERIFY_ARCHIVE.md)
usa los ayudantes congelados del respaldo y escribe resultados nuevos.

Los tamaños y SHA-256 finales están en
[release_artifacts.json](evidence/title_selection_20261129/release_artifacts.json);
la [comprobación del empaquetado](evidence/title_selection_20261129/delivery_packaging_verification.json)
contrasta todos los miembros, el manifiesto y el final del flujo comprimido.

Los nombres `build_baseline`, `build_cap96` y `build_combined` separan las tres
imágenes dentro del respaldo. Sus estados nunca se reanudan con el disco de
otra carpeta. La asociación por hashes está en el índice de capturas. El
código y los verificadores se recuperan desde el commit de fuentes indicado
en el respaldo; no contiene BIOS, SDK ni los chips originales de entrada.

Los verificadores nuevos bajo `original_boot/diagnostics/` aceptan rutas de
repositorio y build explícitas. `analyze_title_transition.py` comprueba título,
continuidad, trazas, recursos y llegada al selector. `observe_title_transition.py`
solo lee la RAM de su proceso hijo; una pista de mapeo nunca sustituye la
validación exacta del kernel y del programa. `verify_title_team_confirm.py`
conserva el verificador anterior y amplía su cota histórica 10 → 20 después
de comprobar el inicializador original del temporizador.

### Entrega histórica v6 CD Diagnóstico y respaldo de la incidencia

La [identidad de entrega](evidence/cd_latency_20261129/delivery_candidate.json)
fija el B ejecutado `fabd…`, su KERNEL y sus límites. Los tamaños y hashes de
los archivos guardados están en [release_artifacts.json](evidence/cd_latency_20261129/release_artifacts.json).
«v6» es el nombre de esta
entrega, mientras el formato del informe residente sigue siendo v5/208.

- `Tecmo_World_Cup_98_V6_MODE_CD_Diagnostico_20261129.zip`: carpeta
  `Tecmo_World_Cup_98_V6_CD_Diagnostico/` con `game.bin`, `game.cue`, LEEME y
  SHA256. Es el candidato normal; no contiene el fixture `62801`, la imagen
  experimental A, el baseline v5 ni estados del emulador.
- `Tecmo_World_Cup_98_V6_Evidencia_20261129.tar.xz`: raíz
  `Tecmo_World_Cup_98_V6_Evidencia_20261129/`, con `experiment/` para las
  capturas nuevas y `build_b`, `builds/v5/` para el build de comparación y
  `legacy_states/` para los estados anteriores. Su `MANIFEST.json` registra
  la identidad de los miembros. Esta copia de análisis contiene controles y
  fallos deliberados que no forman parte de la entrega MODE.

El [índice de capturas](evidence/cd_latency_20261129/new_capture_archive_index.json)
coteja 23 autosaves nuevos y registra por separado cuatro guardados manuales.
Referencia además 44 autosaves históricos, verificados en su propio índice,
sin solapamiento de hashes: 67 autosaves distintos y cuatro manuales en total.
No todos ejecutan B; el índice distingue cada disco y cada padre. Los manuales
no se hacen pasar por entradas del recibo automático.

Extrae el respaldo en un directorio nuevo y verifica `MANIFEST.json` antes de
continuar. Para cada captura bajo `experiment/`, usa `build_b` si el índice la
clasifica como B y `builds/v5` si corresponde al v5 histórico. Para padres fuera
del experimento, sigue `legacy_index_entry` hasta
`experiment/legacy_archive_sources.json` y su miembro bajo `legacy_states/`:
las ramas `v5_a_held_manual` y `v5_right_held_manual` proceden de la entrada 21,
`run42_match_video`; `v5_right_video_control`, de la entrada 12, `run34_menu`.
El hash de padre debe coincidir antes de reanudar. Los recibos conservan sus
rutas originales; no necesitan reescribirse para esta recuperación.

## 2. Requisitos

Entorno de referencia: Linux x86-64, Python 3.10 o posterior, `make`, compiladores de host `cc`/`c++`, `readelf` y el SH GCC 8.2.0 incluido en el SDK suministrado. La conversión del disco usa las herramientas del SDK y PyCdlib 1.22.0. Las capturas de vídeo/audio requieren además ffmpeg y ffprobe; las comprobaciones de fuente no los necesitan.

Desde la raíz del checkout:

```sh
python3 -m pip install --target cd_environment/python_deps -r requirements.txt
python3 tools/check_sources.py
```

Las pruebas de host no necesitan ROM, BIOS ni el SDK. Las herramientas históricas para imágenes previas o archivos 7z necesitan, respectivamente, Pillow o py7zr; no son necesarias para reconstruir el lanzador actual.

## 3. Archivos de entrada

| Entrada | Identidad verificada |
|---|---|
| ZIP de World Cup completo | Cinco chips: `epr20819.24`, `mpr20821.12`, `mpr20822.13`, `mpr20823.14`, `mpr20824.15` |
| `joengine-2026.7(1).zip` | SHA-256 `f3e6de2bb77660daa87d77068de1f6335a96b367373b8c76a302d1b371b46532` |
| Mednafen 1.32.1 AppImage suministrado | SHA-256 `954e3b0038b5cc7bd1ca1dd0717075d07e0f0f2f97e82c693f728925589069c1` |
| BIOS Saturn `mpr-17933` suministrada | SHA-256 `96e106f740ab448cf89f0dd49dfbac7fe5391cb6bd6e14ad5e3061c13330266f` |

Los chips aceptados y sus SHA-256 completos están en `tools/prepare_local.py` y `docs/input_manifest.json`. La variante World Soccer usa un programa diferente y se rechaza. Un ZIP puede tener otra compresión: se verifican los chips descomprimidos, no solo la huella del contenedor.

Primero se puede verificar todo sin escribir:

```sh
python3 tools/prepare_local.py \
  --rom-zip /ruta/twcup98-completo.zip \
  --sdk-archive /ruta/joengine-2026.7.zip \
  --appimage /ruta/Mednafen.AppImage \
  --bios /ruta/mpr-17933.bin \
  --verify-only
```

Repite el comando sin `--verify-only` para preparar el entorno. Se extraen solo los archivos seleccionados del SDK, se prepara el emulador, se escriben los cinco chips en `intake_r02/recovered/`, se exportan los 234 recursos delimitados y se generan los importadores originales. Un chip o BIOS existente con contenido diferente produce un error.

La preparación del SDK reemplaza sus archivos extraídos con las versiones del archivo suministrado; conserva cualquier modificación local del SDK antes de repetir esa parte. Los metadatos de autoría del CD se conservan en `cd_metadata/` y se copian durante la preparación.

Con el SDK ya preparado, bastan `--rom-zip` y, si hace falta, `--bios`. El script no descarga datos y no modifica el ZIP fuente.

## 4. Compilar el lanzador del programa original

La configuración **v8** añade `--console-mode` al perfil completo de arranque
temporal, tiempos, RTC, retención de A/B/C/Start y muestreo previo a INTBACK.
Conserva el controlador CD por eventos CSCT, los lotes de hasta 96 sectores,
las pistas de directorio y el panel de arranque incorporados antes:

```sh
python3 native_cd_r03/original_boot/build_original.py \
  --retail-handoff --game-adapters --native-input --native-backup \
  --region-word 0x4000 --rtc-guard-trace --rtc-io-rebase \
  --start-edge-latch --action-edge-latch --timing-full \
  --transient-boot --input-before-intback --console-mode
```

`--console-mode` exige los flags funcionales de ese perfil y define
`TWC_CONSOLE_MODE=1`. La política admite inicios P1/P2 sin créditos y no convierte
L en moneda. El build C verificado tiene KERNEL inicializado de **9.136 bytes**,
fin residente `0x06003cbc` y **68 bytes libres**. Su auxiliar de consola mide
258 bytes (`0x06008a9e..0x06008ba0`) y la región residente de consola 1.604
(`0x06008e88..0x060094cc`). El overlay mide **4.996 bytes**, FNV-1a `0779bc58`,
con entrada `0x00200010`; se comprueba antes de ejecutarlo. Los límites de
enlace incluyen BSS y la reserva separada de BIOS BUP.

La configuración histórica v7 usa la orden anterior **sin `--console-mode`**,
desde su commit `9f5922fdeb747fc736260fb351a4c00cffa9e6dd`. Omitir el flag en un
árbol posterior conserva la política arcade, pero no sustituye la recuperación
de las fuentes exactas cuando se necesita reproducir sus estados.

`--timing-full` exige respaldo nativo y es incompatible con `--timing-begin`. Implementa `0x688/00/01/10/11/20/21` sobre el reloj canónico y el estado existente del respaldo. `--transient-boot` mueve la inicialización de un solo uso a TRANSFER y conserva un stub residente; las exportaciones proceden del mismo ELF y se comprueban por separado. El perfil completo actual necesita ese espacio recuperado. La aserción de memoria sigue rechazando cualquier combinación que no quepa.

La v7 comprobada produce TRANSFER de 536 bytes, KERNEL inicializado de 9.192
bytes y fin residente `0x06003cf4`, con 12 bytes libres. Su kernel tiene SHA-256
`6cde91f25de8bbc3b0bccde8cb43703297745f712369d19581215aeba6424426`.

El B histórico produce un TRANSFER de 536 bytes, un kernel inicializado de
9.168 bytes y un fin residente en `0x06003cd8`, con **40 bytes libres** antes de
la ventana privada. Su KERNEL tiene SHA-256
`1be4fc0dd3259211d282c57aecefce9625766e2dace8bb02ebb42b9cad01170c`.
Los 9.096 bytes y el margen de 124 pertenecen al v5 anterior. La inicialización
de cada nueva compilación debe probarse desde un **arranque nuevo**. No reanudes
estados de una imagen anterior para validar la distribución nueva.

`--rtc-io-rebase` activa automáticamente los diagnósticos compactos y exige respaldo nativo. Sin latch usa v3/208. `--start-edge-latch` exige entrada nativa, activa diagnósticos compactos y usa v4/208; no exige RTC por sí mismo. Los campos R0/R1 del informe cuentan ajustes RTC y flancos START pendientes hasta una parada terminal. `--action-edge-latch` exige el perfil START y selecciona v5/208, con A/B/C/START en formato de juego y máscara `0x0f000f00` en el mismo offset 68. En fase terminal R0/R1 vuelven a ser registros. Sin la opción nueva se conserva v4. Los inspectores rechazan las mezclas. Véase [RETENCION_ACCIONES.md](RETENCION_ACCIONES.md).

`--input-before-intback` exige entrada nativa y reordena solo un bloque verificado de 60 bytes del programa original. No añade código al kernel ni exige por sí mismo RTC o START. Los stubs de servicios se enlazan por nombre y solo permanecen los necesarios; los manifiestos históricos con tabla indexada siguen siendo legibles.

Las comparaciones históricas de compatibilidad se hicieron antes de B: en
aquellas fuentes, omitir `--action-edge-latch` reprodujo los payloads v4 y el
perfil `--timing-begin` conservó su kernel/transición. Omitir esas opciones en
las fuentes actuales no revierte el controlador CD ni el diagnóstico nuevo.
Para reconstruir exactamente un perfil histórico, recupera primero sus fuentes
y entradas del checkpoint correspondiente. Sus configuraciones tempranas eran:

```sh
# Run03 histórico: entrada nativa, sin respaldo ni adaptación RTC.
python3 native_cd_r03/original_boot/build_original.py \
  --retail-handoff --game-adapters --native-input --region-word 0x4000

# Perfil histórico que añade respaldo nativo.
python3 native_cd_r03/original_boot/build_original.py \
  --retail-handoff --game-adapters --native-input --native-backup \
  --region-word 0x4000
```

La construcción sin opciones conserva la parada deliberada en `0x628`. La presencia de una opción o de código compilable no demuestra que una captura haya ejecutado ese camino: consulta [ESTADO.md](ESTADO.md) y el manifiesto de la imagen correspondiente.

Las salidas están en `native_cd_r03/original_boot/`: `game.bin`, `game.cue`, `build_report.json`, `payload_manifest.json`, `disc_verification.json` y los payloads bajo `cd/`. El cargador valida los tamaños y FNV de PROGRAM, KERNEL y TRANSFER antes del traspaso. V8 añade `build/console_overlay.bin`, su ELF/mapa e identidad, y las exportaciones residentes de consola; el caller nativo valida el overlay al cargarlo. `JO_SDK_DIR` permite indicar otra ubicación del mismo SDK para este build; algunos scripts históricos esperan la ruta canónica.

Antes de reconstruir, conserva juntos la imagen, kernel, manifiestos y estados que quieras seguir inspeccionando. Las marcas de tiempo ISO pueden cambiar al repetir la construcción. No reemplaces manifiestos históricos para hacerlos coincidir con una reconstrucción nueva.

## 5. Ejecutar y verificar

### V8: arranque nuevo y prueba de persistencia sin savestate

Para observar el build C congelado sin respaldo previo, usar un directorio nuevo:

```sh
python3 native_cd_r03/original_boot/run_state_extended.py \
  /tmp/tecmo-console-v8/build_c/game.cue \
  --out-dir local_runs/v8_cold_fresh --seconds 24

python3 native_cd_r03/tools/inspect_original.py \
  local_runs/v8_cold_fresh --build-dir /tmp/tecmo-console-v8/build_c
```

Para repetir la restauración de preferencias de `c_saved3` con el mismo disco y
BIOS, iniciar otro directorio mediante `--backup-from`:

```sh
python3 native_cd_r03/original_boot/run_state_extended.py \
  /tmp/tecmo-console-v8/build_c/game.cue \
  --backup-from /tmp/tecmo-console-v8/c_saved3 \
  --out-dir local_runs/v8_cold_restore --seconds 24

python3 native_cd_r03/tools/inspect_original.py \
  local_runs/v8_cold_restore --build-dir /tmp/tecmo-console-v8/build_c
```

Los paths anteriores son los del checkpoint actual. Si se recuperan en otro
directorio, cambiar juntos disco, build y captura de origen conservando sus
hashes. `--bios` y `--mednafen` permiten indicar sus ubicaciones locales. El
runner rechaza combinar `--backup-from` y `--resume-run`; el primero copia
únicamente el BKR interno identificado, mientras el segundo continúa un estado.
`run.json` debe registrar `cold_boot_with_backup=true`, `resume_requested=false`
y `backup_copy_verified=true`.

El capturador genera `observations.json` y `independent_validation.json`. En la
carga fría verificada, `console.load_status=0`, `config=[2,2,1,1,2,2,0,0]`,
X/Y=`4/-3` y los derivados son Difficulty 2, Play Time 120, Extra Time 60 y
Penalty 2. Un BKR correcto con un MCA reanudado no demostraría esa restauración;
por eso los recibos distinguen ambos métodos.

Los horarios y capturas de navegación, las cuatro esquinas CRT, cancelaciones
y sobrescritura con Default se identifican en
[runtime/README.md](evidence/console_v8_20261129/runtime/README.md). Para v8 se
pulsan Start y la confirmación de New Game; los horarios históricos que
inyectan una moneda no prueban el flujo nuevo. La llegada al campo no cierra
por sí sola la validación de un partido ni de su regreso a la demostración.

### Perfil histórico: arranque nuevo y estados sin película

El capturador de estado evita crear una película grande. Usa un directorio nuevo en cada ejecución. Para el perfil arcade histórico completo, el horario probado de moneda y START se ejecuta así:

```sh
python3 native_cd_r03/boot_analysis/input_injection/build_verify.py

python3 native_cd_r03/original_boot/run_state_extended.py \
  native_cd_r03/original_boot/game.cue \
  --out-dir local_runs/full_timing_fresh --seconds 180 \
  --input-preload native_cd_r03/boot_analysis/input_injection/build/libtwc_sdl_input.so \
  --input-script native_cd_r03/boot_analysis/input_injection/coin_start_fresh180.events

python3 native_cd_r03/tools/verify_rtc_progress.py \
  local_runs/full_timing_fresh --build-dir native_cd_r03/original_boot

python3 native_cd_r03/boot_analysis/native_backup/timing_full_inspection/inspect_capture.py \
  local_runs/full_timing_fresh --build-dir native_cd_r03/original_boot \
  --require-active --output local_runs/full_timing_fresh/timing_observation.json
```

El recibo SDL prueba entrega de eventos al emulador; la aceptación del juego se verifica por separado. La inyección y los verificadores de moneda, START, equipo y acciones se documentan en `native_cd_r03/boot_analysis/input_injection/README.md`. El horario anterior no elige un equipo ni acredita un partido por sí solo.

La fase 5 del informe de archivos tampoco acredita por sí sola ausencia de E/S
ni disponibilidad de control humano. Los adaptadores tienen rutas de lectura
adicionales y el juego puede estar en una secuencia de gol o saque inicial.
Comprueba también la tarea original, los contadores de juego y el actor de la
escena, como se explica en el [informe de la incidencia](INCIDENCIA_CD_Y_ARRANQUE.md).

Una continuación conserva disco/BIOS/estado y comprueba su identidad y la
consistencia de contadores con el checkpoint de origen:

```sh
python3 native_cd_r03/original_boot/run_state_extended.py \
  native_cd_r03/original_boot/game.cue \
  --resume-run local_runs/full_timing_fresh \
  --out-dir local_runs/full_timing_continue --seconds 20
```

El comando no equivale a un arranque nuevo. Cada directorio conserva su recibo, estado y verificaciones. No reanudes entre builds distintos aunque el nombre del CUE coincida.

En una captura solo de estado, la cota basada en segundos del host es una
heurística: no aporta un recuento independiente de fotogramas emulados ni
demuestra por sí sola la exclusión estricta de un arranque nuevo. Conserva el
linaje exacto y respeta el alcance declarado en el recibo; las comparaciones de
latencia con vídeo cuentan sus fotogramas reales por separado.

### Diagnóstico de una parada de arranque

El panel aparece después de que `jo_core_init` devuelva y muestra etapas antes
de las operaciones bloqueantes, contador de callbacks, errores y palabras
reales de BIOS. Los fallos `62801..62803` de la primera llamada de reset se
dibujan sobre el mapa conservado sin volver a llamar a Jo. El contrato y la
tabla de etapas están en [BOOT_DIAGNOSTICS.md](../native_cd_r03/original_boot/BOOT_DIAGNOSTICS.md).
Una pantalla del SDK sin panel es una observación diferente y debe conservarse
con su texto exacto.

Una parada temprana puede ocurrir antes del primer frame nativo; no la fuerces
a pasar un verificador de continuación positiva. El control negativo aislado
de `62801` conserva un arranque nuevo y el último fotograma real de su película,
con [extracción e identidad registradas](evidence/cd_latency_20261129/fault62801_fresh20/terminal_frame_extraction.json).
Ese fixture está marcado NOT FOR HARDWARE y queda excluido del candidato normal.
No prueba el arranque en Saturn físico. Para la prueba física posterior del B
normal, registra modelo/región, método de carga y foto completa de la pantalla.

### Verificar un cierre de tiempos

El inspector completo distingue integridad de una expectativa de cierre. Para acreditar un primer cierre desde un estado inmediatamente anterior con duraciones cero:

```sh
python3 native_cd_r03/boot_analysis/native_backup/timing_full_inspection/inspect_capture.py \
  local_runs/after_close \
  --baseline-run local_runs/before_close \
  --build-dir native_cd_r03/original_boot \
  --require-active --require-player1-close --require-session-close \
  --output local_runs/after_close/full_timing_close.json
```

Las rutas `before_close` y `after_close` deben ser capturas reales; el segundo estado tiene que ser una continuación directa verificada del primero. Solicita cada expectativa solo cuando corresponda al recorrido observado. Las peticiones anticipadas de cierre en `run30` y `run31` conservaron integridad pero fallaron sus expectativas; no se recategorizan como cierres aprobados.

El reloj final puede ser posterior al cierre. El inspector reconstruye condicionalmente el instante desde la marca y duración, bajo un único intervalo y un baseline de ceros; no existe una traza oculta de llamadas. Un resultado que solo pasa integridad no acredita los comandos de cierre.

Para una parada histórica, usa `native_cd_r03/tools/inspect_original.py` con el `--expect-slot` realmente esperado por esa imagen. Por ejemplo, `0x0600063c` corresponde a run03 sin respaldo y `0x06000688` a run13 sin el servicio de tiempo. El criterio de progreso activo debe rechazar una fase terminal aunque esa parada esperada sea evidencia útil.

### Vídeo breve y audio separado

Los vídeos breves sirven para observar la escena; las esperas largas deben usar estados sin película:

```sh
python3 native_cd_r03/tools/capture_resume.py \
  local_runs/full_timing_continue native_cd_r03/original_boot/game.cue \
  --out-dir local_runs/full_timing_video --seconds 1.5 --movie-dir /tmp
```

El MOV temporal puede ocupar mucho espacio. El capturador conserva el recibo del estado antes de convertir y registra los fallos. Un MP4 aislado no acredita continuidad ni aceptación del mando. `right_hold_diagnostic.events` termina antes de su liberación programada y se conserva como diagnóstico parcial, no como una secuencia de entrada completa.

Las capturas habituales de estado/vídeo usan BIOS retail, cartucho `none`, región NA y sonido desactivado. La herramienta de audio habilita expresamente PCM para una continuación neutral de entre uno y cinco segundos:

```sh
python3 native_cd_r03/tools/capture_audio_resume.py \
  local_runs/full_timing_continue native_cd_r03/original_boot/game.cue \
  --out-dir local_runs/full_timing_audio --seconds 2 --movie-dir /tmp
```

Usa los mismos hashes de disco/BIOS/estado, copia los archivos de estado y elimina una posible inyección de entrada heredada. Configura SDL dummy y registra `capture.wav`, un MOV temporal y `run.json`. `--keep-movie` conserva el MOV; sin esa opción se elimina solo después de validar la captura. `--bios` y `--mednafen` permiten indicar las rutas preparadas correspondientes.

`capture_validated` exige ejecución y continuación correctas, PCM16 de dos canales a 44.100 Hz, muestras no vacías y duración concordante entre WAV/MOV. Una captura silenciosa puede cumplir esas condiciones operativas: consulta también `audio.signal_classification` y `audio.nonzero_pcm_detected`. `varying_pcm` prueba una señal variable; no evalúa corrección musical, voces, efectos ni audio físico. Véase [CIERRE_Y_AUDIO.md](CIERRE_Y_AUDIO.md).

## 6. Reconstruir las pruebas gráficas y de CD

Después de `prepare_local.py`:

```sh
python3 cd_environment/build_project.py native_cd_r03/runtime
python3 native_cd_r03/tools/verify_disc.py native_cd_r03/runtime \
  --output native_cd_r03/runtime/disc_verification.json

python3 cd_environment/build_project.py native_cd_r03/direct_cd_probe
python3 native_cd_r03/tools/verify_disc.py native_cd_r03/direct_cd_probe \
  --output native_cd_r03/direct_cd_probe/disc_verification.json
```

La prueba gráfica usa los importadores SH-2 originales para el logo y título. La prueba de CD realiza una lectura directa después de tomar posesión del controlador. No vuelvas a llamar GFS/Jo FS después de esa transición.

## 7. Repetir auditorías de firmware

Las compilaciones normales usan los contratos ya auditados. Para repetir las auditorías que inspeccionan bytes del firmware ST-V, añade `--stv-bios-zip /ruta/stvbios.zip` a `prepare_local.py`. Solo se aceptan las dos BIOS con las huellas fijadas en el script. Esos archivos sirven de referencia para análisis; el CD se arranca con BIOS Saturn retail.

El desensamblador de análisis se reconstruye desde las fuentes MAME conservadas:

```sh
c++ -std=c++17 -O2 -Iresearch_hw/dasm \
  research_hw/dasm/main.cpp research_hw/dasm/sh_dasm.cpp \
  -o research_hw/dasm/sh2_dasm

python3 native_cd_r03/boot_analysis/native_input/build_verify.py
python3 native_cd_r03/asset_tools/stv_services/build_bridge.py
python3 native_cd_r03/boot_analysis/native_backup/build_verify.py
```

Las auditorías del archivo truncado y del ZIP auxiliar conservan sus entradas y resultados históricos; no es necesario repetirlas para construir con los cinco chips completos.

## 8. Recuperar estados exactos e históricos

El complemento v4 `TecmoWorldCup98_R03_Cierre_Audio_20261129.zip` corresponde a las fuentes `c153e2f16feb3a26b38e9232896645df898e9178`. Usa ese checkout y extrae el ZIP dentro de `native_cd_r03/`; conserva antes cualquier build propio. Sus 152 entradas incluyen el disco exacto, payloads/ELF, estados de las 17 capturas nuevas y medios originales. `RECUPERAR.md` dentro del ZIP detalla la restauración; su `MANIFEST.json` permite comprobar cada binario. Los recibos de ejecución y las fuentes permanecen en Git.

Consulta primero `docs/checkpoints.json` para identificar la imagen, fuentes y capturas del complemento que vas a recuperar. El índice `docs/evidence/full_timing_run_index.json` conserva el linaje del perfil nuevo. No mezcles sus estados con kernels o payloads de otro checkpoint.

El complemento histórico `TecmoWorldCup98_R03_EjecucionOriginal_20261129.zip` contiene los discos y estados posteriores que acompañan las fuentes publicadas. Su identidad está en `docs/checkpoints.json`; incluye dos BIN/CUE, kernels exactos y estados run03–run07. No contiene BIOS ni SDK.

Para colocar sus rutas de `original_boot/` junto al código del checkout, extráelo dentro de `native_cd_r03/`. Conserva antes cualquier build propio que difiera. Para comprobar el último estado íntegro restaurado:

```sh
python3 native_cd_r03/tools/inspect_original.py \
  native_cd_r03/original_boot/evidence/run07 \
  --build-dir native_cd_r03/original_boot

python3 native_cd_r03/boot_analysis/rtc_guard/diagnose.py
```

El primer comando comprueba la identidad del kernel, el disco y los parches observados; el segundo reconstruye la condición RTC desde la ROM verificada y los estados capturados. El fallo run06 se conserva para diagnóstico y no debe presentarse como una prueba aprobada. Las capturas se hicieron en arranques independientes de la misma imagen; no forman una única sesión reanudada.

## 9. Restaurar el candidato histórico v5 ya ejecutado

`TecmoWorldCup98_Saturn_MODE_Candidato_v5_20261129.zip` contiene únicamente
la carpeta de juego `Saturn/TecmoWorldCup98_v5`, las instrucciones y hashes.
El BIN ejecutado tiene SHA-256
`c4127690f727b2f5c946ec4e04c3c1eb669c5a04d96d1237f306542ebf31560f`.

El complemento `TecmoWorldCup98_v5_Evidencia_20261129.tar.xz` conserva el
mismo BIN/CUE, payloads, ELF/mapas, metadatos del build y las 32 capturas
completas. No contiene las distribuciones de BIOS, ROM fuente, SDK o emulador.
Su `CHECKPOINT.json` identifica el commit de fuentes correspondiente. Extraer
este complemento sobre un checkout limpio de ese commit restaura las salidas
bajo `native_cd_r03/original_boot/` y los estados bajo
`local_runs/action_v5/`. Las rutas originales de los recibos se conservan;
la validación usa las identidades de los archivos locales restaurados.

Para repetir las seis pruebas de entrega con las fuentes y el EPR preparado:

```sh
python3 native_cd_r03/original_boot/action_edges/test_cd_delivery.py \
  --evidence local_runs/action_v5/rebuilt \
  --boot native_cd_r03/original_boot \
  --epr intake_r02/recovered/epr20819.24 \
  --output-dir local_runs/comprobacion_v5_nueva
```

El destino de informes debe ser nuevo y ajeno a las capturas. No recompilar
el disco antes de validar o reanudar estos estados: el ISO contiene fechas
y un build posterior puede producir otro BIN. El ISO exacto puede recuperarse
del BIN MODE1/2352 concatenando los 2.048 bytes de usuario de cada sector,
desde el offset 16; debe recuperar SHA-256
`515013340abab7aa31635c67773a4107490a22bbe3929bc2a4cd9337232f1435`.
