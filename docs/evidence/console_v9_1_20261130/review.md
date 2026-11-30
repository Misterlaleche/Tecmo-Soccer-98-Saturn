# Revisión independiente N / S

## Dictamen

**Fuentes y artefactos N/S aptos para completar la aceptación y el empaquetado. No quedan hallazgos Critical, Important ni Minor pendientes en el alcance revisado.** La aceptación visual y las pruebas de hardware corresponden a ejecuciones separadas; este revisor no inició ningún emulador ni probó hardware físico.

Revisión contra el base `739b2091639f166dbb0a0d6f65d7b702f6f81a2e`, utilizando los freezes inmutables `build_n` y `build_s`. No se modificaron fuentes, índice, HEAD ni artefactos de build.

| Imagen | Perfil | SHA-256 del BIN |
|---|---|---|
| N | CD_MODE | `77025c5922c4696af13871fc15bb760ed4da27ff78d6cda3825cd2541aa11851` |
| S | SAROO | `37b8af9afdd7952e33d9afb0b7a90bee1fb0bf754a547d5aea91d3024bd4e20f` |

## Hallazgo corregido

**Minor, resuelto — sustitución del nombre en CUE.** La versión inicial validaba el `FILE` real pero sustituía la primera coincidencia textual, que podía estar dentro de `REM FILE "game.bin" BINARY`. Reproduje una exportación validada cuyo CUE seguía apuntando a un BIN inexistente tras el cambio de nombre. La sustitución anclada actual en `tools/package_console_release.py:149` modifica el mismo `FILE` que se valida. El caso REM queda cubierto por la prueba de distribución nominal; los 21 casos actuales del empaquetador pasan.

## Verificaciones funcionales

- **Alcance de LOADING.** `console/console_runtime.c:92`, `:104`, `:114` y `:138` conceden permiso únicamente al arranque inicial y a la preparación confirmada de partido. Una lectura, una pantalla negra o un caller antiguo no lo conceden. Los modos 1/2 cancelan el permiso antes de entrar en selector/VIEW; el cambio de escena o el primer fade-in posterior a la presentación lo cierran. El estado sigue siendo de 32 bytes: `loading_scope` reutiliza el campo de offset 20. El decodificador de diagnósticos distingue N/S de los históricos M.
- **Hooks y ABI.** Inventarié los consumidores de los cinco pools en el EPR original verificado. En ambos PROGRAM finales, `6d78`, `8068`, `82c8` y `84f0` apuntan al wrapper de modo; `890c` apunta al de VIEW. La inspección del SH2 enlazado confirma tail jumps que conservan el modo en R4 y los cinco argumentos de VIEW, incluidos SP, PR y el quinto argumento en pila. El NOP de estadísticas en `582a..5830` se verifica antes de reutilizar su pool.
- **Capacidad de destino.** La simplificación de `kernel.c:227` es equivalente al base para las **536.870.912 direcciones físicas** en cada perfil `console=0/1`, más 248 límites y aliases por perfil. La resta unsigned no admite direcciones inferiores a SCSP; la máscara conserva exactamente las tres ventanas de 512 KiB y excluye sus huecos. Las exclusiones de runtime y scratch permanecen intactas.
- **Errores de lectura.** El helper de `kernel.c:289` conserva el resultado y el caller publicado antes de I/O. Comparé las funciones base/candidata mediante 612 ejecuciones host de fallos y éxitos, con distintas secuencias y callers: los reportes, códigos y publicación de éxito coinciden. Los límites de hardware, decoder y `stop` se modelaron; no se afirma identidad de registros de CPU entre compilaciones. La inspección del SH2 final confirma que se escribe el resultado y se carga el caller del registro antes de la trampa. El lector es síncrono y no tiene callbacks; la ruta de tick no inicia nuevas lecturas.
- **SAROO.** Los ELFs finales contienen los valores de ASR0 y el descriptor BUP correspondientes a cada perfil. SAROO usa `20000958` sin fijar una revisión de ROM, conserva las guardas de ROM/LIB/WORK y restaura el driver/reset en las rutas de salida. No llama ni sobrescribe el hook vivo `06000358`. Recompilé además handoff/storage contra el base: las secciones asignadas de CD_MODE son byte-idénticas; SAROO no añade BSS.

## Memoria, exports e identidad

| Límite o símbolo | N | S |
|---|---|---|
| Fin de kernel; límite `06003d00` | `06003d00` | `06003cfc` |
| Runtime inicializado | `002f6648..002f6fe0` | Igual |
| BSS runtime de 32 bytes | `002f6fe0..002f7000` | Igual |
| Scratch NOLOAD consumido tras TRANSFER | `002ff000..002ff800` | Igual |
| `name_size`, 28 bytes | `06006d7c..06006d98` | Igual |
| `native_backup_base_service`, 52 bytes | `060012cc..06001300` | Igual |

Comprobé los **174 hashes de cada freeze**, sus secciones/exportaciones y los dos marcadores de perfil kernel/overlay. Reconstruí los PROGRAM mediante las fuentes y exports congelados: ambos coinciden byte por byte, con 221 patches. Los dos contratos históricos externos necesarios para esa reconstrucción (`stv_services/patch_manifest.json` y `adapters/adapter_contract.json`) se cotejaron byte por byte con el base Git fijado antes de utilizarlos.

La nueva cueva B contiene sólo los literales privados de estadísticas retiradas. Sus falsos consumidores externos son mitades de literales, clasificados por la auditoría; los consumidores reales pertenecen al cuerpo retirado. El pool compartido anterior se modifica exclusivamente mediante el hook auditado y los literales vivos desde `6d98` permanecen intactos. `name_size` se usa después de instalar PROGRAM. No se amplían reservas ni se introducen referencias persistentes al cuerpo TRANSFER consumido.

Las **98 fuentes no generadas son idénticas entre N/S** y coinciden con el árbol revisado. La única diferencia de snapshot es `payload_generated.h`. Su excepción en `tools/package_console_release.py:30` queda limitada a esa ruta: exige identidad snapshot/artefacto y reconstruye exactamente siete constantes del payload manifest. Verifiqué la guarda con ambos headers reales. La publicación de las otras fuentes sigue exigiendo coincidencia con el commit elegido. El perfil compilado también debe coincidir con la carpeta CD_MODE/SAROO.

## Pruebas ejecutadas independientemente

| Grupo | Resultado |
|---|---|
| Empaquetador | 21/21 |
| Perfil SAROO | 6/6 |
| Runtime LOADING/pausa/join | 19/19 |
| Contrato y preimages de display | 11/11 |
| Lecturas packed/cache y errores | 12/12 |
| Preparación y guardas de PROGRAM | 20/20 |
| Layout contra freeze N | 6/6 |
| Layout contra freeze S | 6/6 |

Además: comparación exhaustiva de capacidad, 612 comparaciones de lectura, recompilación SH2 de handoff/storage, inspección del ABI enlazado y reconstrucción exacta de ambos PROGRAM. Estos resultados son pruebas host y estáticas; no son mediciones de latencia ni capturas visuales.

## Comportamientos no juzgados

No certifico visibilidad frame a frame, tiempos de carga, funcionamiento eléctrico de SAROO ni compatibilidad física entre revisiones de Saturn/cartucho. No ejecuté emulación por la asignación expresa de mantener a root como único operador. El dictamen de fuentes no sustituye las evidencias de aceptación N/S ni valida por sí solo los ZIP finales, que se generan después de esa aceptación.
