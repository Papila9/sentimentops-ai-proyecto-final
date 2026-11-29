# Cierre documental de Fase 3C

## Ejecuciones verificadas

| Run | Resultado | Causa o evidencia |
|---|---|---|
| [46217058439](https://github.com/Papila9/sentimentops-ai-proyecto-final/actions/runs/46217058439) | Fallo | `ubuntu-latest` resolvió a Ubuntu 26.04 y Python 3.13.3 no estaba disponible para x64. |
| [46217342286](https://github.com/Papila9/sentimentops-ai-proyecto-final/actions/runs/46217342286) | Fallo | `requirements.lock` declaraba `graphql-relay==3.4.3`, versión inexistente en PyPI. |
| [46217645814](https://github.com/Papila9/sentimentops-ai-proyecto-final/actions/runs/46217645814) | Éxito | Ubuntu 24.04, Python 3.13.3, lock corregido, 19 pruebas y cobertura 89.90%. |

## Correcciones

- Commit `a837f45`: runner `ubuntu-24.04` y acciones mantenidas.
- Commit `7e4d89b`: `graphql-relay==3.2.0` en el lockfile.
- El workflow no usa `continue-on-error` para controles obligatorios.
- El pipeline sintético ejecuta `--no-register --no-promote`.

La advertencia de Node.js 20 no fue la causa directa de los fallos. Las acciones se actualizaron a versiones mantenidas en la corrección.

## Preservación de evidencias

El artefacto remoto publicado por la ejecución exitosa es [phase3-validation-reports](https://github.com/Papila9/sentimentops-ai-proyecto-final/actions/runs/46217645814/artifacts/15293016123). Los resultados históricos no fueron sobrescritos.
