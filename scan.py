"""Run pinned tools through the published ACR-QA normalizers without a database."""

import json
import os
import subprocess
from collections import Counter
from importlib.metadata import version
from pathlib import Path
from urllib.parse import quote

import CORE
from CORE.adapters.js_adapter import JavaScriptAdapter
from CORE.engines.normalizer import normalize_bandit, normalize_ruff, normalize_semgrep

LEVELS = {"high": "error", "medium": "warning", "low": "note"}
RANK = {"none": 4, "high": 3, "medium": 2, "low": 1}


def run(*args, allowed=(0, 1)):
    result = subprocess.run(args, stdout=subprocess.PIPE)
    if result.returncode not in allowed:
        raise RuntimeError(f"{args[0]} exited with {result.returncode}")
    return json.loads(result.stdout)


def scan(target):
    if any(target.rglob("*.py")):
        bandit = run("bandit", "-q", "-r", str(target), "-f", "json")
        if bandit["errors"]:
            raise RuntimeError(bandit["errors"])
        yield from normalize_bandit(bandit)
        yield from normalize_ruff(
            run(
                "ruff",
                "check",
                "--isolated",
                "--no-cache",
                "--output-format=json",
                str(target),
            )
        )
    if any(target.rglob("*.js")):
        # Never execute a checked-out ESLint configuration.
        data = run(
            "eslint",
            "--no-config-lookup",
            "--rule",
            "no-eval:error",
            "--rule",
            "no-unused-vars:warn",
            "-f",
            "json",
            str(target),
        )
        if any(file["fatalErrorCount"] for file in data):
            raise RuntimeError("ESLint could not parse JavaScript")
        yield from JavaScriptAdapter(target).normalize_eslint(data)
    if any(target.rglob("*.go")):
        rules = Path(CORE.__file__).parent / "TOOLS/semgrep/go-rules.yml"
        data = run(
            "semgrep",
            "scan",
            "--no-git-ignore",
            "--config",
            str(rules),
            "--json",
            "--strict",
            "--metrics=off",
            "--disable-version-check",
            str(target),
            allowed=(0,),
        )
        yield from normalize_semgrep(data)


def sarif_result(finding, client):
    message = finding.message
    if client:
        try:
            response = client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[
                    {
                        "role": "user",
                        "content": f"Explain {finding.original_rule_id}: {message}",
                    }
                ],
                max_tokens=200,
            )
            message += "\n" + response.choices[0].message.content
        except Exception:
            print("::warning::Groq explanation unavailable")
    path = Path(finding.file).resolve().relative_to(Path.cwd())
    return {
        "ruleId": finding.canonical_rule_id,
        "level": LEVELS[finding.severity],
        "message": {"text": message},
        "locations": [
            {
                "physicalLocation": {
                    "artifactLocation": {"uri": quote(path.as_posix())},
                    "region": {"startLine": max(1, finding.line)},
                }
            }
        ],
    }


def main():
    target = Path(os.getenv("ACRQA_TARGET_DIR", ".")).resolve(strict=True)
    target.relative_to(Path.cwd())
    threshold = os.getenv("ACRQA_FAIL_ON", "high").lower()
    limit = int(os.getenv("ACRQA_LIMIT", "0"))
    output = os.getenv("ACRQA_OUTPUT_SARIF", "acrqa-results.sarif")
    if (
        not target.is_dir()
        or threshold not in RANK
        or limit < 0
        or any(c in output for c in "\r\n")
    ):
        raise ValueError("Invalid scan inputs")

    key = os.environ.pop("GROQ_API_KEY_1", "")
    findings = sorted(
        scan(target),
        key=lambda f: (-RANK[f.severity], f.file, f.line, f.original_rule_id),
    )
    counts = Counter(f.severity for f in findings)
    if output:
        client = None
        if key:
            from groq import Groq

            client = Groq(api_key=key)
        report = {
            "version": "2.1.0",
            "runs": [
                {
                    "tool": {"driver": {"name": "ACR-QA", "version": version("acrqa")}},
                    "automationDetails": {"id": os.getenv("ACRQA_REPO_NAME", "local")},
                    "results": [
                        sarif_result(f, client) for f in findings[: limit or None]
                    ],
                }
            ],
        }
        Path(output).write_text(json.dumps(report, indent=2) + "\n")

    print(
        f"ACR-QA {version('acrqa')}: {len(findings)} finding(s) "
        f"({counts['high']} high, {counts['medium']} medium, {counts['low']} low)"
    )
    if os.getenv("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as stream:
            print(f"findings-count={len(findings)}", file=stream)
            print(f"high-count={counts['high']}", file=stream)
            print(f"medium-count={counts['medium']}", file=stream)
            print(f"sarif-file={output}", file=stream)
    if any(RANK[level] >= RANK[threshold] for level in counts):
        print(f"::error::Findings at or above {threshold}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
