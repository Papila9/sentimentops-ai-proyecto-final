# Evidencias de Fase 6

Esta carpeta está reservada para evidencias agregadas de la futura validación remota.
No contiene todavía capturas, métricas de producción ni resultados de Prometheus/Grafana.

La ejecución autorizada fue [46275997686](https://github.com/Papila9/sentimentops-ai-proyecto-final/actions/runs/46275997686). Falló en el job `quality` durante la colección de `tests/contract/test_pipeline_contract.py` por `ModuleNotFoundError: No module named 'scripts'` en Ubuntu. No hay imagen, digest, Kind, Argo CD ni escenarios A–D asociados a este run. No se ejecutaron reintentos.

La validación local de métricas, SLO, drift, alertas y ausencia de datos sensibles se
ejecuta mediante pytest. Las métricas del servicio sintético deben conservarse separadas
de los resultados académicos de la Fase 5.
