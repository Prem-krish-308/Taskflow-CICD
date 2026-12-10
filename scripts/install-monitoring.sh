#!/usr/bin/env bash
set -euo pipefail
: "${CONTEXT:?}" "${GITOPS_DIR:?}" "${MONITORING_CHART_VERSION:?choose a compatible pinned chart version}"
mode=${1:?nonprod or prod}; [[ "$mode" == nonprod || "$mode" == prod ]] || exit 1
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update
helm --kube-context "$CONTEXT" upgrade --install monitoring prometheus-community/kube-prometheus-stack --version "$MONITORING_CHART_VERSION" -n monitoring --create-namespace -f "$GITOPS_DIR/monitoring/$mode-values.yaml" --wait --timeout 15m
kubectl --context "$CONTEXT" apply -f "$GITOPS_DIR/monitoring/dashboard-configmap.yaml" -f "$GITOPS_DIR/monitoring/alerts.yaml"
