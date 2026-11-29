# Runbook: data drift

1. Confirmar tamaño de ventana, JSD, KS y umbrales en Prometheus.
2. Comparar la ventana observada con la referencia sintética versionada.
3. No inferir pérdida de accuracy o F1 sin etiquetas reales.
4. Revisar origen y calidad del tráfico; no promover un modelo automáticamente.
5. Restaurar la configuración experimental normal y confirmar resolución de la alerta.
