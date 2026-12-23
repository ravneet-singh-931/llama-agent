#!/usr/bin/env python3
"""Refresh source-bound validation, rendered HTML, and artifact-check receipts.

Pass --archify-cli with the path to Archify's archify.mjs CLI.
"""
from __future__ import annotations

import argparse
import hashlib
import json
# The local Archify CLI runs only as an argument list with shell execution disabled.
import subprocess  # nosec B404
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parents[1]
PANELS = ROOT / "panels"
MANIFEST = PANELS / "manifest.json"
ARCHIFY: Path | None = None


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def timestamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def save_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def run_json(args: list[str]) -> dict:
    command = ["node", str(ARCHIFY), *args]
    # Run the explicitly configured local CLI as a fixed argv list with no shell.
    result = subprocess.run(command, cwd=REPO, capture_output=True, text=True, check=False)  # nosec B603
    if result.returncode != 0:
        sys.stderr.write(result.stderr or result.stdout)
        raise SystemExit(f"Archify command failed ({result.returncode}): {' '.join(command)}")
    try:
        value = json.loads(result.stdout)
    except json.JSONDecodeError as error:
        sys.stderr.write(result.stdout[-4000:])
        raise SystemExit(f"Archify did not return JSON for {' '.join(command)}: {error}")
    if not isinstance(value, dict):
        raise SystemExit(f"Archify returned a non-object receipt for {' '.join(command)}")
    return value


def run_render(args: list[str]) -> None:
    command = ["node", str(ARCHIFY), *args]
    # Run the explicitly configured local CLI as a fixed argv list with no shell.
    result = subprocess.run(command, cwd=REPO, capture_output=True, text=True, check=False)  # nosec B603
    if result.returncode != 0:
        sys.stderr.write(result.stderr or result.stdout)
        raise SystemExit(f"Archify render failed ({result.returncode}): {' '.join(command)}")


def main() -> None:
    global ARCHIFY
    parser = argparse.ArgumentParser()
    parser.add_argument("--archify-cli", required=True, help="path to Archify's archify.mjs CLI")
    args = parser.parse_args()
    ARCHIFY = Path(args.archify_cli).expanduser().resolve()
    if not ARCHIFY.is_file():
        raise SystemExit(f"Archify CLI not found: {ARCHIFY}")
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    panels = manifest.get("panels", [])
    if len(panels) != 7:
        raise SystemExit(f"Expected seven panels in {MANIFEST}, found {len(panels)}")

    validation_results = []
    panel_sources: dict[str, tuple[Path, Path, str]] = {}
    for panel in panels:
        panel_id = panel["id"]
        source = ROOT / panel["source"]
        artifact = REPO / panel["artifact"]
        source_hash = sha256(source)
        if panel.get("sourceSha256") != source_hash:
            raise SystemExit(f"Panel manifest is stale for {panel_id}; rebuild panels before refreshing evidence")
        command_args = [
            "validate", "workflow", str(source.relative_to(REPO)),
            "--json", "--layout-json", "--quality", "showcase", "--repo-root", ".",
        ]
        validation = run_json(command_args)
        validation["panelSourceSha256"] = source_hash
        validation["qualityProfile"] = "showcase"
        validation["generatedAtUtc"] = timestamp()
        validation["archifyCommand"] = ["archify", *command_args]
        validation_path = PANELS / f"{panel_id}.validate.json"
        save_json(validation_path, validation)
        validation_results.append({
            "id": panel_id,
            "ok": validation.get("ok") is True,
            "diagnostics": len(validation.get("diagnostics", [])),
            "nodes": len(validation.get("nodes", [])),
            "edges": len(validation.get("edges", [])),
            "viewBox": validation.get("viewBox"),
        })
        panel_sources[panel_id] = (source, artifact, source_hash)

    failed_validation = [item for item in validation_results if not item["ok"] or item["diagnostics"]]
    if failed_validation:
        raise SystemExit(f"Showcase validation failed for: {[item['id'] for item in failed_validation]}")

    check_results = []
    for panel in panels:
        panel_id = panel["id"]
        source, artifact, source_hash = panel_sources[panel_id]
        artifact.parent.mkdir(parents=True, exist_ok=True)
        render_args = [
            "render", "workflow", str(source.relative_to(REPO)), str(artifact.relative_to(REPO)),
            "--quality", "showcase", "--repo-root", ".",
        ]
        run_render(render_args)
        if not artifact.is_file():
            raise SystemExit(f"Archify did not produce the expected artifact for {panel_id}: {artifact}")
        rendered = artifact.read_text(encoding="utf-8")
        normalized = "\n".join(line.rstrip() for line in rendered.splitlines()) + "\n"
        if normalized != rendered:
            artifact.write_text(normalized, encoding="utf-8")

        check_args = ["check", str(artifact.relative_to(REPO)), "--json"]
        artifact_check = run_json(check_args)
        artifact_check["panelSourceSha256"] = source_hash
        artifact_check["qualityProfile"] = "showcase"
        artifact_check["generatedAtUtc"] = timestamp()
        artifact_check["archifyCommand"] = ["archify", *check_args]
        check_path = PANELS / f"{panel_id}.check.json"
        save_json(check_path, artifact_check)

        check_results.append({
            "id": panel_id,
            "ok": artifact_check.get("ok") is True,
            "composition": artifact_check.get("composition", {}).get("status"),
            "profile": artifact_check.get("composition", {}).get("profile"),
            "checksPassed": sum(1 for item in artifact_check.get("checks", []) if item.get("ok") is True),
            "checksTotal": len(artifact_check.get("checks", [])),
            "artifactBytes": artifact.stat().st_size,
        })

    failed_check = [item for item in check_results if not item["ok"] or item["composition"] != "pass"
                    or item["profile"] != "showcase" or item["checksPassed"] != item["checksTotal"]]
    print(json.dumps({
        "validation": validation_results,
        "renderedArtifactChecks": check_results,
        "ok": not failed_check,
    }, ensure_ascii=False, indent=2))
    if failed_check:
        raise SystemExit(f"Rendered-artifact checks failed for: {[item['id'] for item in failed_check]}")


if __name__ == "__main__":
    main()
