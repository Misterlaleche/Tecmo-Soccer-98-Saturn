# Cargas AA recuperado frente a AD tablas y JOLZ

Mediciones del contador nativo con sonido activado. Son transiciones hasta el estado listo, no duración del negro visual.

| Transición | Base: frames / segundos | Candidato: frames / segundos | Ahorro observado | Equipos base → candidato |
| --- | --- | --- | --- | --- |
| select | 489 / 8.158150 | 489 / 8.158150 | 0 frames / 0.000000 s (0.000%) | [0, 15] → [0, 13] |
| view | 505 / 8.425083 | 507 / 8.458450 | -2 frames / -0.033367 s (-0.396%) | [0, 15] → [0, 13] |
| match | 517 / 8.625283 | 474 / 7.907900 | 43 frames / 0.717383 s (8.317%) | [0, 15] → [0, 13] |

## Tablas con contenido lógico idéntico

| Tabla | Frames base → candidato | Segundos ahorrados | Bytes físicos base → candidato | Sectores | Lotes | Comandos |
| --- | --- | --- | --- | --- | --- | --- |
| CAPA (title) | 15 → 11 | 0.066733 | 32768 → 3400 | 16 → 2 | 1 → 1 | 20 → 6 |
| ACCT (match) | 70 → 26 | 0.734067 | 229376 → 13024 | 112 → 7 | 2 → 1 | 120 → 11 |

La frontera final de esta tabla es `table_completed`, después del FNV completo del destino y antes del importador original. Los intervalos posteriores a la copia incluyen la descompresión en el candidato.

## Diferencias de ruta

| Transición | Archivo base y tamaño almacenado | Archivo candidato y tamaño almacenado |
| --- | --- | --- |
| select | TEXTM15.DAT: 21652 bytes | TEXTM17.DAT: 24128 bytes |
| view | BG_TM15.BIN: 3648 bytes | BG_TM17.BIN: 6140 bytes |
| match | BG_TM15.BIN: 3648 bytes | BG_TM17.BIN: 6140 bytes |

## Contadores físicos de cada transición

| Transición | Bytes base → candidato | Sectores | Lotes | Comandos | Lecturas |
| --- | --- | --- | --- | --- | --- |
| select | 1129520 → 1131996 | 557 → 558 | 15 → 15 | 617 → 618 | 11 → 11 |
| view | 240568 → 243060 | 125 → 126 | 14 → 14 | 181 → 182 | 14 → 14 |
| match | 1244192 → 1030332 | 614 → 510 | 17 → 16 | 682 → 574 | 9 → 9 |

## Procesamiento de tablas

| Tabla | Inicio → todos los bytes copiados, frames base → candidato | Copia completa → FNV terminado, frames base → candidato |
| --- | --- | --- |
| CAPA | 14 → 8 | 1 → 3 |
| ACCT | 62 → 10 | 8 → 16 |

Los límites asíncronos y los hashes de cada petición están en `comparison.json`. Los cambios de rival impiden atribuir toda la diferencia de transición exclusivamente al transporte de tablas. El primer tramo de las tablas incluye las esperas del backend y la transferencia, no mide sólo la velocidad del soporte. El segundo incluye descompresión cuando corresponde, además del FNV completo.

## Identidades verificadas

- Base BIN: `b5ad847acd27dca969d92ae3ea9037964ab66cc5b0743f520fc3241b5ed03b22`; freeze: 181 entradas verificadas.
- Candidato BIN: `ee56a5eb4682e975888674be2a7ec6c0e4833520f02321080eda736bcc5762e3`; freeze: 191 entradas verificadas.
- Catálogo de recursos idéntico: True; tamaños: {'baseline': 234, 'candidate': 234}.
- Se comprueban archivos reales, recibos, fuentes de reanudación, entradas SDL y KERNEL/runtime exactos dentro de los MCA finales.

## Reproducción

```sh
python /workspace/scratch/2f91e6fc1137/tecmo-v93-work/next_optimization/compare_loading_runs.py --config /workspace/scratch/2f91e6fc1137/tecmo-v93-work/next_optimization/compare_aa_ad.json --output-dir /workspace/scratch/2f91e6fc1137/tecmo-v93-work/next_optimization/ad_comparison
```

Para AE/AF, copiar el JSON de configuración y cambiar las rutas, etiquetas y SHA-256 esperados de BIN. Los símbolos runtime se leen del manifiesto de cada freeze; no se heredan direcciones del candidato anterior. El script no ejecuta un build ni un emulador.

Las esperas P1/P2 quedan pendientes de validación de duración del audio; este análisis no las modifica. No certifica rendimiento ni sincronía en hardware.
