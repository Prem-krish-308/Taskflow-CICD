
#!/usr/bin/env bash
set -euo pipefail

: "${CONTEXT:?Kubernetes context required}"
: "${ARGOCD_VERSION:?Argo CD version required}"

BASE_URL="https://raw.githubusercontent.com/argoproj/argo-cd/${ARGOCD_VERSION}/manifests"

echo "Installing Argo CD on ${CONTEXT}"

# 1. Create namespace
kubectl --context "$CONTEXT" create namespace argocd \
    --dry-run=client -o yaml | \
    kubectl --context "$CONTEXT" apply -f -

# 2. Install CRDs first
for CRD in application applicationset appproject; do
    kubectl --context "$CONTEXT" apply --server-side \
        -f "${BASE_URL}/crds/${CRD}-crd.yaml"
done

# 3. Wait for CRDs to register
for CRD in applications applicationsets appprojects; do
    kubectl --context "$CONTEXT" wait \
        --for=condition=Established \
        "crd/${CRD}.argoproj.io" \
        --timeout=120s
done

# 4. Install Argo CD components
kubectl --context "$CONTEXT" apply --server-side \
    -n argocd \
    -f "${BASE_URL}/install.yaml"

# 5. Wait for deployments
kubectl --context "$CONTEXT" -n argocd \
    rollout status deployment --timeout=300s

# 6. Wait for application controller
kubectl --context "$CONTEXT" -n argocd \
    rollout status statefulset/argocd-application-controller \
    --timeout=300s

echo "Argo CD installation completed successfully."
