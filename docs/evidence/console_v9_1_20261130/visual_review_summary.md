# Revisión visual N y S

Revisadas 14 capturas con identidad BIN y vídeo verificada: 186 muestras visuales y 9877 regiones de rótulo, una por fotograma.

En las capturas revisadas, LOADING no aparece en attract, selector, cambios de equipo, transición a VIEW ni VIEW interactivo. Sí aparece después de aceptar VIEW y termina antes de la entrada al campo.

| Captura | Fotogramas | Muestras visuales | Coincidencias LOADING | Intervalo detectado del clip |
|---|---:|---:|---:|---|
| n_attract12 | 673 | 13 | 0 | — |
| n_attract20 | 1100 | 20 | 0 | — |
| n_select | 830 | 15 | 0 | — |
| n_hover | 387 | 8 | 0 | — |
| n_confirm | 825 | 15 | 0 | — |
| n_view_hover | 211 | 5 | 0 | — |
| n_match | 817 | 15 | 536 | 1.935–10.878 s |
| s_attract12 | 666 | 13 | 0 | — |
| s_attract20 | 1136 | 20 | 0 | — |
| s_select | 823 | 15 | 0 | — |
| s_hover | 427 | 9 | 0 | — |
| s_confirm | 916 | 17 | 0 | — |
| s_view_hover | 214 | 5 | 0 | — |
| s_match | 852 | 16 | 534 | 1.919–10.827 s |

Los recibos y contactos están en `visual_review_<tag>/`. Cada `review.json` conserva los hashes de run.json, vídeo y BIN, el origen de la continuación, los contadores y los comandos del análisis.

## Límites

- Muestras visuales cada 1,001 s, más el último fotograma. El barrido completo sólo reconoce el patrón amarillo observado en su posición fija; no es OCR general.
- Las esperas negras originales siguen visibles fuera de los dos ámbitos autorizados. No se afirma que desaparezcan ni se publica una duración exhaustiva.
- N muestra Brasil–Japón y S Brasil–Escocia: no se comparan tiempos como un ensayo controlado idéntico.
- Son vídeos de Mednafen, con sonido desactivado; el perfil S no constituye una prueba de SAROO físico.
- No se inició emulador, no se ejecutaron nuevas pruebas de código y no se modificaron fuentes de producción.

Artefactos de esta revisión: 11.69 MiB (límite solicitado: aproximadamente30 MB).
