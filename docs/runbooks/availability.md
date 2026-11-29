# Runbook: servicio no disponible

1. Confirmar `up{job="sentimentops-api"}` y los EndpointSlices.
2. Consultar health, readiness y eventos del Deployment.
3. Revisar logs JSON correlacionados por request ID.
4. Restaurar la configuración experimental normal si está habilitada.
5. Usar el rollback declarativo de Argo CD si la revisión desplegada no es la aprobada.
6. Cerrar cuando el target esté UP y health/readiness respondan 200 durante la ventana acordada.
