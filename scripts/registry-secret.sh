#!/usr/bin/env bash
set -euo pipefail
: "${REGISTRY:?registry host required}" "${REG_USER:?username required}" "${REG_TOKEN:?read-only token required}" "${CONTEXT:?explicit kube context required}"
for env in "$@"; do
  [[ "$env" =~ ^(dev|qa|preprod|prod)$ ]] || exit 1
  kubectl --context "$CONTEXT" create namespace "taskflow-$env" --dry-run=client -o yaml | kubectl --context "$CONTEXT" apply -f -
  kubectl --context "$CONTEXT" -n "taskflow-$env" create secret docker-registry taskflow-registry --docker-server="$REGISTRY" --docker-username="$REG_USER" --docker-password="$REG_TOKEN" --dry-run=client -o yaml | kubectl --context "$CONTEXT" apply -f -
done
