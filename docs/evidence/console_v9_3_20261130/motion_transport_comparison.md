# Cargas AD tablas y JOLZ frente a AE MOTION parcial y lote128

Mediciones del contador nativo con sonido activado. Son transiciones hasta el estado listo, no duración del negro visual.

| Transición | Base: frames / segundos | Candidato: frames / segundos | Ahorro observado | Equipos base → candidato |
| --- | --- | --- | --- | --- |
| select | 489 / 8.158150 | 477 / 7.957950 | 12 frames / 0.200200 s (2.454%) | [0, 13] → [0, 7] |
| view | 507 / 8.458450 | 507 / 8.458450 | 0 frames / 0.000000 s (0.000%) | [0, 13] → [0, 7] |
| match | 474 / 7.907900 | 410 / 6.840167 | 64 frames / 1.067733 s (13.502%) | [0, 13] → [0, 7] |

## Tablas con contenido lógico idéntico

| Tabla | Frames base → candidato | Segundos ahorrados | Bytes físicos base → candidato | Sectores | Lotes | Comandos |
| --- | --- | --- | --- | --- | --- | --- |
| CAPA (title) | 11 → 10 | 0.016683 | 3400 → 3400 | 2 → 2 | 1 → 1 | 6 → 6 |
| ACCT (match) | 26 → 26 | 0.000000 | 13024 → 13024 | 7 → 7 | 1 → 1 | 11 → 11 |

La frontera final de esta tabla es `table_completed`, después del FNV completo del destino y antes del importador original. Los intervalos posteriores a la copia incluyen la descompresión en el candidato.

## Diferencias de ruta

| Transición | Archivo base y tamaño almacenado | Archivo candidato y tamaño almacenado |
| --- | --- | --- |
| select | TEXTM17.DAT: 24128 bytes | TEXTM7.DAT: 22100 bytes |
| view | BG_TM17.BIN: 6140 bytes | BG_TM07.BIN: 5648 bytes |
| view | TEXGK0.DAT: 18116 bytes | TEXGK1.DAT: 16220 bytes |
| match | BG_TM17.BIN: 6140 bytes | BG_TM07.BIN: 5648 bytes |

## Contadores físicos de cada transición

| Transición | Bytes base → candidato | Sectores | Lotes | Comandos | Lecturas |
| --- | --- | --- | --- | --- | --- |
| select | 1131996 → 1129968 | 558 → 557 | 15 → 13 | 618 → 609 | 11 → 11 |
| view | 243060 → 240672 | 126 → 125 | 14 → 14 | 182 → 181 | 14 → 14 |
| match | 1030332 → 812256 | 510 → 405 | 16 → 14 | 574 → 461 | 9 → 10 |

## Procesamiento de tablas

| Tabla | Inicio → todos los bytes copiados, frames base → candidato | Copia completa → FNV terminado, frames base → candidato |
| --- | --- | --- |
| CAPA | 8 → 8 | 3 → 2 |
| ACCT | 10 → 11 | 16 → 15 |

Los límites asíncronos y los hashes de cada petición están en `comparison.json`. Los cambios de rival impiden atribuir toda la diferencia de transición exclusivamente al transporte de tablas. El primer tramo de las tablas incluye las esperas del backend y la transferencia, no mide sólo la velocidad del soporte. El segundo incluye descompresión cuando corresponde, además del FNV completo.

## Identidades verificadas

- Base BIN: `ee56a5eb4682e975888674be2a7ec6c0e4833520f02321080eda736bcc5762e3`; freeze: 191 entradas verificadas.
- Candidato BIN: `cad7f87c6b5b7abaa1ac6e604b328d482ed09e2851d5768b66a44a6a0e65f247`; freeze: 194 entradas verificadas.
- Catálogo de recursos idéntico: True; tamaños: {'baseline': 234, 'candidate': 234}.
- Se comprueban archivos reales, recibos, fuentes de reanudación, entradas SDL y KERNEL/runtime exactos dentro de los MCA finales.

## Reproducción

```sh
python /workspace/scratch/2f91e6fc1137/tecmo-v93-work/next_optimization/compare_loading_runs.py --config /workspace/scratch/2f91e6fc1137/tecmo-v93-work/next_optimization/compare_ad_ae.json --output-dir /workspace/scratch/2f91e6fc1137/tecmo-v93-work/next_optimization/ae_comparison
```

Para AE/AF, copiar el JSON de configuración y cambiar las rutas, etiquetas y SHA-256 esperados de BIN. Los símbolos runtime se leen del manifiesto de cada freeze; no se heredan direcciones del candidato anterior. El script no ejecuta un build ni un emulador.

Las esperas P1/P2 quedan pendientes de validación de duración del audio; este análisis no las modifica. No certifica rendimiento ni sincronía en hardware.
