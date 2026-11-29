# Evidencias de Fase 6

Esta carpeta está reservada para evidencias agregadas de la futura validación remota.
No contiene todavía capturas, métricas de producción ni resultados de Prometheus/Grafana.

La ejecución autorizada fue [46275997686](https://github.com/Papila9/sentimentops-ai-proyecto-final/actions/runs/46275997686). Falló en el job `quality` durante la colección de `tests/contract/test_pipeline_contract.py` por `ModuleNotFoundError: No module named 'scripts'` en Ubuntu. No hay imagen, digest, Kind, Argo CD ni escenarios A–D asociados a este run. No se ejecutaron reintentos.

El único reintento fue [46277207386](https://github.com/Papila9/sentimentops-ai-proyecto-final/actions/runs/46277207386). Las 44 pruebas pasaron; `promtool` falló con `unexpected promtool` por el entrypoint de la imagen Prometheus. No se construyó imagen ni se ejecutaron A–D.

La última ejecución fue [46278433195](https://github.com/Papila9/sentimentops-ai-proyecto-final/actions/runs/46278433195). Las pruebas, cobertura y Kustomize pasaron; `promtool` falló por la ruta temporal `/workspace/rules.yaml` inexistente. El archivo real está bajo `/workspace/gitops/observability/rules.yaml`. No hubo imagen, digest ni escenarios A–D.

La ejecución integral final fue [46280342624](https://github.com/Papila9/sentimentops-ai-proyecto-final/actions/runs/46280342624), commit `68dbf5b`. Calidad, 44 pruebas, Kustomize, promtool, construcción, smoke test y publicación pasaron. Digest: `sha256:e6557ef76b28ab8257ad67fa0eec6d41d1701720b1fc5c6009373a7ba19e61f2`. Argo CD no declaró Healthy la Application de observabilidad dentro del timeout; A–C no comenzaron y D restauró la API. El artefacto de build está en [phase6-build-46280342624](https://github.com/Papila9/sentimentops-ai-proyecto-final/actions/runs/46280342624/artifacts/15317429409).

La validación local de métricas, SLO, drift, alertas y ausencia de datos sensibles se
ejecuta mediante pytest. Las métricas del servicio sintético deben conservarse separadas
de los resultados académicos de la Fase 5.
