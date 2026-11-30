# Evidencia final v9.4 — CD/MODE y SAROO

La [guía](../../CONSOLE_V9_4.md) reúne el error físico comunicado, los cambios,
las identidades y los límites. Se conservan resultados de los BIN exactos.

## Aceptación final

- [CD/MODE](acceptance_cd.json): BIN `d878419782d9e7825c4d7cfcb44c3ff43be9a65bc13e7e98d2452d3a20f97d92`.
- [SAROO](acceptance_saroo.json): BIN `8d55d7501aeff13e4cad70b66389bf4ef2cda864f4c82fd7fdb9b9aba6e5e5d4`.
- [Gate de host](host_gate.json): 55 grupos correctos, ejecutados sobre las fuentes
  de implementación finales antes de añadir este índice/documentación.
  La integridad del manifiesto se comprueba de nuevo antes del commit.
- [Ejecución CD](runtime/cd/runtime_index.json) y
  [SAROO](runtime/saroo/runtime_index.json): 20 capturas propias por perfil;
  siete controles, bytes MOTION, PCM, secuencias y BIOS.
- [Combinación mantenida CD](runtime/cd/held_title.json) y
  [SAROO](runtime/saroo/held_title.json): 14 condiciones por perfil, con título
  nativo activo durante 273 y 272 cuadros observados mientras sigue pulsada.
- [Duraciones visibles](visual/visible_durations.md) y
  [datos exactos](visual/visible_durations.json): 7.968 fotogramas de ocho vídeos.
  [Revisión visual de muestras](visual/root_review.json).

El empaquetador exige que los SHA de esos informes coincidan con el
[índice](evidence_index.json), las capturas y el freeze del mismo perfil.
La aceptación `physical_saturn_tested: false` se mantiene explícita.

## Arranque, encendido y recursos

[Diagnóstico físico](physical_boot.md),
[error inducido por un solo byte](boot_failure/visual_error.json),
[primer encendido](stripe/cold_comparison.json),
[comparación intermedia por recurso](loading/ag_comparison.md),
[auditoría de freezes](final_freeze_audit.json) y
[suplemento del verificador EDC/ECC](auxiliary_verifier_provenance.json).

AG y el candidato CD anterior a la revisión conservan su identidad y alcance
intermedio. Sus capturas no se asignan a los discos finales. AE/AF usan la
evidencia histórica v9.3; no se reescriben. La prueba de cabecera alterada
reproduce la rama 22/32, sin demostrar el mecanismo físico ni reproducir el
parpadeo sostenido observado por el usuario.

## Revisión y reconstrucción

[Revisión de código](final_code_review.md),
[empaquetador](final_delivery_review.md),
[runtime](runtime_checks.md) y [BIOS](bios_review_commands.md).
`build_cd/` y `build_saroo/` contienen manifiestos y cabeceras propios.
Los freezes completos de 200 entradas se conservan en el archivo técnico.
El verificador host `audit_disc.py` quedó fuera del snapshot original; su
suplemento fija exactamente el hash usado, sin modificar esos freezes.

El archivo técnico separado conserva BIN/ISO, ELF, snapshots de fuentes
consumidas, MCA, vídeos, PCM, trazas, scripts y eventos. No contiene un clon
Git adicional. Los recibos retienen rutas históricas absolutas: al restaurar,
reponer esas rutas con enlaces verificados o validar un adaptador explícito.
La coincidencia de nombres de carpeta no demuestra continuidad.

## Intentos no aceptados y límites

Los recibos `cd_bios`, `cd_bios_retry1` y `cd_title_idle` se conservan aparte.
Los dos primeros tuvieron terminación de proceso/convertidor por SIGKILL;
sus MOV originales quedaron archivados sin pérdida. El último fue rechazado
por la cota heurística de arranque fresco, aunque terminara con salida cero.
Se aceptaron `cd_bios_retry2` y `cd_title_idle_retry1` con recibos nuevos.
La [primera ejecución del gate de host](failures/attempt1_host_gate.stderr)
también terminó por SIGKILL. La ejecución completa posterior pasó.
No se convirtió un rechazo en éxito editando banderas históricas.

P2 cubre incorporación y estado de partido con máscara 3. Las capturas breves
de demo verifican el regreso al menú y el estado de audio observado, sin
atribuirse la validación larga de AE/AF. Falta prueba de vídeo, audio y tiempos
de estas imágenes exactas en Saturn/MODE y SAROO físicos.
