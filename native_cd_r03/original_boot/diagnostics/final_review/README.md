# Revisión independiente de capturas

Estos scripts leen archivos congelados, recibos, estados MCA y vídeos existentes. No arrancan Mednafen ni cambian el juego.

`verify_chain.py` exige el inventario completo del freeze local, un BIN/CUE coincidente antes y después de cada captura, estados fuente sin mezcla y bytes exactos del kernel y runtime. También verifica los eventos realmente enviados a SDL y los contadores/errores nativos. Los archivos ausentes quedan **pending**; las contradicciones son **fail**. Un hash externo del BIN fija el candidato que se pretende revisar.

```sh
python3 verify_chain.py --build /ruta/work/build_j --work /ruta/work \
  --freeze /ruta/work/build_j/freeze_manifest.json --bin-sha256 HASH_DEL_CANDIDATO \
  --run j_cold35 --run j_return_menu5 --output /ruta/work/independent_review.json
```

Una captura sin vídeo sólo se admite con `--state-only NOMBRE`, y no obtiene aceptación visual. Una salida a BIOS sólo se admite con `--terminal-bios NOMBRE` y `--visual-review revisiones.json`. La revisión debe fijar el SHA del vídeo, identificar el título inicial y el reproductor CD final, nombrar al revisor y dar los hashes de ambos PNG. Esa rama termina la continuidad del juego: los bytes/counters de RAM después del reinicio pueden pertenecer a BIOS. No se exige que su PC esté en ROM.

`review_video.py VIDEO --out DIRECTORIO --start 16 --end 20 --step 0.1` mide todos los fotogramas usando sus PTS reales, escribe un CSV y extrae contactos. “Strict black” significa que ningún componente RGB supera12; “near black” permite hasta25 píxeles por encima de ese umbral. Son medidas descriptivas; hay que ver las imágenes para distinguir BIOS, Jo, SGL y carga CD. No se elimina ningún intervalo por una suposición de escena.

Pruebas del auditor: `python3 -m unittest -v test_verify_chain`. Sus16 casos usan datos sintéticos y prueban los rechazos, incluidos kernel cambiado, runtime cambiado, fuente equivocada, sustitución ISO por BIN, SDL fallido, ciclos y el límite terminal BIOS. Esas pruebas no son ejecución Saturn.

El primer uso real de esta reconstrucción detectó siete bytes alterados en `06000ff8..06000ffe` del candidatoH, pese a que llegó al título y no registró error. La auditoría conserva el fallo. El contrato de pila BIOS documenta la causa y los candidatos posteriores deben volver a pasar la comparación completa, sin excluir esos bytes.
