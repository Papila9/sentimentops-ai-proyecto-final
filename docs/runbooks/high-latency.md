# Runbook: latencia p95 alta

1. Confirmar la ventana y la consulta `sentimentops:http_latency_p95_seconds`.
2. Comparar latencia HTTP con `sentimentops_inference_duration_seconds`.
3. Revisar volumen, recursos y eventos del Deployment.
4. No optimizar ni promover un modelo por una alerta aislada.
5. Si persiste y existe una revisión estable, ejecutar rollback declarativo mediante GitOps.
6. Cerrar cuando el p95 vuelva a ≤ 200 ms durante la ventana definida.
