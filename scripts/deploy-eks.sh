#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
K8S_DIR="${ROOT_DIR}/scripts/k8s"

if [[ -f "${ROOT_DIR}/.env" ]]; then
  set -a
  # shellcheck disable=SC1091
  source "${ROOT_DIR}/.env"
  set +a
fi

AWS_REGION="${AWS_REGION:-us-east-1}"
ECR_REPOSITORY="${ECR_REPOSITORY:-hr-support-assistant}"
EKS_CLUSTER_NAME="${EKS_CLUSTER_NAME:-hr-support-cluster}"
EKS_NODE_TYPE="${EKS_NODE_TYPE:-t3.medium}"
EKS_NODE_COUNT="${EKS_NODE_COUNT:-1}"
CREATE_EKS_CLUSTER="${CREATE_EKS_CLUSTER:-false}"
IMAGE_TAG="${IMAGE_TAG:-latest}"
NAMESPACE="${NAMESPACE:-hr-support}"
APP_NAME="${APP_NAME:-hr-support-assistant}"
INTERNAL_LB_NAME="${INTERNAL_LB_NAME:-hr-support-internal}"
LOAD_BALANCER_NAME="${LOAD_BALANCER_NAME:-hr-support-lb}"
DEPLOY_DEPENDENCIES="${DEPLOY_DEPENDENCIES:-true}"
SKIP_BUILD="${SKIP_BUILD:-false}"
SKIP_PUSH="${SKIP_PUSH:-false}"
DOCKER_PLATFORM="${DOCKER_PLATFORM:-linux/amd64}"
RECREATE_LOAD_BALANCER="${RECREATE_LOAD_BALANCER:-false}"
LB_WAIT_TIMEOUT="${LB_WAIT_TIMEOUT:-300}"

LANGSMITH_TRACING="${LANGSMITH_TRACING:-false}"
LANGSMITH_API_KEY="${LANGSMITH_API_KEY:-}"
LANGSMITH_PROJECT="${LANGSMITH_PROJECT:-hr-support-dev}"
LANGSMITH_ENDPOINT="${LANGSMITH_ENDPOINT:-https://api.smith.langchain.com}"
MONGODB_URI="${MONGODB_URI:-}"
MONGODB_DB_NAME="${MONGODB_DB_NAME:-hr_support}"
MONGODB_COLLECTION="${MONGODB_COLLECTION:-policy_chunks}"
MONGODB_VECTOR_INDEX="${MONGODB_VECTOR_INDEX:-policy_vector_index}"

AWS_ACCOUNT_ID="$(aws sts get-caller-identity --query Account --output text)"
ECR_REGISTRY="${AWS_ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com"
ECR_IMAGE="${ECR_REGISTRY}/${ECR_REPOSITORY}:${IMAGE_TAG}"

require_cmd() {
  if ! command -v "$1" >/dev/null 2>&1; then
    echo "error: required command not found: $1" >&2
    exit 1
  fi
}

render_manifest() {
  local manifest="$1"
  export NAMESPACE APP_NAME ECR_IMAGE INTERNAL_LB_NAME LOAD_BALANCER_NAME
  export AWS_REGION LANGSMITH_TRACING LANGSMITH_API_KEY LANGSMITH_PROJECT LANGSMITH_ENDPOINT
  export MONGODB_URI MONGODB_DB_NAME MONGODB_COLLECTION MONGODB_VECTOR_INDEX
  envsubst < "${manifest}"
}

apply_manifest() {
  local manifest="$1"
  render_manifest "${manifest}" | kubectl apply -f -
}

recreate_load_balancer_if_needed() {
  if [[ "${RECREATE_LOAD_BALANCER}" != "true" ]]; then
    return
  fi
  if kubectl get svc "${LOAD_BALANCER_NAME}" -n "${NAMESPACE}" >/dev/null 2>&1; then
    echo "Recreating load balancer service..."
    kubectl delete svc "${LOAD_BALANCER_NAME}" -n "${NAMESPACE}" --wait=true
  fi
}

ensure_ecr_repository() {
  if aws ecr describe-repositories --repository-names "${ECR_REPOSITORY}" --region "${AWS_REGION}" >/dev/null 2>&1; then
    echo "ECR repository exists: ${ECR_REPOSITORY}"
    return
  fi

  echo "Creating ECR repository: ${ECR_REPOSITORY}"
  aws ecr create-repository \
    --repository-name "${ECR_REPOSITORY}" \
    --image-scanning-configuration scanOnPush=true \
    --region "${AWS_REGION}" >/dev/null
}

login_ecr() {
  aws ecr get-login-password --region "${AWS_REGION}" \
    | docker login --username AWS --password-stdin "${ECR_REGISTRY}"
}

build_and_push_image() {
  if [[ "${SKIP_BUILD}" != "true" ]]; then
    echo "Building Docker image for ${DOCKER_PLATFORM}..."
    docker build --platform "${DOCKER_PLATFORM}" -t "${ECR_REPOSITORY}:${IMAGE_TAG}" "${ROOT_DIR}"
    docker tag "${ECR_REPOSITORY}:${IMAGE_TAG}" "${ECR_IMAGE}"
  fi

  if [[ "${SKIP_PUSH}" != "true" ]]; then
    echo "Pushing image to ECR: ${ECR_IMAGE}"
    docker push "${ECR_IMAGE}"
  fi
}

list_eks_clusters() {
  aws eks list-clusters --region "${AWS_REGION}" --query 'clusters' --output text 2>/dev/null \
    | tr '\t' '\n' \
    | sed '/^$/d'
}

eks_cluster_exists() {
  aws eks describe-cluster \
    --name "${EKS_CLUSTER_NAME}" \
    --region "${AWS_REGION}" >/dev/null 2>&1
}

ensure_eks_cluster() {
  if eks_cluster_exists; then
    echo "EKS cluster found: ${EKS_CLUSTER_NAME}"
    return
  fi

  if [[ "${CREATE_EKS_CLUSTER}" == "true" ]]; then
    require_cmd eksctl
    echo "Creating EKS cluster (this takes ~15 minutes): ${EKS_CLUSTER_NAME}"
    eksctl create cluster \
      --name "${EKS_CLUSTER_NAME}" \
      --region "${AWS_REGION}" \
      --nodes "${EKS_NODE_COUNT}" \
      --node-type "${EKS_NODE_TYPE}" \
      --with-oidc
    return
  fi

  local available
  available="$(list_eks_clusters || true)"
  echo "error: EKS cluster '${EKS_CLUSTER_NAME}' not found in region ${AWS_REGION}." >&2
  if [[ -n "${available}" ]]; then
    echo "Available clusters in ${AWS_REGION}:" >&2
    echo "${available}" | sed 's/^/  - /' >&2
    echo "Set EKS_CLUSTER_NAME to one of the clusters above and re-run." >&2
  else
    echo "No EKS clusters exist in ${AWS_REGION}." >&2
    echo "Create one first, then re-run:" >&2
    echo "  CREATE_EKS_CLUSTER=true ./scripts/deploy-eks.sh" >&2
    echo "Or set EKS_CLUSTER_NAME in .env to an existing cluster name." >&2
  fi
  exit 1
}

configure_kubectl() {
  echo "Configuring kubectl for EKS cluster: ${EKS_CLUSTER_NAME}"
  aws eks update-kubeconfig \
    --name "${EKS_CLUSTER_NAME}" \
    --region "${AWS_REGION}" >/dev/null
}

verify_app_pods() {
  echo "Waiting for app pods to become ready..."
  if kubectl wait --for=condition=Ready pod -l "app=${APP_NAME}" -n "${NAMESPACE}" --timeout=300s; then
    return 0
  fi

  echo "error: app pods are not ready" >&2
  kubectl get pods -n "${NAMESPACE}" -l "app=${APP_NAME}" >&2 || true
  kubectl describe pods -n "${NAMESPACE}" -l "app=${APP_NAME}" >&2 | tail -40 || true
  exit 1
}

wait_for_load_balancer() {
  local hostname=""
  local elapsed=0

  echo "Waiting for internet-facing load balancer (${LOAD_BALANCER_NAME})..."
  while [[ "${elapsed}" -lt "${LB_WAIT_TIMEOUT}" ]]; do
    hostname="$(kubectl get svc "${LOAD_BALANCER_NAME}" -n "${NAMESPACE}" \
      -o jsonpath='{.status.loadBalancer.ingress[0].hostname}' 2>/dev/null || true)"
    if [[ -n "${hostname}" ]]; then
      echo
      echo "Deployment complete."
      echo "Internal service: ${INTERNAL_LB_NAME}.${NAMESPACE}.svc.cluster.local"
      echo "Internet URL:     http://${hostname}"
      echo "Health check:     http://${hostname}/api/health"
      return 0
    fi
    sleep 5
    elapsed=$((elapsed + 5))
    printf "."
  done

  echo
  echo "warning: load balancer hostname not ready after ${LB_WAIT_TIMEOUT}s" >&2
  kubectl get svc "${LOAD_BALANCER_NAME}" -n "${NAMESPACE}" || true
  exit 1
}

main() {
  require_cmd aws
  require_cmd docker
  require_cmd kubectl
  require_cmd envsubst

  echo "AWS account:  ${AWS_ACCOUNT_ID}"
  echo "AWS region:   ${AWS_REGION}"
  echo "ECR image:    ${ECR_IMAGE}"
  echo "EKS cluster:  ${EKS_CLUSTER_NAME}"
  echo "Namespace:    ${NAMESPACE}"

  ensure_eks_cluster
  configure_kubectl
  ensure_ecr_repository
  login_ecr
  build_and_push_image

  apply_manifest "${K8S_DIR}/namespace.yaml"

  if [[ "${DEPLOY_DEPENDENCIES}" == "true" ]]; then
    apply_manifest "${K8S_DIR}/postgres.yaml"
    apply_manifest "${K8S_DIR}/redis.yaml"
    kubectl rollout status deployment/postgres -n "${NAMESPACE}" --timeout=180s
    kubectl rollout status deployment/redis -n "${NAMESPACE}" --timeout=120s
  fi

  recreate_load_balancer_if_needed
  apply_manifest "${K8S_DIR}/app.yaml"
  kubectl rollout status "deployment/${APP_NAME}" -n "${NAMESPACE}" --timeout=300s
  verify_app_pods
  wait_for_load_balancer
}

main "$@"
