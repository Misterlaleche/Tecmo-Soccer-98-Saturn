# Procedencia y licencias

Este repositorio conserva investigación y adaptadores del port, junto con pequeñas herramientas y referencias de otros proyectos. Cada componente conserva sus avisos. Las ROM, BIOS, recursos extraídos y distribuciones del SDK/emulador se suministran localmente y no forman parte de este árbol.

| Componente | Fuente fijada | Avisos conservados |
|---|---|---|
| Desensamblador SH de MAME | `mamedev/mame`, commit `dc524e15acfddf13d94455a0c59e7a8ae36ee228` | `research_hw/dasm/PROVENANCE.md`, `LICENSE.BSD-3-Clause` y cabeceras de código |
| Algoritmo Sega 315-5881 | Derivado de MAME; copia de referencia `mapacheopi-blip/tecmo-world-cup-recomp-98`, commit `317383cfd3efc4e1f094748629948fe392bafbf8` | `native_cd_r03/asset_tools/vendor/LICENSE.txt`, `NOTICE.md`, `UPSTREAM-MIT-LICENSE`, `UPSTREAM-NOTICE.md` |
| Referencias de recompilación para PC | Mismo commit anterior | `research_prior/upstream_recomp/`, `native_cd_r03/reference/` |
| Referencias de CD y servicios residentes SAROO-STV | `romjapan/saroo-stv`, commit `511b601aa40937c49671a27eb7eef3ab28e96ab7` | Directorios `upstream/` de los componentes de CD y servicios; licencia MIT |
| Jo Engine | Archivo suministrado `joengine-2026.7(1).zip`, SHA-256 en la guía de recuperación | `native_cd_r03/licenses/JO_ENGINE_MIT.txt`; el SDK completo se prepara localmente |
| PyCdlib | 1.22.0, instalado por el usuario al reconstruir | Dependencia externa; su propia distribución conserva su licencia |
| Mednafen | AppImage 1.32.1 suministrado | Dependencia externa; se usa para ejecutar pruebas y no se redistribuye aquí |

Los adaptadores actuales de reset, entrada y respaldo documentan los contratos observados en los archivos originales verificados. Los manifiestos y disensamblados acotados indican las direcciones, hashes y supuestos utilizados. Los fragmentos de referencia para PC o SAROO no constituyen por sí mismos una implementación del port Saturn/CD; los archivos de cada componente detallan su adaptación y pruebas.

No se ha aplicado una nueva licencia general al conjunto del proyecto. Una futura elección de licencia debe mantener los avisos y condiciones existentes y distinguir código propio, código derivado y datos del juego.
