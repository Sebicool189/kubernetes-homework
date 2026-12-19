# BHS9W8HW Helm Chart

Helm chart for deploying the Two-Tier Web Application (Nginx frontend, Python backend, HPA, and Load Generator) into the `bhs9w8` namespace.

## Usage

```bash
helm lint ./helm/webapp
helm upgrade --install webapp ./helm/webapp --namespace bhs9w8 --create-namespace
helm status webapp -n bhs9w8
helm uninstall webapp -n bhs9w8
```
