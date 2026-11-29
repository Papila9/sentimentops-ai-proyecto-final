# Arquitectura de observabilidad de Fase 6

```mermaid
flowchart LR
  Client --> API[FastAPI /metrics]
  API --> Metrics[Prometheus metrics]
  Prometheus --> Rules[Recording rules and alerts]
  Prometheus --> Grafana[Grafana dashboard]
  API --> Logs[JSON audit logs]
  Window[Reference/current synthetic windows] --> Drift[Drift evaluator JSD/KS]
  Drift --> Rules
  GitOps[GitOps rollback] --> API
```

Prometheus y Grafana son componentes de demostración en un clúster Kind temporal.
No representan un entorno productivo persistente.
