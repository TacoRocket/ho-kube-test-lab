#!/bin/sh

set -eu

ROOT_DIR=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
GENERATED_DIR="$ROOT_DIR/.generated"
KUBECONFIG_DIR="$GENERATED_DIR/kubeconfig"
KUBECONFIG_PATH="$KUBECONFIG_DIR/ho-kube-test-lab.kubeconfig"
VIEWPOINT_DIR="$KUBECONFIG_DIR/viewpoints"
STATE_DIR="$GENERATED_DIR/state"
CLUSTER_NAME="ho-kube-test-lab"
KIND_CONFIG="$ROOT_DIR/platforms/kind/cluster.yaml"
MANIFEST_DIR="$ROOT_DIR/manifests/base"
PAYMENTS_NAMESPACE="payments"
OPS_NAMESPACE="ops"
SHARED_NAMESPACE="shared-services"
STORE_FRONT_DEPLOYMENT="storefront"
NODE_DEBUGGER_DAEMONSET="node-debugger"
DEV_SERVICE_ACCOUNT="payments-dev"
LOW_PRIV_SERVICE_ACCOUNT="payments-support"
ADMIN_KUBECONFIG_PATH="$VIEWPOINT_DIR/admin.kubeconfig"
DEV_KUBECONFIG_PATH="$VIEWPOINT_DIR/dev.kubeconfig"
LOW_PRIV_KUBECONFIG_PATH="$VIEWPOINT_DIR/low-privilege.kubeconfig"

mkdir -p "$GENERATED_DIR" "$KUBECONFIG_DIR" "$VIEWPOINT_DIR" "$STATE_DIR"

require_command() {
  command -v "$1" >/dev/null 2>&1 || {
    printf 'Missing required command: %s\n' "$1" >&2
    exit 1
  }
}

docker_is_running() {
  docker info >/dev/null 2>&1
}

kind_cluster_exists() {
  kind get clusters 2>/dev/null | grep -Fx "$CLUSTER_NAME" >/dev/null 2>&1
}

use_generated_kubeconfig() {
  export KUBECONFIG="$KUBECONFIG_PATH"
}

ensure_kind_kubeconfig() {
  mkdir -p "$KUBECONFIG_DIR"
  kind get kubeconfig --name "$CLUSTER_NAME" >"$KUBECONFIG_PATH"
}

apply_base_manifests() {
  kubectl apply -k "$MANIFEST_DIR"
}

require_lab_namespaces() {
  kubectl get namespace "$PAYMENTS_NAMESPACE" "$OPS_NAMESPACE" "$SHARED_NAMESPACE" >/dev/null
}

wait_for_lab_readiness() {
  kubectl rollout status deployment/"$STORE_FRONT_DEPLOYMENT" -n "$PAYMENTS_NAMESPACE" --timeout=180s
  kubectl rollout status daemonset/"$NODE_DEBUGGER_DAEMONSET" -n "$OPS_NAMESPACE" --timeout=180s
  kubectl get service/"$STORE_FRONT_DEPLOYMENT" -n "$PAYMENTS_NAMESPACE" >/dev/null
}

storefront_nodeport() {
  kubectl get service/"$STORE_FRONT_DEPLOYMENT" -n "$PAYMENTS_NAMESPACE" \
    -o jsonpath='{.spec.ports[0].nodePort}'
}

write_service_account_kubeconfig() {
  output_path="$1"
  user_name="$2"
  namespace="$3"
  service_account="$4"
  cluster_server=$(kubectl config view --raw -o jsonpath='{.clusters[0].cluster.server}')
  cluster_ca=$(kubectl config view --raw -o jsonpath='{.clusters[0].cluster.certificate-authority-data}')
  token=$(kubectl -n "$namespace" create token "$service_account" --duration=24h)

  cat >"$output_path" <<EOF
apiVersion: v1
kind: Config
clusters:
  - name: $CLUSTER_NAME
    cluster:
      certificate-authority-data: $cluster_ca
      server: $cluster_server
contexts:
  - name: ${user_name}@${CLUSTER_NAME}
    context:
      cluster: $CLUSTER_NAME
      namespace: $namespace
      user: $user_name
current-context: ${user_name}@${CLUSTER_NAME}
users:
  - name: $user_name
    user:
      token: $token
EOF
}

generate_viewpoint_kubeconfigs() {
  cp "$KUBECONFIG_PATH" "$ADMIN_KUBECONFIG_PATH"
  write_service_account_kubeconfig "$DEV_KUBECONFIG_PATH" "payments-dev" "$PAYMENTS_NAMESPACE" "$DEV_SERVICE_ACCOUNT"
  write_service_account_kubeconfig "$LOW_PRIV_KUBECONFIG_PATH" "payments-support" "$PAYMENTS_NAMESPACE" "$LOW_PRIV_SERVICE_ACCOUNT"
}

print_generated_paths() {
  printf 'Cluster name: %s\n' "$CLUSTER_NAME"
  printf 'Generated kubeconfig: %s\n' "$KUBECONFIG_PATH"
  printf 'Admin viewpoint kubeconfig: %s\n' "$ADMIN_KUBECONFIG_PATH"
  printf 'Dev viewpoint kubeconfig: %s\n' "$DEV_KUBECONFIG_PATH"
  printf 'Low-privilege viewpoint kubeconfig: %s\n' "$LOW_PRIV_KUBECONFIG_PATH"
}
