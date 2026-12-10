#!/usr/bin/env bash
set -euo pipefail
: "${CONTEXT:?explicit context required}" "${GITOPS_DIR:?local GitOps checkout required}" "${SSH_KEY:?private deploy key file required}"
mode=${1:?nonprod or prod}; [[ "$mode" == nonprod || "$mode" == prod ]] || exit 1
kubectl --context "$CONTEXT" -n argocd create secret generic taskflow-gitops-repo --from-literal=type=git --from-literal=url=git@github.com:Prem-krish-308/Taskflow-GitOps.git --from-file=sshPrivateKey="$SSH_KEY" --dry-run=client -o yaml | kubectl --context "$CONTEXT" apply -f -
kubectl --context "$CONTEXT" -n argocd label secret taskflow-gitops-repo argocd.argoproj.io/secret-type=repository --overwrite
kubectl --context "$CONTEXT" apply -f "$GITOPS_DIR/argocd/projects/$mode.yaml"
if [[ "$mode" == prod ]]; then envs=(prod); else envs=(dev qa preprod); fi
for e in "${envs[@]}"; do kubectl --context "$CONTEXT" apply -f "$GITOPS_DIR/argocd/$e/common-app.yaml"; done
# Sync common apps first; service apps are intentionally not applied here.
