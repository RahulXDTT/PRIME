#!/usr/bin/env bash
# scripts/build_sandbox.sh — Build the PRIME sandbox Docker image
set -euo pipefail

echo "Building prime-sandbox Docker image..."
docker build -t prime-sandbox:latest ./sandbox/
echo "Done."
