# Revisión de las salidas a BIOS

Esperar al final de las capturas. Ejecutar por separado para `cd_bios_retry2` y `saroo_bios`.

```bash
cd /workspace/scratch/925ea4057de6/v94
run=cd_bios_retry2
python3 -B bios_review_v94.py extract "$run"
```

El extractor lee el MP4 final, verifica su SHA-256 contra el recibo y escribe las dos imágenes en `/tmp/tecmo-v94-runs/${run}/review_frames/`. Usa dos procesos FFmpeg consecutivos, con un hilo para decodificar, filtrar y escribir. Compara los PNG ya existentes antes de reutilizarlos. Por defecto extrae el fotograma 0 y el último. Se puede seleccionar previamente otro fotograma del último segundo con `--offset-from-last 12`. El borrador `runtime/${run}/bios_pending.json` registra los índices y hashes con `reviewed: false`.

Abrir y revisar `initial_title.png` y `final_bios.png`. Solo tras reconocer respectivamente el título del juego y el reproductor de CD de Saturn, ejecutar con las observaciones que figuran en esas imágenes. Si uno de los dos no aparece, el borrador conserva el resultado pendiente.

```bash
python3 -B bios_review_v94.py attest "$run" --reviewer "$reviewer" \
    --title-observation "$title_observation" --bios-observation "$bios_observation"
```

El informe firmado identifica el nombre de la ejecución, el SHA-256 del recibo y del vídeo, el revisor, ambas observaciones, el destino visual y los índices y SHA-256 de los dos PNG. El auditor comprueba el SHA-256 de las imágenes y vuelve a confrontar sus píxeles RGB con los fotogramas del MP4.

```bash
python3 -B verify_final_runtime.py cd --bin-sha256 "$cd_pin" \
    --bios-run cd_bios_retry2 --title-idle-run cd_title_idle_retry1 \
    --bios-review runtime/cd_bios_retry2/bios_visual_review.json
python3 -B verify_final_runtime.py saroo --bin-sha256 "$saroo_pin" \
    --bios-review runtime/saroo_bios/bios_visual_review.json
```

Las identidades del BIN provienen del congelado final independiente de cada perfil. Quedan conservados los recibos de los intentos CD anteriores.
