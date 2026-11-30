# Comprobación de las imágenes finales

Ejecutar en serie para cada etiqueta `cd` y `saroo`. Cada ruta arranca desde el CUE de `/tmp/tecmo-v94-runs/build_${tag}_raw` y solo admite estados de la misma imagen. Estos comandos de captura crean material nuevo y conservan los intentos previos.

```bash
cd /workspace/scratch/925ea4057de6/v94
tag=cd
python3 capture_final_v94.py "$tag" flow
python3 capture_final_v94.py "$tag" controls
python3 capture_p2_v94.py "$tag"
python3 capture_final_v94.py "$tag" demo_exit
python3 capture_final_v94.py "$tag" video
```

La ruta P2 reutiliza el caso de v9.3. Comienza en el partido de P1 alcanzado desde el título, registra START del segundo mando, comprueba la máscara de jugadores 3 y confirma la selección hasta identificar la tarea nativa de partido. La incorporación no mide el movimiento independiente de dos actores. La prueba `demo_exit` cubre una salida breve de la demo con START.

Revisar el principio y el final de `${tag}_bios/capture.mp4`. Conservar los dos PNG exactos en `${tag}_bios/review_frames/`. El JSON sigue el ejemplo `docs/evidence/console_v9_3_20261130/visual_ae/bios_visual_review.json`, con las rutas, índices de fotograma, SHA-256, revisor y observaciones de esta grabación. Usar el fotograma 0 y uno del último segundo. El verificador decodifica de nuevo ambos fotogramas y compara cada píxel con el PNG. La salida a BIOS termina la continuidad del juego.

```bash
python3 verify_final_runtime.py "$tag" --bin-sha256 "$pin" --bios-review "$review"
```

Asignar `pin` al SHA-256 publicado por el congelado exacto y `review` al JSON recién revisado. La verificación puede ejecutarse durante las capturas sin `--bios-review`. Los informes derivados `runtime/${tag}/identity.json` y `runtime/${tag}/runtime_index.json` se actualizan con cada ejecución. El código de salida 0 significa que todas las comprobaciones del índice pasaron, 1 indica una contradicción y 2 indica evidencia pendiente.

El índice verifica la cadena de estados, scripts de entrada, imagen raw del programa, bytes de código en RAM, transiciones de escena y tarea, pausa/reanudación, P2, MOTION completo en selección y partido, PCM y estado de las secuencias de audio. Los vídeos fríos y de las tres transiciones quedan vinculados a la imagen. La presencia de la franja, la ausencia de superposiciones y los tiempos de carga se determinan en la revisión visual correspondiente. El índice solo acredita emulación.
