# Audio v9.2 V/W — revisión independiente final

**Pasan las comprobaciones de integridad y contadores de las 14 grabaciones revisadas: siete de V y siete de W. Los diez MOV contienen PCM idéntico, byte a byte, al WAV de su misma ejecución.**

V corresponde a CD/MODE y W a SAROO. Son las nuevas cadenas de audio del mismo disco exacto de cada perfil; el revisor no ejecutó Mednafen. Los resultados no incluyen escucha, comparación musical ni prueba física.

| Escena / captura | V: duración PCM | W: duración PCM | Resultado observado |
|---|---:|---:|---|
| Título | 2.852812 s | 2.719342 s | Silencio digital; WAV/MOV idénticos |
| Selector | 3.286576 s | 3.203197 s | PCM variable; WAV/MOV idénticos |
| Partido | 2.936281 s | 3.036372 s | PCM variable; WAV/MOV idénticos |
| Pausa | 3.103084 s | 3.103107 s | PCM variable; WAV/MOV idénticos |
| Pausa prolongada | 22.489138 s | 22.655964 s | PCM variable sostenido; sólo WAV |
| Resume | 2.569229 s | 2.652676 s | PCM variable; WAV/MOV idénticos |
| Regreso al título | 6.790159 s | 6.656689 s | PCM inicial y cola final de silencio; sólo WAV |

## Pausa y regreso

En las dos pausas prolongadas, el reloj nativo y el bloque del puente SMPC de sonido permanecen iguales entre sus extremos, mientras avanzan los frames y continúa PCM variable. La RAM SCSP cambia, algo compatible con sonido ya programado; no se exigió que se congelara.

En el regreso de V, los últimos **5,597256 s** son ceros exactos desde **1,192902 s** de grabación. En W, los últimos **5,476077 s** son ceros exactos desde **1,180612 s**. Los dos estados finales tienen scene=1, match_active=0, screen=0 y players=0. Estos tramos no muestran PCM persistente durante la cola final observada; no se atribuye significado musical a la transición.

## Integridad y límites

Se han contrastado CUE/BIN/BIOS, recibos, MCA, kernel y manifiesto; se ha decodificado todo el PCM del MOV a little-endian, sin remuestreo, y se ha comparado con todos los bytes WAV. En los diez AV, el avance de frames nativos coincide además con los frames de vídeo contados. Las cuatro capturas sólo WAV mantienen comprobaciones de estado, sin ese recuento audiovisual independiente.

Los canales son idénticos en las 14 grabaciones. No hay muestras en los límites finales de PCM16; esto no descarta saturación anterior en la mezcla. El silencio del título se presenta como observación exacta del intervalo, no como defecto de música. No se ha realizado escucha ni comparación arcade, y no se acredita audio de Saturn físico.

## Evidencia reproducible

`independent_audio_vw_summary.json` incluye los 14 hashes de informes, grabaciones/PCM, métricas y fuentes; cada *_independent_audio.json conserva el detalle de la comparación y continuidad. Los dos *_return_title_pcm_tail.json contienen medidas por segundo y la cola final exacta. `review_audio_v92.py` y `review_return_tail.py` sólo leen entradas y escriben su informe solicitado. Nueve casos focales sintéticos del revisor pasaron tras RED; no ejecutaron emulador.

BIN V: e1d9cde6fbc3a550cdccb54feb522ed22f6ca02f524e22c97fc35fe54a71909d

BIN W: f7122de00b200061e7125c4063dde86909891e9795e8fe8e2ac4ade1aabc2f2b
