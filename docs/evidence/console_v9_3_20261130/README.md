# Aceptación v9.3 — AE CD/MODE y AF SAROO

Fecha: 30 de noviembre de 2026. Estos informes corresponden a los discos
finales AE/AF, con las identidades de la [guía](../../CONSOLE_V9_3.md).
Son verificaciones de software y grabaciones de Mednafen. No son pruebas
de Saturn/MODE/SAROO físicos.

## Índice

| Área | Informe | Alcance |
| --- | --- | --- |
| Entrega AE | [release_acceptance_ae.json](release_acceptance_ae.json) | Aceptación del BIN AE exacto |
| Entrega AF | [release_acceptance_af.json](release_acceptance_af.json) | Aceptación del BIN AF exacto |
| Identidad AE | [identity_ae.json](identity_ae.json) | 27 capturas, procedencia, entradas y código residente |
| Identidad AF | [identity_af.json](identity_af.json) | 20 capturas independientes del perfil SAROO |
| Host | [host_gate.json](host_gate.json) | 52 grupos correctos, incluidas las seis familias añadidas al gate |
| Búsqueda general adicional | [host_discovery_with_missing_historical_fixture.txt](host_discovery_with_missing_historical_fixture.txt) | 213 correctas, 7 errores por fixture histórico ausente |
| Arranque comprimido | [boot_transport_comparison.md](boot_transport_comparison.md), [datos](boot_transport_comparison.json), [identidad](boot_transport_identity.json) | AA → AC, 84 cuadros de ahorro en LOADING; negro posterior de ese experimento sin cambio |
| Tablas auxiliares | [table_transport_comparison.md](table_transport_comparison.md), [datos](table_transport_comparison.json) | ACCT/CAPA, contenido y contadores propios |
| MOTION | [motion_transport_comparison.md](motion_transport_comparison.md), [intervalos](motion_intervals.json), [integridad](loading_integrity.json) | Petición AD → AE, fuente completa idéntica |
| MOTION en rutas finales | [motion_routes_memory.json](motion_routes_memory.json) | 547.512 bytes exactos y puntero correcto en seis estados |
| Audio | [audio_review.md](audio_review.md) | Demo larga y rutas breves, ambos perfiles |
| Demo AE | [tiempos](audio_ae/timing.json), [comportamiento](audio_ae/behavior.json), [controles](audio_ae/controls_behavior.json) | 27 + 16 comprobaciones y seis casos breves |
| Demo AF | [tiempos](audio_af/timing.json), [comportamiento](audio_af/behavior.json), [controles](audio_af/controls_behavior.json) | Auditoría propia SAROO con el mismo alcance |
| Comparación PCM | [audio_profiles_comparison.json](audio_profiles_comparison.json) | Períodos, recursos y límites de identidad de síntesis |
| Vídeo AE | [visual_ae/README.md](visual_ae/README.md) | Arranque, transiciones, presentación/saque y BIOS |
| Vídeo AF | [visual_af/README.md](visual_af/README.md) | Capturas propias SAROO; no confundir sus rivales/histórico con AE |
| P2 | [AE](ae_extra_p2_review.json), [AF](af_extra_p2_review.json) | Incorporación, selección doble y estado de partido |
| Nueva partida y cambio de equipo | [ae_extra_reentry_review.json](ae_extra_reentry_review.json) | Ruta adicional AE, no atribuida a AF |
| Timeout del selector | [ae_extra_timeout_review.json](ae_extra_timeout_review.json) | Ruta neutral AE dividida en dos continuaciones verificables |

Los archivos `controls_ae_*.json` y `controls_af_*.json` contienen los siete
casos por perfil: pause-enter, pause-hold, resume, title-menu, title-chord,
p2-join y dual-ready. Cada uno enlaza la auditoría de identidad de su propia
imagen. Los JSON visuales de BIOS verifican título inicial y reproductor de
CD final; no se afirma continuidad de memoria del juego después de reset.

## Procedencia y recuperación

El código de producción de esta entrega se cerró en `988662b`; el commit de
empaquetado posterior añade informes, documentación y el wrapper de entrega.
Las fuentes congeladas se contrastan con el commit completo al empaquetar.
Los manifiestos e inventarios originales de AE/AF no se reescriben.

Este directorio contiene evidencia compacta de texto. Los vídeos, WAV, MCA,
trazas y los freezes exactos se conservan por separado en el respaldo de
recuperación, con manifiesto de hashes relativo. Las rutas absolutas originales
de los recibos son procedencia histórica. El auditor actual resuelve esas
rutas directamente y no ofrece un mapa de relocalización: se restauran las
rutas originales o enlaces equivalentes verificados. Otra ubicación necesita
un adaptador de rutas y validación propia, sin alterar los recibos ni sus
hashes. La recuperación del bundle de fuentes no prueba esa relocalización.
Los scripts de análisis y la receta de rutas adicionales también se conservan.

La publicación del checkpoint en GitHub fue rechazada por la revisión
automática de autorización. El respaldo incluye un bundle incremental desde
`ee69ea8d067e82644ea250226f0c9de2ac742662` y un parche; no se da por hecho
que la rama remota ya contenga el resultado.

## Resultados negativos y correcciones conservados

1. Los helpers de las demos largas devuelven 1 por la comprobación conservadora
   `source_frame_count_exceeds_short_fresh_boot`; `resume_verified` permanece
   falso. La aceptación se sustenta en la auditoría independiente de 27
   condiciones y 16 de comportamiento por perfil. No se cambia el recibo para
   convertir ese resultado en un PASS del helper.
2. La búsqueda general de 220 pruebas conserva sus siete errores por ausencia
   del fixture antiguo de `test_payload_layout`. Los 52 grupos del gate actual
   pasan y los dos layouts enlazados finales se comprueban por separado.
3. La prueba aislada de tablas se corrigió para aportar el path del módulo
   `console` a su fixture ejecutado con runpy. No fue un cambio del juego.
4. El analizador de órdenes SG_DRV extrae el número de secuencia de los tres
   bits bajos del byte 2. Una revisión anterior usaba el byte 1. Se conserva
   la regresión del comando `020007…` y el registro de corrección bajo
   `audio_tools/ae/`; las herramientas AF usan esa corrección. La secuencia 0
   de la demo se comprueba de nuevo con el extractor corregido.
5. El campo auxiliar de puntero MOTION se corrigió a `0x060764f8`. La lectura
   anterior de `0x06076504` era de STDM1. El informe declara la corrección;
   la comparación byte a byte del recurso completo no dependía de ese campo.

Los 466.312 → 248.728 bytes de MOTION son bytes útiles copiados, sin relleno
de sectores. Los bytes físicos del FIFO son 466.944 → 251.904, o 228 → 123
sectores. Debe conservarse esta distinción al resumir los informes.

## Límites

No hay prueba física ni audición exhaustiva del repertorio. La demo conserva
enlaces de unos 129 ms de silencio digital. Persisten negros medidos y la
franja blanca de un cuadro previa al loader. La inspección del campo y del
marcador cubre el inicio de los partidos grabados; no todos los estadios ni
una partida completa de dos personas. La ausencia de coincidencias del diseño
LOADING se refiere a los vídeos analizados y al renderer conocido, y no es OCR
de todos los textos posibles.

No se trasladan recibos AA/AB/AC/AD ni los de v9.2 a las imágenes finales.
Las comparaciones históricas retienen sus identidades y sus limitaciones.
