#!/usr/bin/env bash
set -euo pipefail
: "${CONTEXT:?}" "${CLUSTER:?}" "${VPC_ID:?}" "${ALB_CHART_VERSION:?}" "${ALB_ROLE_ARN:?create IRSA role with official controller policy first}"
kubectl --context "$CONTEXT" -n kube-system create serviceaccount aws-load-balancer-controller --dry-run=client -o yaml | kubectl --context "$CONTEXT" apply -f -
kubectl --context "$CONTEXT" -n kube-system annotate sa aws-load-balancer-controller eks.amazonaws.com/role-arn="$ALB_ROLE_ARN" --overwrite
helm repo add eks https://aws.github.io/eks-charts
helm repo update
helm --kube-context "$CONTEXT" upgrade --install aws-load-balancer-controller eks/aws-load-balancer-controller --version "$ALB_CHART_VERSION" -n kube-system --set clusterName="$CLUSTER" --set region=ap-southeast-2 --set vpcId="$VPC_ID" --set serviceAccount.create=false --set serviceAccount.name=aws-load-balancer-controller --wait
