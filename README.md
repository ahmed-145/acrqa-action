# ACR-QA GitHub Action

[![GitHub Marketplace](https://img.shields.io/badge/Marketplace-ACR--QA-purple?logo=github)](https://github.com/marketplace/actions/acr-qa-code-review)

ACR-QA 4.6.0 normalizes static findings from Bandit and Ruff (Python), ESLint (JavaScript no-eval and no-unused-vars) and Semgrep (bundled Go rules). Detection and severity gates run without an LLM. Optional Groq explanations are off by default. Providing a key sends rule IDs and finding messages to Groq. Explanations never change the gate.

## Quick Start

```yaml
- uses: ahmed-145/acrqa-action@v4.6.1
  with:
    target-dir: ./src
    fail-on: high
```

## Inputs

| Input | Description | Default |
|-------|-------------|---------|
| `target-dir` | Directory to scan | `.` |
| `fail-on` | Severity threshold to fail CI (`high`/`medium`/`low`/`none`) | `high` |
| `groq-key` | Groq API key for AI explanations (optional) | — |
| `repo-name` | Repository label for reports | `${{ github.repository }}` |
| `limit` | Max SARIF results (0 = unlimited). Counts and gate use all findings. | `0` |
| `output-sarif` | SARIF output file path | `acrqa-results.sarif` |

## Outputs

| Output | Description |
|--------|-------------|
| `findings-count` | Total findings detected |
| `high-count` | HIGH-severity count |
| `medium-count` | MEDIUM-severity count |
| `sarif-file` | Path to SARIF output |

## Full Example

```yaml
name: ACR-QA Security Review

on: [push, pull_request]

jobs:
  scan:
    runs-on: ubuntu-latest
    permissions:
      security-events: write   # required for SARIF upload
    steps:
      - uses: actions/checkout@v4

      - name: Run ACR-QA
        id: acrqa
        uses: ahmed-145/acrqa-action@v4.6.1
        with:
          target-dir: .
          fail-on: high

      - name: Upload SARIF to GitHub Security
        uses: github/codeql-action/upload-sarif@v3
        if: always()
        with:
          sarif_file: ${{ steps.acrqa.outputs.sarif-file }}

      - name: Report findings
        run: |
          echo "Total: ${{ steps.acrqa.outputs.findings-count }}"
          echo "HIGH:  ${{ steps.acrqa.outputs.high-count }}"
```

## About

Built as a KSIU Computer Science thesis project (2026). Ships on PyPI (`pip install acrqa`) and the GitHub Actions Marketplace.
