# Revisión del fundido y retorno visible tras el cierre

## Resultado y alcance

Los tres fotogramas negros observados coinciden con el fundido oscuro original durante lecturas de recursos. La continuación posterior del mismo BIN muestra **ENGLAND / SUPER COUNTER PASS / CREDIT 0**, con campo y jugadores. No se acredita una regresión de renderizado a partir de esos extremos negros. La revisión es solo de fuentes, estados y recibos existentes; no ejecutó el emulador ni modificó código, imágenes o RAM del juego.

BIN: `c4127690f727b2f5c946ec4e04c3c1eb669c5a04d96d1237f306542ebf31560f`. Informe v5, residente de 9.096 bytes inicializados. La comprobación directa de esta revisión tiene **63/63** condiciones aprobadas. Los detalles, hashes completos y condiciones están en `post_session_fade_review.json`.

## Lectura correcta de los registros

`VDP2.RawRegs` contiene palabras LE16. Los offsets son CLOFEN `0x110`, CLOFSL `0x112`, COAR `0x114`, COAG `0x116` y COAB `0x118`. El nivel original en `0x06096214` es **BE32**, una vez reconstruida la vista de WorkRAMH; no es W16. Las definiciones del SDK suministrado están en `jo/sega_saturn.h:410–414`; `vdp2.c:305–306,4357–4362` documenta/aplica el valor de color de nueve bits con signo.

En los tres estados negros, DisplayOn vale 1, TVMD `0x81c3`, CLOFEN `0x53`, CLOFSL 0 y RGB A `0x0100` (−256). El nivel original es `0x1000`; el setter original desplaza ese nivel cuatro bits y lo publica en las sombras SGL `0x060ffdd4/6/8`. Esas sombras concuerdan con los registros VDP2. En el partido visible y en la salida visible posterior, RGB A vale `0x01ff` (−1) y el nivel `0x1ff0`.

| Estado | Fase | Lecturas terminadas | Frames nativos | Nivel BE32 | COAR, igual G/B | Último recurso del registro |
|---|---:|---:|---:|---|---|---|
| `run42_match_video` | 5 | 91 | 14821 | `0x1ff0` | `0x01ff` | `MOTION.DAT` |
| `run49_demo_video` | 4 | 118 | 28864 | `0x1000` | `0x0100` | `MOTION.DAT` |
| `run51_demo_video` | 4 | 151 | 32504 | `0x1000` | `0x0100` | `REPLAY21.DAT` |
| `run52_demo_video` | 4 | 167 | 34572 | `0x1000` | `0x0100` | `CUP_CEL.DAT` |
| `run53_fade_07` | 5 | 179 | 35757 | `0x1ff0` | `0x01ff` | `REPLAY04.DAT` |
| `run53_visible_video` | 5 | 179 | 35834 | `0x1ff0` | `0x01ff` | `REPLAY04.DAT` |

## Qué estaba ejecutando el juego

- **run49_demo_video:** proceso principal 1, lectura de `MOTION.DAT` desde el retorno original `0x060078b2`. La marca de escena está a cero. No se atribuye ejecución a los punteros de guion antiguos ni a la pila guardada inactiva del proceso 7.
- **run51_demo_video:** proceso 7 dentro del opcode `24` en `0x06073d29`, argumento `0x15`, que carga `REPLAY21.DAT`. Los retornos presentes en la pila viva son `0x06016cc2` y `0x06017a30`. El siguiente byte del guion en `0x06073d2b` es `1b`, inicio del fundido de entrada.
- **run52_demo_video:** proceso 7 dentro del opcode `30` en `0x06073dcd`. Los retornos `0x0600892a` y `0x06017bcc` concuerdan con la lectura de `CUP_CEL.DAT`. La rutina original `0x0600891c` debe completar después `POL_CUP.DAT`. Al volver, el guion pasa por una espera de un tick y alcanza `1b` en `0x06073dd8`, espera al fundido, espera 65 ticks, vuelve a oscurecer y espera a completar ese fundido (`1d` en `0x06073dde`).

Se compararon los tramos originales pertinentes con el EPR verificado y con la RAM de las seis capturas. El proceso 7 está activo en las dos últimas lecturas; su SP guardado no se trata como un nuevo frame suspendido. Las coincidencias de pila usadas son palabras de la pila viva.

El guion ofrece un orden y esperas de planificador finitas, pero no garantiza cuántos segundos reales tarda el CD. Una captura al final de cada tres segundos puede saltarse una ventana visible corta.

## Salida visible acreditada

`run53_visible_video` continúa exactamente la MCA de `run53_fade_07` y añade **77 frames nativos**, iguales a los 77 frames de vídeo registrados. Ambas tienen DisplayOn 1, RGB `0x01ff` y nivel `0x1ff0`. La captura mantiene fase 5, error 0, **179 lecturas terminadas y 174 ajustes RTC**. Los informes existentes de residente y RTC tienen 13/13 condiciones aprobadas cada uno y apuntan al hash de la MCA examinada.

MCA de 07: `8d0601fc922cfe41907745a884aa78307bb0db2c77e6b610ffc12b3d7b9364f0`.

MCA visible: `cfe810a88d65a4a558db535c5879262048bff45d728c9a82cbcf06f07a11fe5c`.

PNG visible: `190bda71b8c75d5889ea5e411377fdb71c2d4fcb7b73e60c202b039c097f6645`. Se inspeccionó visualmente `/dev/shm/tecmo_action_edges_evidence/rebuilt/run53_visible_video/frame.png`: aparecen ENGLAND, SUPER COUNTER PASS, el estadio/campo, jugadores y CREDIT 0. El JSON conserva el enlace de recibos y hashes desde `run52_demo_video` hasta esta salida visible; no se deduce una imagen de los registros solamente.

## Diagnóstico temporal excluido

`post_session_fade_sampling.json` está expresamente marcado `diagnostic_valid=false`: aquel lector temporal usó un ancho de 16 bits y offsets `0x1b0…0x1b8` equivocados. Sus campos `condition_met` y `selected_source` no se usan como veredicto. Esto afecta a aquel lector de diagnóstico, no a los estados, los recibos de ejecución ni los verificadores de CD. La revisión presente utiliza los offsets y el ancho correctos.

La condición útil de observación para este perfil es DisplayOn 1, CLOFEN `0x53`, CLOFSL 0, los tres colores distintos de `0x0100` y BE32[`0x06096214`] mayor que `0x1000`. Detecta una salida candidata del oscuro; la visibilidad se acredita con el PNG/vídeo, como aquí.

## Límites

Esta evidencia explica los extremos negros examinados y demuestra una salida visible posterior con el mismo BIN. No certifica todos los ciclos futuros del attract, la latencia de carga en Saturn física ni el audio: estas capturas se hicieron con sonido desactivado. No incorpora ninguna atribución nueva de acciones de botones. Los estados intermedios se usaron solo para verificar la cadena de recibos/hashes; no se afirma haber analizado sus registros de vídeo.
