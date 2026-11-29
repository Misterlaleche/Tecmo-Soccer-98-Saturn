# Evidencia de la carga de selección v7

Los informes principales son `baseline_verified_with_cold.json` (56
condiciones), `cap96_final_verified.json` (51) y
`combined_final_verified.json` (58). Conservan sus rutas originales como
proveniencia; la recuperación usa los hashes y las rutas nuevas como argumentos.

`measurement_artifact_index_v2.json` clasifica 31 capturas nuevas y conserva
la huella del índice anterior. Sus estados, vídeos, imágenes, recibos y trazas
están en el respaldo incremental. Se añade por separado el antecesor v6
`csct_cache_boot60`: son 32 estados distintos en total, no 32 capturas nuevas. Los
binarios de juego no se publican en Git. `build_cap96/` y `build_combined/`
contienen metadatos de builds congelados; las identidades también describen
archivos binarios y parches congelados disponibles en el respaldo.

`combined_right_acceptance.json`, `combined_confirm_acceptance.json` y
`combined_A_delivery_layers.json` establecen las pruebas limitadas de entrada.
`combined_field_video_diagnostic.json` identifica el saque inicial visible y
119 periodos/119 vueltas sin E/S nueva, sin atribuir un partido completo.

La revisión independiente tiene tres momentos, conservados sin sobrescribir:

- `independent_review/REVIEW.md`: código, host y control de 96 sectores.
- `independent_review/COMBINED_REVIEW.md`: transición combinada, Right y A.
- `independent_review/FIELD_REVIEW.md`: informe final, linaje y campo visible.

Los informes anteriores sin el sufijo `final` o sin `with_cold` conservan las
mediciones disponibles en su momento. Las menciones de pruebas pendientes en
ellos no sustituyen los suplementos posteriores. El control de rival distinto,
los observadores sin muestras y las miniaturas negras están clasificados como
tales, no como pruebas de carga equivalente o campo visible.

El contrato y las fuentes Sega están en `batch_review/`; el replay de los
recursos reales y las alternativas descartadas, en `lookup_review/`. El
informe `source_gate_before_final_reports.json` registra los 19 grupos de
fuente/host antes de añadir la documentación final; no es una prueba física.
Los verificadores publicables y sus argumentos se describen en
`TRACE_RECIPES.md` y bajo `native_cd_r03/original_boot/diagnostics/`.

`REVERIFY_ARCHIVE.md` describe la revalidación después de extraer el respaldo.
`relocated_recheck/verification.json` acredita la repetición de 56/51/58/18
condiciones con las lecturas de las raíces temporales originales denegadas.
No ejecuta de nuevo el emulador ni sustituye los recibos originales.

`source_gate_final.json` repite los 19 grupos con los ayudantes y documentación
finales; `final_helpers_replay.json` comprueba esos ayudantes y 108 condiciones
del replay C sobre la ISO combinada exacta.

`independent_review/STAGE_REVIEW.md` cierra la revisión del respaldo preparado:
32 estados distintos, 28 enlaces de reanudación, versiones exactas de los
observadores y dependencias verificadas contra el commit publicado. El
contenido preparado y los archivos comprimidos tienen verificaciones separadas.

`release_artifacts.json` y `delivery_packaging_verification.json` identifican
los dos archivos de entrega cerrados y guardados. Las identidades privadas de
descarga se conservan fuera del repositorio público.

`independent_review/PACKAGING_REVIEW.md` y `packaging_review.json` cierran
la revisión independiente de los archivos comprimidos: 29 comprobaciones y
los 1.261 miembros del XZ contrastados con el manifiesto.
