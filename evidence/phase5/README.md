# Evidencias de Fase 5

Este directorio conserva únicamente la guía de evidencias versionada. Los
reportes generados por GitHub Actions permanecen ignorados localmente y se
publican como artefactos agregados del workflow.

La ejecución deberá incluir Run ID, commit, digest GHCR, tamaño de imagen,
versiones, estado de Argo CD, revisiones Git, Pods, HTTP, tiempos de
despliegue, self-healing, rollback, eventos y limpieza del clúster.

No deben almacenarse aquí tokens, secretos, datos reales, `Tweets.csv`, bases
SQLite académicas ni modelos académicos.

Las pruebas HTTP GitOps utilizan clientes efímeros dentro del clúster y deben
registrar sus códigos de respuesta, sin conservar cuerpos sensibles.
