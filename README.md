# Tecmo Soccer 98 — Sega Saturn / MODE / CD

Port en desarrollo de **Tecmo World Cup '98 de Sega ST-V a Sega Saturn**, con carga desde CD y dispositivos que presentan una unidad de CD, como MODE. El trabajo se basa en ejecutar el programa SH-2 original y adaptar sus dependencias del cartucho y del hardware arcade.

**Estado: el motor original ya ejecuta Japón–Escocia desde CD, con movimiento y una acción de P1 verificados.** El recorrido acepta START, permite pasar de Brasil a Japón con derecha, confirma Japón con A antes del timeout, atraviesa VIEW MODE y muestra el campo, los jugadores, el marcador y el reloj en marcha. La comparación entre ramas con y sin dirección verifica el cambio de rumbo y de rutina del jugador humano; otra captura demuestra que A entra en su rutina original de acción. `run20_video` conserva 93 lecturas completas, 88 ajustes RTC, kernel intacto y cero errores o trampas registrados. Las pruebas usan Mednafen, BIOS retail y ningún cartucho de expansión. Faltan la comprobación de todas las acciones, audio audible y Saturn/MODE físico.

El cambio que desbloquea los controles adelanta el muestreo nativo de mandos a la solicitud asíncrona INTBACK de SGL. Modifica un bloque comprobado de 60 bytes del programa original, sin aumentar el residente. En el arranque nuevo `run16`, las 9.631 interrupciones tienen 9.631 muestras correctas y ninguna respuesta de ocupado; el kernel sigue terminando en `0x06003cd8`, con 40 bytes libres. [Controles y primer partido](docs/CONTROLES_Y_PARTIDO.md) recoge el contrato, las capturas y sus límites.

La continuación posterior al encuentro alcanza una parada controlada en **`0x688/0x20`**, el servicio de acumulación del tiempo de P1. `run25` conserva 103 cargas completas y kernel intacto. Esta es la siguiente dependencia observada; el cierre completo del partido aún necesita esa integración.

La retención de START conserva el flanco durante las cargas síncronas de CD y lo entrega una sola vez al capturador de entrada original. Las comprobaciones independientes verifican los bytes ejecutados, la contabilidad de créditos y los eventos del mando. La adaptación RTC anterior supera el borrado de RAM observado durante cargas largas y mantiene su traza de diagnóstico.

La guarda original del reloj y su decisión siguen presentes. El adaptador solo establece una nueva referencia de esa observación tras una lectura completada, si el estado ya era válido al entrar y conserva su identidad al salir. El diagnóstico previo, los límites y las evidencias posteriores están en [ESTADO.md](docs/ESTADO.md).

[English overview](docs/README_EN.md) · [Reconstruir el entorno](docs/RECUPERAR.md) · [Estado y siguiente paso](docs/ESTADO.md) · [Arquitectura](docs/ARQUITECTURA.md)

## Qué está conseguido

| Área | Resultado comprobado | Evidencia |
|---|---|---|
| ROM completa | Cinco chips, 17 MiB, verificados; la entrada antigua truncada quedó sustituida | `intake_r02/chip_verification.json` |
| Recursos | 234 archivos delimitados; tres recursos protegidos decodificados y verificados | `docs/evidence/export_manifest.json` |
| Gráficos | Logo y título mediante importadores SH-2 originales; texturas y paleta comprobadas en RAM de vídeo | `native_cd_r03/runtime/evidence/run02/` |
| Lectura CD directa | 315.936 bytes de `TITLE_W.BIN` leídos y comparados, con guardas de memoria | `native_cd_r03/direct_cd_probe/evidence/run01/` |
| Arranque original | Programa de 992 KiB copiado; reset adaptado completado; BIOS retail conservada antes de la entrada | `native_cd_r03/original_boot/evidence/run02/` |
| Entrada nativa | Nueve ticks de `0x610`, seis muestras de mando y tres esperas por SMPC ocupado, sin errores | `native_cd_r03/original_boot/evidence/run03/` |
| Respaldo | Adaptador acotado `0x63c/0x644/0x674`, con 991 comprobaciones de host y ejecución original posterior | `native_cd_r03/boot_analysis/native_backup/`, `original_boot/run04` |
| Carga original | Siete lecturas completas, incluidas `TECMO.DAT` y `TITLE_W.BIN`; carga posterior en curso | `native_cd_r03/original_boot/evidence/run05/` |
| Diagnóstico del borrado | Parada antes del callback destructivo: 24 cargas, segundos guardados `45` frente a `22`; código y kernel intactos | `original_boot/evidence/run08/` |
| Continuidad durante CD | 38 cargas y 33 ajustes comprobados tras 110 s; guarda original presente, sin error ni trampa | `original_boot/evidence/run09/` |
| Moneda real | L pulsado y soltado mediante SDL: una moneda procesada, un crédito disponible, mando final neutro | `original_boot/evidence/run09_controls/`, `boot_analysis/input_injection/` |
| Presentación original | 72 lecturas completadas; trofeo/París con PRESS START BUTTON y CREDIT 1 en vídeo verificado | `original_boot/evidence/run12_start/` |
| Inicio aceptado | Arranque nuevo: moneda 1, inicio P1 1, crédito 0, selección P1; siguiente llamada `0x688/0x00` | `original_boot/evidence/run13/`, `boot_analysis/input_injection/runtime_run13_start_acceptance.json` |
| Tiempo e inicio de selección | `0x688/0x00/0x10` ejecutados, 68 lecturas y motor activo; vídeo de TEAM SELECT | `original_boot/evidence/run14/`, `original_boot/evidence/run14_video/`, `boot_analysis/native_backup/timing_begin/` |
| Muestreo continuo de mando | 9.631 muestras / 9.631 interrupciones y cero ocupado en un arranque nuevo; bloque ejecutado cotejado con el disco | `boot_analysis/input_injection/runtime_run16_sampling_comparison.json` |
| Equipo y confirmación | Derecha cambia equipo 0→1; A sale del menú con contador 8, antes del timeout | `boot_analysis/input_injection/runtime_run16_right_verification.json`, `runtime_run17_team_confirmation.json` |
| Primer partido original | JPN–SCO, 0–0, reloj 77; 93 cargas terminadas y residente intacto | `original_boot/evidence/run20_video/` |
| Movimiento dentro del partido | Derecha cambia el objetivo y la orientación al valor exacto de la tabla original; actor humano vinculado a P1 | `boot_analysis/input_injection/runtime_run21_match_direction.json` |
| Acción dentro del partido | A entra en la rutina original con selector 1, actor 3 y cadena de llamada humana verificadas | `boot_analysis/input_injection/runtime_run21_action_a_verification.json` |

Cada informe distingue análisis estático, pruebas de host, compilación y ejecución real del binario SH-2. La pantalla de título del proyecto gráfico es una prueba de carga y dibujo; el recorrido del motor original se registra por separado.

## Empezar

Para comprobar la integridad del código y los contratos de host, basta con Python 3.10 o posterior y un compilador C:

```sh
python3 tools/check_sources.py
```

Para reconstruir los discos, sigue [RECUPERAR.md](docs/RECUPERAR.md). El repositorio incluye scripts que validan tus archivos, preparan el SDK y extraen los recursos necesarios. Las ROM, BIOS, el SDK distribuido y los discos que contienen recursos del juego son entradas o salidas locales y están excluidos de Git.

## Organización

| Directorio | Contenido |
|---|---|
| `native_cd_r03/original_boot/` | Lanzador del programa original, kernel residente, parches comprobados y servicios nativos |
| `native_cd_r03/runtime/` | Prueba gráfica con los importadores SH-2 originales |
| `native_cd_r03/asset_tools/` | Extracción, descifrado, lector de CD y contratos de servicios |
| `native_cd_r03/boot_analysis/` | Ingeniería inversa, reset, entrada, tablas, sonido y respaldo |
| `cd_environment/` | Preparación del SDK, compilación, creación del CD y lectura de estados |
| `intake_r02/`, `cd_analysis/` | Validación de archivos, análisis del truncado, catálogo y ABI de lectura |
| `research_hw/`, `research_prior/` | Procedencia, referencias y herramientas de análisis |
| `native_probe/`, `validation_r00/`, `docs/history/` | Primeras pruebas e historial conservado |
| `tools/`, `docs/` | Preparación de un checkout, verificación, estado y recuperación |

## Continuar el port

Lee primero [ESTADO.md](docs/ESTADO.md). La siguiente integración debe partir del último estado observado, mantener los límites de memoria y conservar el disco y los manifiestos de cada ejecución antes de reconstruir. Los servicios todavía no implementados terminan en una trampa registrada para identificar la dependencia real.

La documentación de las revisiones antiguas se conserva como historial. El estado actual y sus enlaces a evidencia están en `docs/ESTADO.md`; un README antiguo puede describir una limitación ya resuelta.

## Procedencia

Se conservan las licencias y los avisos de los componentes de MAME, Jo Engine, SAROO-STV y del proyecto de referencia de recompilación. Consulta [THIRD_PARTY.md](THIRD_PARTY.md). Este repositorio no contiene una licencia general que sustituya las condiciones de esos componentes o de los datos del juego.
