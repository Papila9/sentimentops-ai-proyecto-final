# Validación académica de Fase 3B

La ejecución se realizó el 28 de noviembre de 2026 con el CSV externo `..\\datos\\datos_ini\\Tweets.csv`. El dataset no fue copiado al repositorio ni se registró el modelo. Las salidas completas permanecen localmente bajo `evidence/phase3b/` y esa carpeta está excluida de Git porque contiene el CSV procesado con textos reales.

## Reproducibilidad

El hash SHA-256 del dataset fue `ea94b23f41892b290dec3330bb8cf9cb6b8bc669eaae5f3a84c40f7b0de8f15e`. La ejecución nueva y Fase 2 usaron 14,640 filas, 11,712 de entrenamiento, 2,928 de prueba, fracción de prueba 0.2 y solapamiento de grupos 0.

La selección se realizó mediante `GridSearchCV` con `StratifiedGroupKFold`, únicamente sobre entrenamiento. Los cinco folds de la nueva ejecución reportaron solapamiento de grupos 0.

Resultados reproducidos:

| Modelo | Accuracy | F1 macro | ROC-AUC OVR macro | CV F1 macro |
|---|---:|---:|---:|---:|
| Regresión logística | 0.8135245902 | 0.7616207669 | 0.9193472223 | 0.7411235334 |
| Random Forest | 0.7387295082 | 0.6718568593 | 0.8699481659 | 0.6811596975 |
| DummyClassifier | 0.6267076503 | 0.2568409266 | 0.5000000000 | 0.2569054449 |

Las diferencias observadas sólo corresponden a tiempos de ejecución y latencia local; los resultados métricos y los hiperparámetros coinciden con Fase 2. Los umbrales no fueron modificados.

## Calidad y conflictos

El dataset no presentó valores nulos o textos vacíos: 0 filas. Presentó 234 filas con texto duplicado normalizado y 27 grupos con etiquetas conflictivas. La normalización colapsa espacios repetidos y mayúsculas/minúsculas para construir grupos.

La política actual conserva las filas, cuantifica duplicados y conflictos en el manifiesto y evita usar el mismo grupo en particiones distintas. No se excluyeron observaciones después de observar el conjunto de prueba. Se mantiene como deuda metodológica una decisión académica explícita sobre si los 27 grupos conflictivos deben pasar a revisión o excluirse en una futura versión; no se cambia en esta fase.

## McNemar

Las predicciones se generaron para el mismo conjunto de prueba y en el mismo orden. El reporte conserva una huella SHA-256 agregada del orden de índices, no las predicciones ni los textos.

| | Random Forest correcto | Random Forest incorrecto |
|---|---:|---:|
| Logística correcta | 2,024 | 358 |
| Logística incorrecta | 139 | 407 |

La suma es 2,928. Las tasas de acierto de la tabla son 0.8135245902 para logística y 0.7387295082 para Random Forest.

- Discordantes: 497.
- Estadístico con corrección de continuidad: 95.6217303823.
- p-value exacto bilateral binomial: 2.6327312481e-23.
- p-value bilateral aproximado chi-cuadrada, 1 grado de libertad: 1.3907147924e-22.

McNemar no prueba directamente diferencias de F1 macro. Además, las observaciones repetidas dentro de grupos limitan la independencia estadística asumida por estas aproximaciones.

## Evidencia completa local

El reporte completo no se publica porque su directorio contiene el CSV procesado con textos reales. Su ruta local es `evidence/phase3b/academic-rerun-2/pipeline_report.json`.
