# Verificación v9.1 — CD/MODE N y SAROO S

Esta evidencia corresponde a las dos imágenes nuevas de carga acotada. Los
hashes y límites están en [n_s_integration_review.json](n_s_integration_review.json)
y el dictamen independiente en [review.md](review.md).

| Comprobación | CD/MODE N | SAROO S |
| --- | --- | --- |
| Identidad y continuidad de capturas | [17 ejecuciones válidas](identity_n.json) | [17 ejecuciones válidas](identity_s.json) |
| Reglas de carga | [19 condiciones](loading_scope_n.json) | [19 condiciones](loading_scope_s.json) |
| Controles | 6 casos válidos | 6 casos válidos |
| Aceptación | [N](release_acceptance_n.json) | [S](release_acceptance_s.json) |

Los 34 vídeos son nuevos y cada continuación conserva el disco y estado de su
propio perfil. Hay 16 estados nativos y una salida terminal a BIOS por imagen;
la BIOS no se presenta como continuidad del kernel del juego. Los contadores
del renderer permanecen en una única activación después del arranque durante
attract, selector y VIEW; suben a dos al entrar al partido individual y a tres
al preparar el partido con P2. Los regresos al título no los incrementan.

La [revisión visual](visual_review_summary.md) inspeccionó 186 muestras y la
región fija del rótulo en 9.877 fotogramas de 14 clips. Las doce secuencias
excluidas suman 8.208 fotogramas sin coincidencias del patrón. Es un detector
acotado, no OCR general. Los contadores acumulados corroboran la ausencia de
activaciones entre las muestras. [boot_visual_review.json](boot_visual_review.json)
registra la revisión adicional de ambos arranques; los informes BIOS conservan
los hashes de las imágenes inicial y final inspeccionadas.

Las 41 familias de contratos host pasan; se conservan en
[source_host_gate.json](source_host_gate.json). Los contratos de fuente,
guardas de payload, ABI SH-2, layouts, capacidad y errores se validaron también
por separado. Hay 98 fuentes comunes y un header derivado propio de cada perfil.
Los límites no se amplían: kernel N06003d00/S06003cfc y runtime002f7000.

## Límites

Las capturas de esta revisión usan Mednafen con sonido desactivado. No se ha
probado Saturn/MODE o SAROO físicos, una sesión nueva completa de dos jugadores
hasta el resultado final, ni los tiempos reales de CD. Las mejoras de recursos
que ya existían se conservan; esta revisión no publica porcentajes nuevos de
velocidad. N y S tienen rivales diferentes y no son un ensayo comparativo de
rendimiento. Las rondas posteriores y el caso de P2 durante el fundido de VIEW
se cubren por contratos de fuente/host, sin una captura específica nueva.

Los MP4, estados MCA, inputs, recibos originales y freezes completos se incluyen
en el paquete de entrega. El repositorio conserva sólo las fuentes y evidencia
textual compacta. Las rutas absolutas de los recibos son las de la ejecución
original; los manifiestos del ZIP permiten comprobar sus bytes tras extraerlo.
