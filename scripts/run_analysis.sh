#!/usr/bin/env bash
# scripts/run_analysis.sh — Quick analysis helper
#
# Usage:
#   ./scripts/run_analysis.sh path/to/report.pdf "Company Name"

set -euo pipefail

PDF_PATH="${1:?Usage: $0 <pdf_path> [company_name]}"
COMPANY="${2:-}"

echo "=== PRIME Analysis Pipeline ==="
echo "PDF: ${PDF_PATH}"
echo "Company: ${COMPANY:-auto-detect}"
echo ""

if [[ -n "${COMPANY}" ]]; then
    prime analyze-pdf "${PDF_PATH}" --company "${COMPANY}" --excel
else
    prime analyze-pdf "${PDF_PATH}" --excel
fi

echo ""
echo "=== Done ==="
