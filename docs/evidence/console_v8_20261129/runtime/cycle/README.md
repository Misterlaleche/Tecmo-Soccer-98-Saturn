# Auditoría independiente del cierre de partida v8, build C

`close_report.json` pasa **321 de 321 comprobaciones**, con siete estados MCA.
Cada estado también pasa los **15 controles de `inspect_original.py`**, ejecutado
sobre una copia temporal que se elimina al terminar. Ningún emulador se ejecuta
durante esta auditoría y no se reescribe ningún recibo o estado histórico.

## Resultado observado

| Estado | Frames nativos | Reloj nativo | Escena / pantalla | Duración P1 / sesión |
|---|---:|---:|---|---:|
| `c_result3` | 20.720 | 20.778 | 5 / 0; captura `CONTINUE? 5` | 0 / 0 |
| `c_return20` | 21.907 | 21.969 | 0 / 0; regreso contabilizado | 19.878 / 19.881 |
| `c_return_visible3` | 22.073 | 22.134 | 1 / 0; fase de carga 4 | 19.878 / 19.881 |
| `c_return_menu5` | 22.342 | 22.404 | 1 / 0; título `PRESS START BUTTON` | 19.878 / 19.881 |
| `c_closed_title_start3` | 22.476 | 22.539 | 1 / 1; menú por START manual | 19.878 / 19.881 |
| `c_postmatch_attract30` | 23.695 | 23.760 | 3 / 0; rama de demostración | 19.878 / 19.881 |
| `c_postmatch_attract5` | 23.982 | 24.048 | 3 / 0; cartel visible de demostración | 19.878 / 19.881 |

Las dos ramas parten de `c_return20`. La rama del título pasa por
`c_return_visible3` y `c_return_menu5` antes del START manual; la otra pasa por
`c_postmatch_attract30` antes de `c_postmatch_attract5`. El parentesco se contrasta
con los hashes reales de los MCA y con los recibos de reanudación.

Se conserva un único `new_games=1`, `starts=[1,0]` y, tras el cierre,
`scene_returns=1`. Monedas, créditos, remanentes, continuaciones y errores siguen
a cero. Las preferencias son `[2,2,1,1,2,2,0,0]` y CRT `(4,-3)` en todos los
estados. El backup volátil y las marcas iniciales permanecen idénticos en todas
las continuaciones posteriores al cierre.

El agente auditor vio los PNG exactos de `CONTINUE? 5`, título, menú y el cartel
`TRADITION SYSTEM / EUROPE / PRESS START`. El script enlaza esas anotaciones con
sus hashes; no usa OCR ni deduce el contenido visible por el nombre de carpeta.

## Inferencia del cierre

Las marcas iniciales P1 y sesión valen 1.710 y no cambian. La suma de esas marcas
con las duraciones registradas da **21.588** para P1 y **21.591** para sesión:
ambas quedan dentro del intervalo observado `20.778..21.969`, separadas por tres
ticks. El máximo, mínimo y acumulado P1 coinciden en 19.878; el acumulado de sesión
y el global coinciden en 19.881. Se comprueban las llamadas originales `20`, `21`
y `01` en tres fragmentos breves contra el EPR verificado y todos los MCA, además
de la redirección real al servicio de timing del kernel C.

Estos instantes son **inferidos bajo el código auditado, reloj monótono sin
desbordamiento y ausencia de reinicios o reescrituras intermedias ocultas de las
marcas**. No existe un registro de llamadas o instrucciones del intervalo.
Los endpoints y contadores son coherentes con esos supuestos. Dos cierres
positivos con la misma marca requerirían al menos 38.136 ticks, por encima de los
totales observados; la marca P2 sin uso no explica un cierre dentro del intervalo.

Los ticks no se convierten a segundos. Se comprueba por separado que las
fracciones y contadores de reloj coinciden con el avance nativo para el número de
frames de cada arista. El contador de inicios del bloque estadístico sigue a cero
porque `timing_record_start_enabled=false`; el inicio aceptado real está en el
bloque de entrada nativa. No se aplica la ecuación histórica de créditos menos
inicios al modo consola.

## Reproducción

Conservar el build C, los siete directorios originales y el checkout de fuentes.
Los argumentos aceptan otras rutas. `--output` exige un archivo **nuevo**, fuera
del build y de las capturas. `--followup-run` se puede repetir para una rama o un
árbol completo; sus padres deben estar incluidos. Para comprobar solo el cierre,
omitir esos cinco argumentos.

```sh
python3 -B verify_console_close.py \
  --repo /ruta/al/repositorio \
  --build-dir /ruta/a/work/build_c \
  --before /ruta/a/work/c_result3 \
  --after /ruta/a/work/c_return20 \
  --followup-run /ruta/a/work/c_return_visible3 \
  --followup-run /ruta/a/work/c_return_menu5 \
  --followup-run /ruta/a/work/c_closed_title_start3 \
  --followup-run /ruta/a/work/c_postmatch_attract30 \
  --followup-run /ruta/a/work/c_postmatch_attract5 \
  --epr /ruta/a/epr20819.24 \
  --output /ruta/a/un/informe_nuevo.json
```

El control negativo invierte `--before` y `--after`: produjo salida **1**, resultado
`passed=false` y **12 controles fallidos** en `negative_reversed_report.json`.
Los mismos archivos de entrada se mantienen intactos. El negativo detecta tanto
la identidad de los endpoints como el parentesco, el tiempo inverso y la ausencia
del delta de cierre esperado.

## Límites

La auditoría empieza en `c_result3`; la procedencia anterior figura en su recibo,
pero no se recorre toda la partida anterior. Los pasos de ejecución sin vídeo
tienen evidencia de copia por hash y coherencia de contadores; sus límites
estimados con tiempo del host no equivalen a un recuento independiente de frames
ni prueban por sí mismos la exclusión de un arranque nuevo. Los pasos con vídeo
sí contrastan el número de frames registrado. Esta prueba cubre el caso P1 y el
build C exactos, sin demostrar dos jugadores, sesiones arbitrarias o Saturn
físico. La revisión no inició una ejecución adicional de Mednafen.
