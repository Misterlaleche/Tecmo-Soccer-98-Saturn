# Sesiones sucesivas, P2 y audio — 29 de noviembre de 2026

## Resultado y candidato utilizado

La misma imagen v5 vuelve a aceptar una segunda partida de P1, conserva el
historial de la primera y acumula correctamente el segundo cierre. Una rama
independiente del estado original también acepta moneda/START de P2, muestra
su selección, responde a derecha y confirma Argentina con A antes del timeout.

No se ha recompilado ni modificado el programa, el kernel o el disco nativo.
El BIN sigue siendo
`c4127690f727b2f5c946ec4e04c3c1eb669c5a04d96d1237f306542ebf31560f`;
el kernel conserva sus 9.096 bytes. El trabajo añade herramientas de captura,
verificación y configuración del emulador, además de evidencia nueva.

La prueba original de arranque, selección, partido, cierre y regreso visible a
la demostración continúa conservada en el paquete de 32 estados. Su archivo
es `TecmoWorldCup98_v5_Evidencia_20261129.tar.xz`, SHA-256
`7373b78529a1ece712c0b5a737b48248be9f72d2e86e5c594f33e8278ae2aba1`.

## Segunda partida de P1

La continuación empieza en el `run53_visible_video` original, cuyo MCA tiene
SHA-256 `cfe810a88d65a4a558db535c5879262048bff45d728c9a82cbcf06f07a11fe5c`.
`repeat_start` pasa 16 comprobaciones del verificador de diferencias: exactamente
una moneda y un START nuevos, sin actividad P2/continue y sin borrar duraciones.
Los contadores de monedas e inicios P1 pasan de uno a dos; los créditos quedan
en cero y las nuevas marcas de inicio son 36.312.

`repeat_match_picture` conserva PNG/MP4 del juego original: Brasil–Escocia,
0–0, TIME 25 y marcador de jugador 1. Es una continuación breve del estado
`repeat_match`; la prueba de cierre usa otra continuación directa de ese mismo
estado, `repeat_late` → `repeat_close`.

| Dato de tiempo, en ticks del reloj nativo | Antes del segundo cierre | Aumento observado | Después |
|---|---:|---:|---:|
| Duración acumulada de jugadores | 18.375 | 18.708 | 37.083 |
| Duración acumulada de sesión | 18.381 | 18.711 | 37.092 |
| Máxima duración de jugador | 18.375 | 333 | 18.708 |
| Mínima duración de jugador | 18.375 | 0 | 18.375 |

El cierre pasa **22 comprobaciones**, sin cambios en moneda, START o créditos
durante la pareja final. El total global de sesión coincide con 37.092. El
estado final, MCA
`6cd55caf32c23a890ac5309903bd79b3b80a683c39a8f2a8a3ef1d9d78efdd99`,
conserva fase 5, cero errores, 228 lecturas y 223 ajustes RTC; la comprobación
RTC pasa sus 13 condiciones.

El verificador reconstruye condicionalmente los relojes de cierre 55.020 y
55.023, a partir de marcas y diferencias acumuladas. Son inferencias bajo el
modelo de código auditado, no una traza de llamadas. La muestra tardía permite
descartar dos cierres positivos dentro de esa pareja. No se atribuye a este
segundo cierre una captura nueva del regreso a la demostración.

## Selección de P2

La rama P2 parte por separado del mismo `run53_visible_video`, no del cierre
de la segunda partida P1. La entrada se entrega mediante eventos SDL normales;
no se modifica la RAM del juego.

- `p2_coin_start` cambia monedas `[1,0]` a `[1,1]`, inicios `[1,0]` a `[1,1]`
  y créditos concedidos de uno a dos. El crédito disponible sigue en cero y
  el jugador seleccionado pasa a P2. Residente y RTC pasan 13 condiciones cada uno.
- `p2_team_select_visible` conserva PNG/MP4 de TEAM SELECT 09, indicador azul
  2P sobre Argentina y CREDIT 0.
- La rama `p2_right` cambia el equipo P2 de 3 a 0 y el cursor de `[4,0]` a
  `[1,0]`; conserva equipo P1, selección de P2 y contabilidad.
- La rama hermana `p2_a_confirm` pasa **19 condiciones** de confirmación con
  temporizador todavía positivo. La prueba distingue confirmación por A de
  una salida por tiempo agotado.

Pasan los cinco casos del arnés: el positivo y los rechazos esperados por
jugador incorrecto, equipo incorrecto, dirección presentada como confirmación
y cadena invertida. También pasa la regresión P1 predeterminada, con 17
condiciones sobre la pareja histórica `run17_menu_ready` → `run17_a_early` y
sus entradas originales verificadas.

El perfil de teclado P2 y su auditoría están en
[P2_REVALIDATION_20261129.md](../native_cd_r03/boot_analysis/input_injection/P2_REVALIDATION_20261129.md).
Esto demuestra inicio y selección de P2; no un partido P2 completo ni juego
simultáneo de dos personas.

## Capturas, audio y configuración

La captura extendida admite `--audio` durante 1–180 segundos de tiempo de host.
Registra PCM sin crear una película larga. El tramo `repeat_match` conserva
96,1627 segundos de PCM variable y `repeat_close`, 119,9031 segundos. La duración
emulada puede superar la espera de host: se sustituyó la cota incorrecta basada
en esa espera por un límite explícito de recursos de 128 MiB de PCM.

Los recibos se conservan antes de analizar el WAV, incluso si el análisis falla.
Silencio válido, señal variable y corrección musical son categorías distintas.
No se certifican aquí música, voces, efectos, sincronía audiovisual o sonido
en Saturn física.

Los capturadores rechazan destinos dentro del estado fuente, alias que vuelven
a él, redirecciones de escritura en configuraciones posteriores y plantillas
de nombres ajenas al perfil conocido. P2 rechaza configuraciones/argumentos
que alteren sus controles auditados. Las configuraciones usadas en las nuevas
capturas se vuelven a auditar sin cambiar sus recibos originales.

En las capturas largas sin vídeo, `resume_verified` conserva el significado
histórico de consistencia de identidad y contadores. El cálculo a partir de
segundos de host es una **heurística**, sin conteo independiente de frames,
y no prueba por sí solo que se excluyera un arranque nuevo. El recibo lo declara
expresamente. Las afirmaciones de partida y contabilidad se sustentan además
en los verificadores del estado, historial no nulo y relación exacta de padres.

## Verificación de las herramientas

| Grupo | Resultado |
|---|---:|
| Contratos de fuente y host de `tools/check_sources.py` | 15 grupos aprobados |
| Captura extendida de audio | 12 pruebas |
| Destinos y configuraciones de captura | 6 pruebas |
| Diferencias entre sesiones | 23 pruebas |
| Perfil P2 y cola SDL real | 27 pruebas, sin omisiones |
| Casos históricos de inferencia temporal | 11 casos |

Las cuatro filas de pruebas de captura/sesiones/P2 suman 68 métodos de host;
las tres primeras de ellas ya están incluidas en los 15 grupos generales.
No se suman como ejecuciones de Saturn. La revisión independiente no dejó
bloqueos críticos o importantes dentro del alcance de estas herramientas.
Los resultados estructurados se publican en
[session_coverage_20261129](evidence/session_coverage_20261129/summary.json).

## Conservación y siguiente punto

El reinicio intermedio perdió los nuevos estados temporales anteriores
`run55`–`run63` y la primera rama P2. Sus observaciones y notas de recuperación
siguen siendo históricas; no se han reconstruido sus binarios ni convertido
resultados pendientes en aprobados. Las pruebas descritas arriba son ejecuciones
nuevas, con sus propios hashes.

El suplemento reúne **12 estados nuevos y una copia de su padre histórico**,
recibos, configuraciones, registros SDL, WAV, dos vistas PNG/MP4 e informes con
controles negativos. El índice usa rutas relativas y los recibos se mantienen
intactos. El código se conserva en GitHub; el build nativo exacto se recupera
desde el archivo padre de 32 estados.

Se conserva por separado dentro del suplemento una pequeña pareja histórica
v4 para repetir la regresión P1. No forma parte de los 13 estados v5 del índice.
El archivo nuevo es `TecmoWorldCup98_v5_Sesiones_P2_Evidencia_20261129.tar.xz`,
49.804.328 bytes, con SHA-256
`3ec6168f25bd1cb0af985977486f6f4580404d6f83d6dacb39f7cf0f78109623`.
Sus 207 miembros se han leído de nuevo y verificado. Las identidades de los
tres entregables están en [artifacts.json](evidence/session_coverage_20261129/artifacts.json).

Quedan por verificar Saturn/MODE físico, persistencia entre arranques,
continuaciones y modos adicionales, partido completo P2, juego simultáneo y
atribución completa de acciones futbolísticas. No es necesario crear otro BIN
para conservar esta ampliación de evidencia del candidato v5.
