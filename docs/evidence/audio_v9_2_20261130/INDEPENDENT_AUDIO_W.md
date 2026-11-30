# Audio W: comprobación independiente

**Resultado: las seis grabaciones revisadas conservan identidad y consistencia de estado; los cinco MOV tienen PCM idéntico byte a byte a sus WAV.**

| Captura | Duración PCM | Muestras/canal | Señal | WAV/MOV exacto |
|---|---:|---:|---|---|
| w_title_av | 2.719342 s | 119923 | digital_silence | Sí |
| w_selector_av | 3.203197 s | 141261 | varying_pcm | Sí |
| w_match_av | 3.036372 s | 133904 | varying_pcm | Sí |
| w_pause_av | 3.103107 s | 136847 | varying_pcm | Sí |
| w_pause_hold | 22.655964 s | 999128 | varying_pcm | No hay MOV |
| w_resume_av | 2.652676 s | 116983 | varying_pcm | Sí |

El título contiene silencio digital durante la ventana grabada. Selector, partido, pausa y Resume contienen PCM variable en todas sus ventanas de 100 ms. No se atribuye significado musical ni se ha realizado escucha.

Los dos canales son idénticos en las seis capturas. No hay muestras en los límites finales de PCM16; eso no descarta saturación previa en la mezcla. El tramo largo de pausa mantiene el reloj nativo y el bloque del puente SMPC de sonido; la RAM SCSP puede seguir evolucionando.

Cada JSON individual conserva hashes de grabación/PCM/MCA/disco/manifiesto, comparación íntegra WAV/MOV y observaciones de contador. Los casos con MOV tienen una cota de edad del checkpoint basada en frames contados; el WAV-only pause-hold no tiene ese recuento independiente. La validación de escena completa y el hardware son ámbitos separados.

Revisor: review_audio_v92.py. Nueve casos focales de host, con fixtures WAV/MOV/MCA, pasaron después de RED; no ejecutaron emulador. La auditoría real tampoco lanzó Mednafen.
