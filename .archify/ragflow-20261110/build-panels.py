#!/usr/bin/env python3
"""Build showcase-sized Archify views without changing the full RAG graph.

The master workflow remains the source of truth. Every master edge is copied
byte-for-byte into exactly one panel; nodes may repeat at panel boundaries.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MASTER = ROOT / "ragflow.workflow.json"
PANELS_DIR = ROOT / "panels"

PANEL_PLAN = [
    {
        "id": "01-request-ingestion",
        "title": "RAG Flow · 1/7 — Request & ingestion",
        "subtitle": "Complete topology · panel 1 of 7 · identity, upload, cache, and request routing",
        "edge_ids": [
            "upload-identity",
            "question-identity",
            "owner-upload-validate",
            "validated-original",
            "original-simple-index",
            "original-optimized-index",
            "question-route",
            "route-cache",
            "cache-hit-reply",
            "cache-miss-profile",
        ],
        "card_indices": [],
    },
    {
        "id": "02-runtime-selection",
        "title": "RAG Flow · 2/7 — Runtime selection",
        "subtitle": "Complete topology · panel 2 of 7 · profile gates, fallback, and the selected query path",
        "edge_ids": [
            "simple-query-path",
            "optimized-query-path",
            "optimized-startup-error",
            "startup-degraded-mode",
            "profile-to-optimized-index",
        ],
        "card_indices": [0],
    },
    {
        "id": "03-index-storage",
        "title": "RAG Flow · 3/7 — Index writes & vector stores",
        "subtitle": "Complete topology · panel 3 of 7 · shared, gateway, and local persistence paths",
        "edge_ids": [
            "optimized-upsert-gateway",
            "optimized-upsert-shared",
            "optimized-upsert-local",
            "gateway-private-chroma",
        ],
        "card_indices": [1],
    },
    {
        "id": "04-retrieval-ranking",
        "title": "RAG Flow · 4/7 — Retrieval & ranking",
        "subtitle": "Complete topology · panel 4 of 7 · conditional vector paths, BM25, fusion, and reranking",
        "edge_ids": [
            "hybrid-vector-gateway",
            "hybrid-vector-shared",
            "hybrid-vector-local",
            "shared-vector-results",
            "shared-bm25-refresh",
            "bm25-query",
            "local-vector-results",
            "fusion-to-cross-encoder",
        ],
        "card_indices": [2],
    },
    {
        "id": "05-answer-verification",
        "title": "RAG Flow · 5/7 — Answer & verification",
        "subtitle": "Complete topology · panel 5 of 7 · context, checks, retries, and answer outcomes",
        "edge_ids": [
            "ranked-context",
            "simple-context",
            "hybrid-to-cross-encoder",
            "context-empty",
            "context-to-groq",
            "empty-to-reply",
            "groq-to-crag",
            "groq-thin-retry",
            "crag-retry",
            "crag-citation",
            "no-crag-citation",
            "retry-simple",
            "retry-optimized",
            "verified-citation-reply",
        ],
        "card_indices": [3],
    },
    {
        "id": "06-failure-outcomes",
        "title": "RAG Flow · 6/7 — Failure outcomes",
        "subtitle": "Complete topology · panel 6 of 7 · upload, indexing, and model error responses",
        "edge_ids": [
            "upload-validation-error",
            "index-write-error",
            "model-error",
            "error-to-caller",
        ],
        "card_indices": [],
    },
    {
        "id": "07-telemetry-persistence",
        "title": "RAG Flow · 7/7 — Telemetry & persistence",
        "subtitle": "Complete topology · panel 7 of 7 · metrics, traces, cache outcomes, and separate chat history",
        "edge_ids": [
            "retrieval-telemetry",
            "cache-telemetry",
            "crag-telemetry",
            "citation-telemetry",
            "runtime-telemetry",
            "fastapi-trace",
            "llm-trace",
            "chat-history-mirror",
        ],
        "card_indices": [4],
    },
]


def canonical_json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="verify existing panel sources without rewriting them")
    args = parser.parse_args()

    master_bytes = MASTER.read_bytes()
    master = json.loads(master_bytes)
    nodes = {node["id"]: node for node in master["nodes"]}
    edges = {edge["id"]: edge for edge in master["edges"]}
    if len(nodes) != len(master["nodes"]):
        raise SystemExit("Master workflow has duplicate node IDs")
    if len(edges) != len(master["edges"]):
        raise SystemExit("Master workflow has duplicate edge IDs")

    panel_edge_ids = [edge_id for panel in PANEL_PLAN for edge_id in panel["edge_ids"]]
    if len(panel_edge_ids) != len(set(panel_edge_ids)):
        raise SystemExit("A relationship is assigned to more than one panel")
    missing_edges = set(edges) - set(panel_edge_ids)
    unknown_edges = set(panel_edge_ids) - set(edges)
    if missing_edges or unknown_edges:
        raise SystemExit(f"Panel edge coverage mismatch: missing={sorted(missing_edges)}, unknown={sorted(unknown_edges)}")
    panel_card_indices = [index for panel in PANEL_PLAN for index in panel["card_indices"]]
    if len(panel_card_indices) != len(set(panel_card_indices)) \
            or set(panel_card_indices) != set(range(len(master.get("cards", [])))):
        raise SystemExit("Panel cards must preserve every master behavior note exactly once")

    panel_node_ids: set[str] = set()
    manifest_panels = []
    for panel in PANEL_PLAN:
        panel_edges = [copy.deepcopy(edges[edge_id]) for edge_id in panel["edge_ids"]]
        member_ids = {endpoint for edge in panel_edges for endpoint in (edge["from"], edge["to"])}
        ordered_nodes = [node_id for node_id in nodes if node_id in member_ids]
        if set(ordered_nodes) != member_ids:
            raise SystemExit(f"An edge endpoint is missing from the master nodes in {panel['id']}")
        panel_node_ids.update(ordered_nodes)
        if any(edge["from"] not in member_ids or edge["to"] not in member_ids for edge in panel_edges):
            raise SystemExit(f"Panel {panel['id']} has an edge with a missing endpoint")

        lane_ids = {nodes[node_id]["lane"] for node_id in ordered_nodes}
        panel_lanes = [copy.deepcopy(lane) for lane in master["lanes"] if lane["id"] in lane_ids]
        panel_meta = copy.deepcopy(master["meta"])
        panel_meta.update({
            "title": panel["title"],
            "subtitle": panel["subtitle"],
            "output": f"frontend/public/architecture/ragflow/panels/{panel['id']}.html",
            "quality_profile": "showcase",
        })
        panel_source = {
            "schema_version": master["schema_version"],
            "diagram_type": master["diagram_type"],
            "meta": panel_meta,
            "layout": copy.deepcopy(master["layout"]),
            "lanes": panel_lanes,
            "nodes": [copy.deepcopy(nodes[node_id]) for node_id in ordered_nodes],
            "edges": panel_edges,
            "cards": [copy.deepcopy(master["cards"][i]) for i in panel["card_indices"]],
        }
        output = PANELS_DIR / f"{panel['id']}.workflow.json"
        encoded = json.dumps(panel_source, ensure_ascii=False, indent=2) + "\n"
        if args.check:
            if not output.exists():
                raise SystemExit(f"Missing panel source: {output}")
            actual = json.loads(output.read_text(encoding="utf-8"))
            if canonical_json(actual) != canonical_json(panel_source):
                raise SystemExit(f"Panel source is stale or differs from the master: {output}")
        else:
            PANELS_DIR.mkdir(parents=True, exist_ok=True)
            output.write_text(encoded, encoding="utf-8")

        manifest_panels.append({
            "id": panel["id"],
            "title": panel["title"],
            "source": str(output.relative_to(ROOT)),
            "sourceSha256": hashlib.sha256(encoded.encode("utf-8")).hexdigest(),
            "artifact": panel_source["meta"]["output"],
            "nodeIds": ordered_nodes,
            "edgeIds": panel["edge_ids"],
            "cardIndices": panel["card_indices"],
            "nodes": len(ordered_nodes),
            "edges": len(panel_edges),
            "cards": len(panel_source["cards"]),
        })

    missing_nodes = set(nodes) - panel_node_ids
    unknown_nodes = panel_node_ids - set(nodes)
    if missing_nodes or unknown_nodes:
        raise SystemExit(f"Panel node coverage mismatch: missing={sorted(missing_nodes)}, unknown={sorted(unknown_nodes)}")

    manifest = {
        "schemaVersion": 1,
        "master": str(MASTER.relative_to(ROOT)),
        "masterSha256": hashlib.sha256(master_bytes).hexdigest(),
        "topology": {"uniqueNodes": len(nodes), "relationships": len(edges)},
        "masterSemantics": {
            "mainPath": copy.deepcopy(master.get("mainPath", [])),
            "phases": copy.deepcopy(master.get("phases", [])),
        },
        "partition": {
            "edgeAssignment": "exactly once",
            "nodeAssignment": "at least once; shared boundary nodes repeat across panels",
            "behaviorCardAssignment": "exactly once",
            "mainPathAndPhases": "preserved verbatim in masterSemantics; not passed to sub-view layout solver",
            "panelizedSourceRemainsAuthoritative": True,
        },
        "panels": manifest_panels,
    }
    manifest_path = PANELS_DIR / "manifest.json"
    manifest_text = json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
    if args.check:
        if not manifest_path.exists() or json.loads(manifest_path.read_text(encoding="utf-8")) != manifest:
            raise SystemExit(f"Panel manifest is stale: {manifest_path}")
    else:
        PANELS_DIR.mkdir(parents=True, exist_ok=True)
        manifest_path.write_text(manifest_text, encoding="utf-8")
    print(json.dumps({"ok": True, "nodes": len(nodes), "edges": len(edges),
                      "panels": [{"id": p["id"], "nodes": p["nodes"], "edges": p["edges"]}
                                 for p in manifest_panels]}, indent=2))


if __name__ == "__main__":
    main()
