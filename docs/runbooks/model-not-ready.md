# Runbook: modelo no preparado

1. Consultar `/ready` y `/model/info` sin exponer el registro ni el artefacto.
2. Revisar `model_load_failed`, versión, Run ID y hash en logs sanitizados.
3. Verificar que el alias `approved` y la versión inmutable coincidan.
4. No devolver predicciones ficticias ni promover candidatos automáticamente.
5. Restaurar mediante GitOps la última revisión validada y comprobar readiness.
