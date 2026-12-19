#!/bin/bash
set -e

if ! command -v helm &> /dev/null; then
    echo "Helm is not installed."
    exit 1
fi

RELEASE_NAME="webapp"
NAMESPACE="bhs9w8"
CHART_PATH="./helm/webapp"

helm upgrade --install "$RELEASE_NAME" "$CHART_PATH" \
    --namespace "$NAMESPACE" \
    --create-namespace

helm status "$RELEASE_NAME" -n "$NAMESPACE"
