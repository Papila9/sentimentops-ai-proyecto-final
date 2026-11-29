# GitOps demo

`base/` contiene los recursos declarativos de la API y `overlays/demo/` fija la
imagen de demostración. `argocd/application-demo.yaml` es instalado una sola
vez como bootstrap; después, Argo CD reconcilia la aplicación desde Git.

La imagen no contiene el modelo académico. El `initContainer` genera un modelo
sintético en un `emptyDir`, escribe su manifiesto de integridad y el contenedor
principal carga ese manifiesto antes de iniciar FastAPI.
