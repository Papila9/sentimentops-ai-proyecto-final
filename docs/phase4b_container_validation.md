# Fase 4B: validación remota de contenerización

## Motivo y estrategia

El equipo local tiene Docker Desktop operativo según la verificación manual, pero el disco C dispone únicamente de 2.55 GB libres. Construir localmente la imagen, que instala MLflow y sus dependencias bloqueadas, no es seguro bajo esa restricción. La validación se ejecuta en un runner Ubuntu 24.04 de GitHub Actions, sin habilitar facturación ni servicios externos.

El workflow [container-validation.yml](../.github/workflows/container-validation.yml) se activa únicamente con `workflow_dispatch` para evitar ejecuciones automáticas y controlar el consumo de minutos.

## Arquitectura aislada

1. CI genera un pipeline TF-IDF + Regresión Logística sintético en SQLite y artefactos temporales.
2. Genera un manifiesto con modelo, versión, Run ID y SHA-256 del directorio de artefactos.
3. Construye la imagen desde [Dockerfile](../Dockerfile), sin copiar datasets, modelos académicos, evidencias ni bases SQLite.
4. Monta el runtime sintético en solo lectura y copia únicamente SQLite a `/tmp` para permitir la inicialización de MLflow.
5. Inicia el servicio como usuario UID 10001 y con filesystem raíz de solo lectura.
6. Ejecuta smoke tests, benchmarks, validación de Compose y rechazo de un artefacto alterado.

El modelo sintético no representa los resultados académicos y el registro académico nunca se monta ni se modifica.

## Evidencias

La ejecución publica únicamente reportes agregados en el artefacto `phase4b-container-validation`: build, manifiesto, health/readiness, metadata, predicciones sintéticas, benchmark, estado del contenedor, Compose y rechazo de integridad. No se publica el directorio runtime, SQLite ni el modelo.

## Rendimiento

Se ejecutan dos cargas: una básica de 30 solicitudes con concurrencia 3 y una de mayor carga de 100 solicitudes con concurrencia 8, ambas con calentamiento y textos sintéticos. Se registran p50, p95, p99, throughput, errores, disponibilidad, tamaño/ID de imagen, tiempo de build y `docker stats` cuando el runner lo permite.

Los resultados del runner no deben compararse directamente con el benchmark local: son hardware, sistema operativo, daemon Docker y cargas distintas.

## Seguridad y límites

- El hash esperado se pasa mediante variable de entorno y se compara antes de readiness.
- El smoke test comprueba que un artefacto alterado produce readiness `503`.
- Se verifica el usuario no root.
- No se publica GHCR ni se usa el modelo académico.
- La validación no sustituye un análisis de seguridad de imagen ni una prueba de carga de producción.

## Reproducción y capturas

Desde GitHub, abrir **Actions → Container validation → Run workflow** y conservar la página del workflow, el resumen exitoso y el artefacto descargable. Capturar también la configuración del workflow y el contenido agregado de los reportes, sin mostrar rutas personales, SQLite ni archivos del modelo.
## Run exitoso y ejecuciones de corrección

Las primeras ejecuciones de esta fase se conservaron y no se eliminaron:

| Run | Resultado | Causa verificada | Corrección |
|---|---|---|---|
| [46222011839](https://github.com/Papila9/sentimentops-ai-proyecto-final/actions/runs/46222011839) | Fallo | MLflow 3 devolvió un URI lógico `models:/m-...` al generar el runtime. | Resolución del artefacto mediante la metadata real del modelo. |
| [46222242819](https://github.com/Papila9/sentimentops-ai-proyecto-final/actions/runs/46222242819) | Fallo | En Linux se perdió la barra inicial al convertir `file:///...` a ruta local. | Conversión multiplataforma de URI `file://`. |
| [46222433546](https://github.com/Papila9/sentimentops-ai-proyecto-final/actions/runs/46222433546) | Fallo | `pyfunc.load_model` intentó escribir `registered_model_meta` en el montaje de solo lectura. | Uso de SQLite temporal; posteriormente se identificó que también era necesario evitar la mutación del origen. |
| [46222665450](https://github.com/Papila9/sentimentops-ai-proyecto-final/actions/runs/46222665450) | Fallo | La descarga MLflow seguía resolviendo el artefacto en el origen montado. | Cambio a `get_model_version_download_uri` y copia temporal escribible. |
| [46223358636](https://github.com/Papila9/sentimentops-ai-proyecto-final/actions/runs/46223358636) | Fallo | La descarga del URI lógico todavía ejecutaba la mutación del origen. | Se eliminó el uso de `download_artifacts` en la ruta de carga. |
| [46223732479](https://github.com/Papila9/sentimentops-ai-proyecto-final/actions/runs/46223732479) | Fallo | Confirmación del mismo comportamiento de MLflow antes de la corrección final. | Corrección final en `b62c3e6`. |
| [46224296697](https://github.com/Papila9/sentimentops-ai-proyecto-final/actions/runs/46224296697) | Éxito | Build, smoke tests, benchmarks, Compose e integridad aprobados. | `b62c3e6af89f453e2c8123adc426af7512d86ad4`. |

El artefacto agregado descargado del run exitoso contiene los siguientes
valores verificables:

- Imagen: `sha256:24ec0d58d8544f0c07840bdc59e6bfe6440601a08ec37f06e26f86da33c241c5`.
- Tamaño: `955413225` bytes.
- Tiempo de build: `56` segundos.
- CPU observada: `0.14%`.
- Memoria observada: `224 MiB / 7.746 GiB`.
- Smoke tests: health/readiness HTTP 200, predicción individual y batch HTTP 200, entradas inválidas HTTP 422.
- Artefacto alterado: readiness HTTP 503.
- Evidencia local recuperada: `evidence/phase4b/remote-46224296697/`; no se propone publicar ese directorio.
