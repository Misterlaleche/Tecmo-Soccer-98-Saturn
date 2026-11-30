# Capturas adicionales AE/AF

Preparado `capture_extra_routes.py` para ejecutar **en serie**, una vez concluida
la emulación en curso. No se ha iniciado Mednafen durante la preparación.

## Uso

```bash
python3 capture_extra_routes.py --tag ae --phase p2
python3 capture_extra_routes.py --tag ae --phase reentry
python3 capture_extra_routes.py --tag ae --phase timeout
python3 capture_extra_routes.py --tag af --phase p2
python3 capture_extra_routes.py --tag af --phase reentry
python3 capture_extra_routes.py --tag af --phase timeout
```

Rutas ajustables: `--repo`, `--work`, `--build-dir`, `--events`, `--bios` y
`--mednafen`. El último parámetro identifica el ejecutable real; P2 utiliza
siempre el wrapper auditado del repositorio y le pasa esa ruta mediante
`TWC_MEDNAFEN_REAL`. Los valores predeterminados corresponden al entorno actual.

`--preflight-only` comprueba el freeze y la cadena real de estados de origen,
sin ejecutar el emulador ni escribir informes. Se ejecutó satisfactoriamente
para las seis combinaciones de perfil/ruta. Es una verificación de preparación,
no una prueba de haber completado esas rutas.

## Recorridos

- **P2:** `TAG_match_ready` → START de P2, 12 s → confirmación de ambos, 18 s.
  Si el último estado sigue realmente en VIEW, se añade otra confirmación,
  de 12 s. Se exige el partido nativo con `selected_players=3`, tarea 2 viva
  y entrada `0x0600d114`. También se aplican los inspectores auditados
  `p2-join` y `dual-ready`.
- **Reentrada:** `TAG_return` → menú, 4 s → selector, 12 s → derecha, 3 s
  → VIEW, 12 s → partido, 12 s. Se verifican el menú, el incremento de New
  Game, las tareas reales de selección/VIEW y el partido final.
- **Timeout:** `TAG_select` → 40 s sin entrada. Sólo se aprueba si al final
  existe un partido nativo activo. Si no alcanza el partido en esa ventana,
  conserva la captura y devuelve **pending**, indicando que la duración
  solicitada no acredita el recorrido completo.

Todos los intervalos son segundos del host, no una medición independiente de
fotogramas ni una cota estricta de la duración emulada.

## Evidencia y límites

Las capturas se llaman `ae_extra_*` / `af_extra_*`. Cada captura ejecuta
`run_state_extended.py --audio`, verifica el origen antes y después, verifica
el destino y comprueba la cadena exacta contra su freeze. Sólo se incorporan
los ancestros necesarios: no se agregan demos ni salidas a BIOS ajenas a esa
cadena. Las pruebas utilizan `verify_chain.py`, `verify_native_state` y
`verify_console_controls.snapshot`.

Cada destino tiene log y un informe derivado `.inspection.json`. El resumen
de la fase es `TAG_extra_PHASE_review.json`. Ni los recibos `run.json`, ni las
capturas fuente, ni los freezes, ni el código del port se reescriben. Se rechazan
nombres ya existentes.

En todos los estados comprobados se exigen errores nativos a cero, los cinco
contadores de monedas/créditos a cero y el renderer de loading retirado inactivo.
Eso acredita estado nativo y contabilidad sin monedas; la inspección visual
del texto mostrado, la calidad audible y Saturn físico siguen siendo pruebas
separadas.

Códigos de salida: **0** aprobado/preflight; **1** error o contradicción;
**2** evidencia incompleta. Los archivos producidos se conservan también si
una expectativa de ruta no se cumple.
