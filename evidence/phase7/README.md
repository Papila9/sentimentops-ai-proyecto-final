# Evidencias de Fase 7

La ejecución produjo `benchmark.json`, `benchmark_repetitions.csv`, `benchmark_summary.csv` y tres PNG. Todas las configuraciones fueron equivalentes; batch 20 obtuvo 3,503.02 textos/s de mediana. CPU y RSS quedaron como no disponibles por ausencia de `psutil`.

Los resultados generados por `scripts/benchmark_batch.py` son locales, sintéticos y no
se publican automáticamente. `benchmark.json`, CSV y PNG deben conservar la fecha UTC,
commit, origen/versionado del modelo, hardware, semilla y parámetros experimentales.
