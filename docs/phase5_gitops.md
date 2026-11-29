# Fase 5: despliegue continuo y GitOps

## Estado

La arquitectura está preparada localmente y aún no tiene ejecución remota en
esta fase. Kind, Helm y Argo CD no se instalaron en el equipo local. La única
validación local de Kubernetes disponible es `kubectl v1.36.1` con Kustomize
v5.8.1.

El clúster Kind de esta fase será temporal y exclusivamente demostrativo. No
representa infraestructura productiva persistente.

## Arquitectura

Se utiliza un único repositorio con separación lógica:

- `src/`, `Dockerfile` y `scripts/`: aplicación y runtime.
- `gitops/base/`: Namespace, ConfigMap, Deployment y Service.
- `gitops/overlays/demo/`: imagen fijada por digest.
- `gitops/argocd/`: Application bootstrap.

Git es la fuente de verdad. El bootstrap inicial de Argo CD se instala con
`kubectl`; después, la aplicación es reconciliada por Argo CD con sincronización
automática, `selfHeal`, prune controlado y reintentos limitados. Un `kubectl
apply` directo de la aplicación no se considera evidencia de GitOps.

## Modelo sintético versionado

La imagen genera una única versión del modelo sintético durante el build de la
release. El manifiesto incluye `artifact_id`, versión MLflow, Run ID, SHA-256,
semilla, commit de origen, release y hash de `requirements.lock`. Todas las
réplicas y reinicios reutilizan el mismo runtime incluido en la imagen.

El modelo académico, `Tweets.csv`, SQLite académico y artefactos MLflow
académicos no forman parte de la imagen publicada.

## Flujo CI/CD

`image-publish.yml` es un workflow reusable y manual. Ejecuta pruebas,
cobertura mínima de 80%, Ruff, compilación, build de la candidata, smoke tests
de esa misma imagen, publicación privada en GHCR, digest y actualización
declarativa del overlay Kustomize.

`gitops-kind-demo.yml` llama al workflow de publicación y después crea Kind,
instala Argo CD, configura la Application, espera `Synced`/`Healthy` y valida
HTTP. Los workflows permanecen solo con `workflow_dispatch` hasta recibir
autorización para activar un disparador automático.

## Autenticación

Se prioriza `GITHUB_TOKEN`, sin token personal permanente:

- `packages: write`: publicar la imagen privada en GHCR.
- `contents: write`: registrar el digest y commits de escenarios.
- `packages: read`: descargar la imagen privada en Kind.
- `contents: read`: checkout y lectura del repositorio.

Argo CD recibe un Secret temporal en `argocd` y Kubernetes recibe un
`imagePullSecret` temporal en `sentimentops-demo`. Ninguno se versiona, se
imprime o se publica como artefacto.

Si una política de la organización impide el uso de `GITHUB_TOKEN` para Argo
CD, la alternativa es un fine-grained token temporal con únicamente
`Contents: read` sobre este repositorio y `Packages: read` para la imagen, con
expiración corta. No se crea automáticamente ni se solicita por chat.

## Escenarios GitOps

Los escenarios están implementados en `scripts/gitops_scenarios.sh`:

- A: espera `Synced`/`Healthy`, Pods preparados, health, readiness y estado.
- B: comprueba la revisión Git publicada y su reconciliación efectiva mediante
  `status.sync.revision` de Argo CD.
- C: cambia temporalmente las réplicas a 2, mide la recuperación a 1 mediante
  `selfHeal` y aplica timeout de 180 segundos.
- D: crea una revisión Git temporal de configuración, espera reconciliación,
  ejecuta `git revert` como nueva revisión y verifica la recuperación.

C y D se ejecutan solo con `run_mutating_scenarios=true`, porque escriben
temporalmente en la rama de demostración. El drift de C es drift de
configuración Kubernetes; no es data drift del modelo.

## Presupuesto

- Publicación y smoke: máximo 15 minutos.
- Kind y Argo CD: máximo 20 minutos.
- Una ejecución inicial y como máximo dos reintentos justificados.
- Techo de trabajos principales: aproximadamente 105 minutos.

El importe facturado de cero no demuestra capacidad ilimitada. La cuota GHCR
no pudo verificarse mediante la API autenticada disponible y debe confirmarse
antes de publicar. No se habilita facturación.

La primera ejecución integral [46231372664](https://github.com/Papila9/sentimentops-ai-proyecto-final/actions/runs/46231372664) reutilizó correctamente el digest, pero Argo CD no alcanzó sincronización porque `public.ecr.aws` respondió HTTP 429 al descargar Redis. El único reintento permitido sustituye esa referencia del manifiesto de instalación de Argo CD por `redis:7.2-alpine`; la aplicación SentimentOps y su digest no cambian.

En la ejecución automática [46234042780](https://github.com/Papila9/sentimentops-ai-proyecto-final/actions/runs/46234042780), A aprobó y B creó el commit `4a693e8`, pero Argo CD no observó la nueva revisión dentro del polling. La corrección preventiva solicita un refresh `hard` de la Application después del push Git; no sustituye la reconciliación automática ni usa `kubectl apply` sobre la aplicación.

Las comprobaciones HTTP de B y D se ejecutan mediante Pods efímeros con
`curlimages/curl:8.10.1` y DNS interno del Service. Esto evita que un rollout
rompa un `port-forward` persistente; los Pods cliente se eliminan después de
cada comprobación.

## Preparación preventiva Fase 5E

Los tests de reconciliación ejercitan la misma función `is_reconciled` que
invoca `scripts/gitops_scenarios.sh`; no existe una implementación paralela.
La configuración usa referencias versionadas `sentimentops-api-config-v1` y
`v2`, y el cambio de nombre fuerza un rollout declarativo del Deployment.
`MAX_TEXT_LENGTH` se aplica también en la validación HTTP de FastAPI.

El trigger `push` de `gitops-demo` está preparado para el flujo automático,
pero esta corrección permanece local hasta verificar la cuota GHCR y autorizar
el push. Las pruebas funcionales A-D todavía no se consideran completadas.

El reintento [46231854152](https://github.com/Papila9/sentimentops-ai-proyecto-final/actions/runs/46231854152) alcanzó el escenario A con `Synced`, `Healthy`, Pod `1/1`, digest correcto, health y readiness aprobados. El escenario B creó correctamente el commit `3dd59d9`, pero el script aceptó el estado saludable anterior antes de observar la nueva revisión; el cambio aún tenía `5000` en Kubernetes. Se ejecutó el revert de limpieza `6d52d13` en `gitops-demo`. La corrección local pendiente añade espera explícita de `status.sync.revision` antes de aceptar B o D. C y D no se ejecutaron.

## Evidencias

Se conservarán Run ID, commit, imagen, digest, tamaño, versiones de
herramientas, Application Argo CD, revisiones Git, Pods, Deployments, Services,
HTTP, predicciones sintéticas, tiempos de despliegue, self-healing, rollback,
eventos y limpieza del clúster. Las evidencias serán agregadas y no contendrán
credenciales, textos reales, datasets ni modelos académicos.

## Incidente Fase 5C

La ejecución inicial [46229036259](https://github.com/Papila9/sentimentops-ai-proyecto-final/actions/runs/46229036259) falló en el smoke test de seguridad porque el workflow no forzaba UID `10001`; no publicó la imagen.

El segundo intento [46229342234](https://github.com/Papila9/sentimentops-ai-proyecto-final/actions/runs/46229342234) superó pruebas, build, smoke y publicación. Falló al instalar Argo CD por usar `kubectl apply` cliente sobre un CRD grande; se corrigió a `--server-side --force-conflicts`.

El tercer intento [46229869913](https://github.com/Papila9/sentimentops-ai-proyecto-final/actions/runs/46229869913) instaló Argo CD y alcanzó `Synced`, pero quedó `Progressing`: la Application apuntaba a `main` mientras el digest estaba en `gitops-demo`, dejando `REPLACE_WITH_PUBLISHED_DIGEST` en el Deployment. La corrección local selecciona `GITHUB_REF_NAME` antes del bootstrap. El límite de reintentos autorizado se alcanzó y esta corrección queda pendiente de ejecución remota.
