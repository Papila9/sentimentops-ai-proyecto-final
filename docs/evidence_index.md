# Índice de evidencias técnicas

| Requerimiento | Fase | Evidencia | Commit/Run | Resultado y limitación | Apartado académico |
|---|---|---|---|---|---|
| Preparación y calidad de datos | 2–3 | `docs/phase2_scope.md`, `tests/data/` | Historial de Fase 3 | Validado con particiones agrupadas; dataset real permanece externo | Metodología |
| Entrenamiento y evaluación | 2–3 | `docs/phase3b_academic_validation.md`, `evidence/phase3/` | Run ID académico documentado | Métricas académicas reproducibles bajo el protocolo definido | Resultados |
| MLflow y modelo aprobado | 2–4 | `docs/phase3_traceability.md`, `src/sentimentops/registry/` | Run `0dd4f73e72af417f8ad6f853ede58265`, versión 2 | Registro local; no es tracking productivo compartido | MLOps |
| Versionamiento y CI | 3C | `.github/workflows/ci.yml`, `docs/phase3c_ci_incident.md` | Run `46217645814` | CI remoto aprobado en el historial | Integración continua |
| Docker y GHCR | 4–5 | `docs/phase4b_container_validation.md`, `docs/phase5_gitops.md` | Runs históricos de Fase 4–5 | Imagen sintética privada; no contiene modelo académico | Contenerización |
| GitOps inicial | 5 | `scripts/gitops_scenarios.sh`, `evidence/phase5/` | Run `46237299127` | A–D GitOps aprobados previamente con imagen sintética | Despliegue |
| Observabilidad declarativa | 6 | `gitops/observability/`, `docs/phase6_monitoring.md` | Run `46279983273` promtool aprobado | Application observability no alcanzó Healthy en run integral | Observabilidad y riesgos |
| Observabilidad integral | 6 | Run `46280342624` | Commit `68dbf5b` | Calidad, promtool, build y publicación aprobados; A–C omitidos por timeout de Argo | Incidentes |
| Optimización de inferencia | 7 | `scripts/benchmark_batch.py`, `evidence/phase7/` | Commit base `855ca3d`, árbol sucio registrado | Benchmark local: batch 20 3,503.02 textos/s; no CPU/RSS | Rendimiento |
| Comparación antes/después | 7B | `evidence/phase7/batch20_before_after.json` | Antigua ruta: `git show 855ca3d` | Comparación de nivel `ModelService`, no HTTP desplegado | Optimización |
| Pruebas automatizadas | Todas | `tests/`, reportes de cobertura | Local | 45 aprobadas, 92.50%; no equivale a pruebas productivas | Calidad |
| Seguridad y privacidad | Todas | `.gitignore`, runbooks, README | Historial | Datos reales, credenciales y SQLite excluidos; auditoría no es forense | Gobernanza |

Las métricas académicas, sintéticas, locales y remotas no deben mezclarse en una misma
comparación cuantitativa sin controlar hardware, carga, modelo, red y protocolo.
