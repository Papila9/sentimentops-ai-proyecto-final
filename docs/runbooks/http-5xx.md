# Runbook: errores HTTP 5xx

1. Correlacionar request IDs en logs JSON sin registrar textos.
2. Confirmar readiness y `sentimentops_model_ready`.
3. Inspeccionar excepción, versión de aplicación y hash de artefacto.
4. Si el artefacto o la configuración son incorrectos, detener tráfico y revertir el estado Git.
5. Verificar health, readiness y una predicción sintética después de la recuperación.
6. Cerrar cuando la proporción observada sea ≤ 1% en la ventana acordada.
