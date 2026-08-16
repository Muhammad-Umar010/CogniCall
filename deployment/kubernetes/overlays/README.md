# Kubernetes overlay patches
# Add these resources to overlay kustomization.yaml resources list:
#   - ../../base/ai-services.yaml
#   - ../../base/ingress.yaml
#   - ../../base/configmap.yaml
#   - ../../base/hpa.yaml

## New base resources (added in foundation completion)
- `ai-services.yaml` — AI voice processing deployment + service
- `ingress.yaml` — TLS ingress with WebSocket support
- `configmap.yaml` — Non-secret application configuration
- `secrets.yaml.example` — Secret template (do not commit real values)
- `hpa.yaml` — Horizontal pod autoscaler for backend
- `kustomization.yaml` — Base kustomization aggregating all resources
