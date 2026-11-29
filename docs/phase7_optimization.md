# Fase 7 — Optimización de inferencia

## Alcance

Esta fase compara `/predict` con `/predict/batch` usando el mismo modelo académico
aprobado, los mismos 300 textos sintéticos, orden fijo, semilla 42, un proceso y
concurrencia 1. No se modifican los artefactos académicos ni se ejecutan Docker,
Kubernetes o GitHub Actions.

El diagnóstico del código mostró que el batch anterior llamaba `predict_one` para cada
texto. El cambio mínimo implementado en
[`model_service.py`](../src/sentimentops/api/model_service.py) añade `predict_many`:
construye un DataFrame y ejecuta `predict` y `predict_proba` una vez por lote. La API
conserva el orden, las etiquetas y la probabilidad de la clase predicha.

## Reproducción

```powershell
& '.\.venv\Scripts\python.exe' scripts/benchmark_batch.py --texts 300 --repetitions 5 --seed 42 --output-dir evidence/phase7
```

Se miden individual, lotes 1, 5, 10 y 20. El lote 50 se excluye porque el contrato
actual limita `MAX_BATCH_SIZE` a 32. Los recursos CPU/RSS se declaran no disponibles si
`psutil` no está instalado; no se agregan dependencias pesadas solo para alcanzar esa
métrica.

## SLO y FinOps

## Resultado observado

La ejecución local del 2026-11-29 usó Windows 11, Python 3.13.3, 8 CPUs, semilla 42,
300 textos, 5 repeticiones, calentamiento de 10 textos y concurrencia 1. Se cargó el
modelo académico `sentimentops-logistic-regression` versión 2, alias `approved`, Run ID
`0dd4f73e72af417f8ad6f853ede58265`. El artefacto tuvo hash
`5b2ef6c8c58c888d850636d52dcd5663d2fd53974237335beaf7477a9c4b7ae3`.

| Configuración | Textos/s mediana | Tiempo total mediana | p95 solicitud | Tiempo/texto |
|---|---:|---:|---:|---:|
| `/predict` individual | 190.83 | 1.5721 s | 7.1025 ms | 5.2402 ms |
| `/predict/batch`, 1 | 186.38 | 1.6097 s | 7.2512 ms | 5.3655 ms |
| `/predict/batch`, 5 | 920.35 | 0.3260 s | 7.3660 ms | 1.0865 ms |
| `/predict/batch`, 10 | 1,814.77 | 0.1653 s | 7.4388 ms | 0.5510 ms |
| `/predict/batch`, 20 | 3,503.02 | 0.0856 s | 6.9486 ms | 0.2855 ms |

Respecto a individual, batch 5 procesó 4.82× más textos/s, batch 10 9.51× y batch 20
18.36×. Las probabilidades y etiquetas fueron equivalentes en todas las repeticiones
con tolerancia absoluta `1e-12`. El lote 50 no se ejecutó porque el contrato limita el
tamaño a 32. CPU y RSS no estuvieron disponibles porque `psutil` no forma parte del
entorno; no se inventaron valores.

Los resultados completos están en [`evidence/phase7/`](../evidence/phase7/): JSON, CSV
y las gráficas `texts_per_second.png`, `total_seconds.png` y `latency_p95.png`.

La comparación breve recuperó la ruta anterior desde `git show 855ca3d` y midió solo
`ModelService`, sin HTTP ni servidor desplegado. Con batch 20 y 3 repeticiones, el loop
antiguo alcanzó una mediana de 486.03 textos/s y `predict_many` 7,799.95 textos/s,
aceleración 16.05×. Las 3 repeticiones conservaron equivalencia funcional. Está en
`evidence/phase7/batch20_before_after.json` y no reemplaza el benchmark HTTP principal.

Para 10,000 textos, las tasas observadas implican aproximadamente 52.4 s individual,
10.9 s con batch 5, 5.5 s con batch 10 y 2.9 s con batch 20. Para 100,000 textos,
aproximadamente 524.0 s, 108.7 s, 55.1 s y 28.5 s, respectivamente. Son tiempos
estimados bajo las mismas condiciones, no costos monetarios ni garantías productivas.

El SLO histórico de 200 ms p95 aplica a solicitudes individuales bajo la carga definida.
Para lotes se propone reportar p95 por solicitud y tiempo por texto, sin reutilizar
automáticamente el umbral individual. Las estimaciones de 10,000 y 100,000 textos deben
calcularse a partir de `median_texts_per_second`; no son costos monetarios reales.
