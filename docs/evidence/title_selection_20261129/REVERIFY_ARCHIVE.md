# Revalidación desde otra ubicación

Conservar cada directorio de captura con su nombre, y sus ficheros hermanos
`NOMBRE_live.jsonl` y `NOMBRE_live_meta.json`. No alterar recibos ni hashes históricos. Las rutas
antiguas dentro de los recibos identifican la ejecución original; el inspector
lee los MCA desde la ubicación nueva y contrasta sus hashes.

Los tres builds congelados necesitan `game.bin`, `game.iso`,
`payload_manifest.json`, `build/kernel.bin`, `build/kernel.elf` y los recursos
de `cd/` usados por la comparación. Para repetir la ejecución se requiere además
el CUE exacto y la BIOS/injector identificados en los recibos. La revalidación
siguiente no ejecuta el emulador.

```sh
TWC_REPO=/ruta/restaurada/al/repositorio
TWC_TRACE=/ruta/restaurada/a/las/capturas_y_logs
TWC_B=/ruta/restaurada/a/build_b
TWC_CAP96=/ruta/restaurada/a/build_cap96
TWC_COMBINED=/ruta/restaurada/a/build_combined
TWC_EPR=/ruta/restaurada/a/epr20819.24
TWC_RECHECK=/ruta/nueva/a/resultados_de_revalidacion
mkdir "$TWC_RECHECK"

python3 "$TWC_TRACE/analyze_transition.py" \
  --repo "$TWC_REPO" --build-dir "$TWC_B" \
  --source-run "$TWC_TRACE/title_ready_video" \
  --segment-run "$TWC_TRACE/title_to_selector_b14" \
  --segment-run "$TWC_TRACE/title_to_selector_b_finish5" \
  --epr "$TWC_EPR" --batch-sectors 32 \
  --cold-trace "$TWC_TRACE/fresh_title35_live.jsonl" \
  --cold-trace "$TWC_TRACE/b_title_boundary2_live.jsonl" \
  --right-acceptance "$TWC_TRACE/b_selector_right_acceptance.json" \
  --output "$TWC_RECHECK/baseline.json"

python3 "$TWC_TRACE/analyze_transition.py" \
  --repo "$TWC_REPO" --build-dir "$TWC_CAP96" \
  --source-run "$TWC_TRACE/cap96_title_ready_video" \
  --segment-run "$TWC_TRACE/cap96_aligned_to_selector12" \
  --segment-run "$TWC_TRACE/cap96_aligned_to_selector_finish5" \
  --epr "$TWC_EPR" --batch-sectors 96 \
  --cold-trace "$TWC_TRACE/cap96_fresh35_live.jsonl" \
  --compare "$TWC_RECHECK/baseline.json" \
  --output "$TWC_RECHECK/cap96.json"

python3 "$TWC_TRACE/analyze_transition.py" \
  --repo "$TWC_REPO" --build-dir "$TWC_COMBINED" \
  --source-run "$TWC_TRACE/combined_title_ready_video" \
  --segment-run "$TWC_TRACE/combined_aligned_to_selector12" \
  --segment-run "$TWC_TRACE/combined_aligned_to_selector_finish5" \
  --epr "$TWC_EPR" --batch-sectors 96 \
  --cold-trace "$TWC_TRACE/combined_fresh35_live.jsonl" \
  --cold-trace "$TWC_TRACE/combined_title_boundary2_checked_live.jsonl" \
  --right-acceptance "$TWC_TRACE/combined_right_acceptance.json" \
  --compare "$TWC_RECHECK/baseline.json" \
  --output "$TWC_RECHECK/combined.json"

python3 "$TWC_TRACE/verify_team_confirm_20.py" --repo "$TWC_REPO" \
  "$TWC_TRACE/combined_selector_right_video" \
  "$TWC_TRACE/combined_confirm_a1" \
  --boot "$TWC_COMBINED" --epr "$TWC_EPR" \
  --output "$TWC_RECHECK/confirm_A.json"
```

Resultados esperados: baseline **56** comprobaciones / **972** periodos;
cap96 **51** / **880**; combinado **58** / **794**; confirmación A **18**.
Los JSON regenerados contienen las rutas nuevas, por lo que no se afirma que
sus hashes completos coincidan con los informes históricos. No reemplazar esos
informes. Los hashes del residente, disco, EPR, MCA, recursos y logs, la cadena,
los contadores, la equivalencia y las comprobaciones sí deben conservarse.

Para la rama A que observa todas las capas, repetir el último comando usando
`combined_confirm_a_layers3` como estado posterior y otro output nuevo.
Su resultado esperado es **18** comprobaciones, **165** periodos nativos,
**123** llamadas de contador y **42** periodos de la espera posterior.

La ventana visible de campo es
`combined_field_load15` → `combined_field_video`: **119** periodos nativos y
**119** vueltas originales, cero comandos/lecturas CD nuevos. El PNG real muestra
JPN–USA 0–0, TIME 90 y el indicador 1. El actor humano 10 está en la espera
original del saque: este alcance es entrada al campo/saque, no partido completo.
