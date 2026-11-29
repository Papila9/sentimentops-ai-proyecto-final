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
