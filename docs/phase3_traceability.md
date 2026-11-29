# Trazabilidad de Fase 3

| Requisito | Implementación | Prueba o validación | Evidencia |
|---|---|---|---|
| Calidad de datos | `src/sentimentops/data/prepare.py` | `tests/data/test_prepare_quality.py` | reporte de pipeline por ejecución |
| Particiones sin leakage | `src/sentimentops/data/split.py` | `tests/data/test_split_quality.py` | `cv_folds` y `split` del reporte |
| Evaluación pareada | `src/sentimentops/training/evaluate.py` | `tests/unit/test_evaluate_phase3.py` | tabla McNemar de cuatro celdas |
| Registro aislado | `src/sentimentops/registry/mlflow_registry.py` | `tests/integration/test_registry.py` | directorio temporal de pytest |
| Contrato sintético | `data/samples/synthetic_sentiment.csv` | `tests/contract/test_pipeline_contract.py` y CI | artefacto `phase3-validation-reports` |
| CI | `.github/workflows/ci.yml` | pendiente de ejecución remota | artefactos del workflow |

La versión 2 académica conserva el Run ID `0dd4f73e72af417f8ad6f853ede58265`, registrado en la evidencia de Fase 2; no se mezcla con ejecuciones de esta fase.
