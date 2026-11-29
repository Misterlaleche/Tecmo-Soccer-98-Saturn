# Cómo repetir los análisis

Las herramientas propias de este paquete requieren Python 3. El desensamblador requiere un compilador C++17. No dependen de Ghidra ni ejecutan instrucciones del juego. Los scripts de terceros en `research_prior/upstream_recomp/` se conservan como referencia; no constituyen un port Saturn listo para compilar.

## 1. Entradas

Descomprimir el paquete en un directorio de trabajo y colocar las copias propias de `twcup98.zip` y `stvbios.zip` en una carpeta `rom_inputs/` dentro de ese directorio. Los originales empleados en la sesión no se distribuyen otra vez dentro del paquete.

## 2. Desensamblador

Desde la raíz del paquete:

```bash
c++ -std=c++17 -O2 -I research_hw/dasm research_hw/dasm/main.cpp research_hw/dasm/sh_dasm.cpp -o research_hw/dasm/sh2_dasm
```

El binario resultante es una herramienta del ordenador anfitrión; no es un ejecutable Saturn. `sh_dasm.cpp` y `sh_dasm.h` proceden de MAME, con revisión y licencia indicadas en ese directorio.

## 3. Auditoría y recuperación del archivo disponible

```bash
python3 research_hw/audit_rom.py audit
python3 research_hw/analyze_boot.py
```

Este comando escribe el informe de la ejecución y recupera bajo `research_hw/recovered/` únicamente entradas que superen las comprobaciones contra el manifiesto. No modifica los ZIP de entrada. El lector de recuperación está acotado al formato de los registros locales presentes en la copia estudiada; no es un reparador universal de ZIP.

El primer comando admite `--inputs /ruta/a/rom_inputs` para usar otra carpeta. El segundo genera el análisis de arranque a partir de las copias ya verificadas y recuperadas.

Con la copia truncada analizada en R00, el resultado esperado es **cuatro ROM verificadas** y `all_five_roms_verified: false`. Un código de salida que indique que la auditoría se ha ejecutado no significa que el juego esté completo: hay que consultar ese campo y los resultados de cada chip.

## 4. Metadatos de carga

```bash
python3 research_prior/verify_local_boot_metadata.py --game-zip rom_inputs/twcup98.zip --bios-zip rom_inputs/stvbios.zip
```

Comprueba el programa principal, la porción que se carga, el literal de pila y la identidad de la BIOS japonesa utilizada como referencia adicional. Su salida distingue expresamente la integridad de ese programa de la integridad del conjunto entero.

## 5. Accesos a protección

```bash
python3 inspection_toolchain/protection_audit/scan_protection.py
```

Se puede indicar otro archivo con `--archive`, otro manifiesto con `--manifest`, el ejecutable anfitrión con `--decoder` y un informe distinto con `--output`.

El escáner verifica el programa antes de analizarlo y conserva el alcance de sus conclusiones: coincidencias de bytes, referencias PC-relativas, instrucciones concretas y llamadas resueltas estáticamente. No prueba por sí solo que se hayan observado todas las transacciones durante un partido.

## 6. Evidencia de las herramientas Saturn

`inspection_toolchain/audit.json` registra tamaños y hashes de los adjuntos, versiones de herramientas, comandos de la prueba SH-2 y el estado de Mednafen. Las fuentes diminutas de esa prueba se incluyen bajo `inspection_toolchain/smoke/`.

`validation/verification.json` conserva una segunda ejecución de compilación/desensamblado y comprobaciones de metadatos. Sus rutas absolutas documentan el entorno donde se realizaron; para repetir la prueba en otra máquina hay que adaptar los prefijos a la ubicación del SDK propio.

No se ha realizado una prueba de juego en Saturn. No deben interpretarse estos informes como validación de jugabilidad, gráficos, audio ni rendimiento del port.
