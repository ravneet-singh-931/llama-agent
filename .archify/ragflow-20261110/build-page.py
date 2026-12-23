#!/usr/bin/env python3
"""Gate and assemble the complete panelized RAG workflow page.

The page is written only after every panel has a passing Archify Showcase
receipt and the union of panel sources exactly matches the 28/53 master graph.
"""
from __future__ import annotations

import hashlib
import html
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parents[1]
MASTER = ROOT / "ragflow.workflow.json"
MANIFEST_PATH = ROOT / "panels" / "manifest.json"
PUBLIC_ROOT = REPO / "frontend" / "public" / "architecture"
PAGE_PATH = PUBLIC_ROOT / "ragflow.html"
RECEIPT_PATH = ROOT / "panelized-receipt.json"


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def main() -> None:
    master_bytes = MASTER.read_bytes()
    master = json.loads(master_bytes)
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    if sha256(master_bytes) != manifest.get("masterSha256"):
        raise SystemExit("Panel manifest is stale: the master workflow has changed")
    expected_master_semantics = {
        "mainPath": master.get("mainPath", []),
        "phases": master.get("phases", []),
    }
    if canonical(manifest.get("masterSemantics", {})) != canonical(expected_master_semantics):
        raise SystemExit("Panel manifest does not preserve the exact master mainPath and phases")
    if master.get("diagram_type") != "workflow":
        raise SystemExit("The panel master is not an Archify workflow")

    master_nodes = {node["id"]: node for node in master["nodes"]}
    master_edges = {edge["id"]: edge for edge in master["edges"]}
    master_cards = master.get("cards", [])
    if len(master_nodes) != 28 or len(master_edges) != 53:
        raise SystemExit(f"Expected a 28-node/53-edge master; found {len(master_nodes)}/{len(master_edges)}")
    if len(master_nodes) != len(master["nodes"]) or len(master_edges) != len(master["edges"]):
        raise SystemExit("The master workflow contains duplicate node or edge IDs")

    seen_nodes: dict[str, str] = {}
    seen_edges: set[str] = set()
    seen_cards: set[int] = set()
    panel_records = []
    panel_html = []
    panels = manifest.get("panels", [])
    if len(panels) != 7:
        raise SystemExit(f"Expected seven coordinated panels; found {len(panels)}")

    for index, panel in enumerate(panels, start=1):
        panel_id = panel["id"]
        source_path = ROOT / panel["source"]
        validation_path = ROOT / "panels" / f"{panel_id}.validate.json"
        artifact_check_path = ROOT / "panels" / f"{panel_id}.check.json"
        artifact_path = REPO / panel["artifact"]
        source_bytes = source_path.read_bytes()
        source_sha256 = sha256(source_bytes)
        source = json.loads(source_bytes)
        validation = json.loads(validation_path.read_text(encoding="utf-8"))
        artifact_check = json.loads(artifact_check_path.read_text(encoding="utf-8"))
        artifact = artifact_path.read_bytes()
        if source.get("meta", {}).get("output") != panel.get("artifact"):
            raise SystemExit(f"Panel {panel_id} metadata and manifest point to different HTML artifacts")
        if source.get("meta", {}).get("title") != panel.get("title"):
            raise SystemExit(f"Panel {panel_id} metadata and manifest titles differ")
        if panel.get("sourceSha256") != source_sha256:
            raise SystemExit(f"Panel manifest source hash is stale for {panel_id}")
        if source.get("schema_version") != master.get("schema_version") or source.get("diagram_type") != master.get("diagram_type"):
            raise SystemExit(f"Panel {panel_id} changed the master workflow type or schema")
        if canonical(source.get("layout")) != canonical(master.get("layout")):
            raise SystemExit(f"Panel {panel_id} changed the master workflow layout mode")
        if "mainPath" in source or "phases" in source:
            raise SystemExit(f"Panel {panel_id} passes master path/phase constraints into the sub-view layout solver")
        source_node_ids = [node["id"] for node in source.get("nodes", [])]
        source_edge_ids = [edge["id"] for edge in source.get("edges", [])]
        if source_node_ids != panel.get("nodeIds") or source_edge_ids != panel.get("edgeIds"):
            raise SystemExit(f"Panel manifest membership differs from source for {panel_id}")
        required_lane_ids = {node["lane"] for node in source["nodes"]}
        expected_lanes = [lane for lane in master["lanes"] if lane["id"] in required_lane_ids]
        if canonical(source.get("lanes", [])) != canonical(expected_lanes):
            raise SystemExit(f"Panel {panel_id} changed a master lane definition")
        presentation_meta_keys = {"title", "subtitle", "output", "quality_profile"}
        for key, value in master.get("meta", {}).items():
            if key not in presentation_meta_keys and canonical(source.get("meta", {}).get(key)) != canonical(value):
                raise SystemExit(f"Panel {panel_id} changed source metadata {key}")
        if validation.get("panelSourceSha256") != source_sha256 or validation.get("qualityProfile") != "showcase":
            raise SystemExit(f"Showcase validation is stale or not Showcase-profile for {panel_id}")
        if artifact_check.get("panelSourceSha256") != source_sha256 or artifact_check.get("qualityProfile") != "showcase":
            raise SystemExit(f"Rendered-artifact check is stale or not Showcase-profile for {panel_id}")
        if validation.get("ok") is not True or validation.get("contract") != "readable-v2":
            raise SystemExit(f"Archify Showcase validation did not pass for {panel_id}")
        diagnostics = validation.get("diagnostics", [])
        if diagnostics:
            raise SystemExit(f"Archify diagnostics remain for {panel_id}: {diagnostics[0].get('code')}")
        composition = artifact_check.get("composition", {})
        if (artifact_check.get("ok") is not True or composition.get("status") != "pass"
                or composition.get("profile") != "showcase"
                or composition.get("summary", {}).get("errors") != 0):
            raise SystemExit(f"Rendered-artifact Showcase check did not pass for {panel_id}")
        failed_checks = [item for item in artifact_check.get("checks", []) if item.get("ok") is not True]
        if failed_checks:
            raise SystemExit(f"Rendered-artifact check failed for {panel_id}: {failed_checks[0].get('name')}")
        checked_artifact = artifact_check.get("artifact", {})
        if checked_artifact.get("sha256") != sha256(artifact) or checked_artifact.get("bytes") != len(artifact):
            raise SystemExit(f"Rendered-artifact check is stale for {panel_id}")
        if artifact_check.get("file"):
            checked_path = Path(artifact_check["file"])
            if not checked_path.is_absolute():
                checked_path = REPO / checked_path
            if checked_path.resolve() != artifact_path.resolve():
                raise SystemExit(f"Rendered-artifact receipt points at a different file for {panel_id}")
        checks = artifact_check.get("checks", [])
        if len(checks) != 9:
            raise SystemExit(f"Expected nine Archify rendered-artifact checks for {panel_id}; got {len(checks)}")
        if len(source["nodes"]) != panel["nodes"] or len(source["edges"]) != panel["edges"]:
            raise SystemExit(f"Manifest counts differ from panel source for {panel_id}")
        if len(validation.get("nodes", [])) != panel["nodes"] or len(validation.get("edges", [])) != panel["edges"]:
            raise SystemExit(f"Showcase receipt counts differ from panel source for {panel_id}")
        if {item.get("id") for item in validation.get("nodes", [])} != set(source_node_ids):
            raise SystemExit(f"Showcase layout node membership differs from source for {panel_id}")
        if {item.get("id") for item in validation.get("edges", [])} != set(source_edge_ids):
            raise SystemExit(f"Showcase layout edge membership differs from source for {panel_id}")
        card_indices = panel.get("cardIndices", [])
        if len(card_indices) != len(set(card_indices)) or any(not isinstance(i, int) or i < 0 or i >= len(master_cards) for i in card_indices):
            raise SystemExit(f"Invalid behavior-note assignment for {panel_id}")
        if seen_cards.intersection(card_indices):
            raise SystemExit(f"A master behavior note appears in multiple panels: {sorted(seen_cards.intersection(card_indices))}")
        expected_cards = [master_cards[i] for i in card_indices]
        if canonical(source.get("cards", [])) != canonical(expected_cards):
            raise SystemExit(f"Panel {panel_id} changed or omitted a behavior note")
        seen_cards.update(card_indices)
        if validation.get("viewBox") != validation.get("requiredViewBox"):
            raise SystemExit(f"Panel canvas containment does not pass for {panel_id}")
        if b"<svg" not in artifact or b"readable-v2" not in artifact:
            raise SystemExit(f"Rendered Archify artifact is missing or incomplete: {artifact_path}")

        for node in source["nodes"]:
            node_id = node["id"]
            if node_id not in master_nodes or canonical(node) != canonical(master_nodes[node_id]):
                raise SystemExit(f"Panel {panel_id} altered or invented node {node_id}")
            seen_nodes[node_id] = panel_id
        for edge in source["edges"]:
            edge_id = edge["id"]
            if edge_id not in master_edges or canonical(edge) != canonical(master_edges[edge_id]):
                raise SystemExit(f"Panel {panel_id} altered or invented relationship {edge_id}")
            if edge_id in seen_edges:
                raise SystemExit(f"Relationship appears in more than one panel: {edge_id}")
            if edge["from"] not in {node["id"] for node in source["nodes"]} \
                    or edge["to"] not in {node["id"] for node in source["nodes"]}:
                raise SystemExit(f"Panel {panel_id} omits an endpoint for relationship {edge_id}")
            seen_edges.add(edge_id)

        raw_title = panel["title"].split("—", 1)[-1].strip()
        subtitle = source["meta"].get("subtitle", "")
        rel_artifact = os.path.relpath(artifact_path, PUBLIC_ROOT).replace(os.sep, "/")
        tab_label = raw_title.replace(" & ", " + ")
        panel_html.append({
            "id": panel_id,
            "title": raw_title,
            "subtitle": subtitle,
            "tabLabel": tab_label,
            "href": rel_artifact,
            "nodes": panel["nodes"],
            "edges": panel["edges"],
            "viewBox": validation["viewBox"],
            "sha256": sha256(artifact),
            "bytes": len(artifact),
            "workflowSha256": sha256(source_path.read_bytes()),
        })
        panel_records.append({
            "id": panel_id,
            "showcase": "pass",
            "contract": validation["contract"],
            "panelSourceSha256": source_sha256,
            "nodes": panel["nodes"],
            "edges": panel["edges"],
            "viewBox": validation["viewBox"],
            "artifactSha256": sha256(artifact),
            "artifactBytes": len(artifact),
            "artifactCheck": {
                "status": artifact_check["composition"]["status"],
                "passed": sum(1 for item in artifact_check.get("checks", []) if item.get("ok") is True),
                "total": len(artifact_check.get("checks", [])),
            },
        })

    missing_nodes = sorted(set(master_nodes) - set(seen_nodes))
    missing_edges = sorted(set(master_edges) - seen_edges)
    missing_cards = sorted(set(range(len(master_cards))) - seen_cards)
    if missing_nodes or missing_edges or missing_cards:
        raise SystemExit(f"Panel union is incomplete: missing nodes={missing_nodes}, edges={missing_edges}, cards={missing_cards}")

    repo = master["meta"].get("repository", {})
    revision = repo.get("revision", "source snapshot")
    revision_short = revision[:7] if len(revision) >= 7 else revision
    node_labels = {node["id"]: node.get("label", node["id"]) for node in master["nodes"]}
    phase_items = []
    for phase_index, phase in enumerate(master.get("phases", []), start=1):
        node_ids = phase.get("nodeIds", [])
        phase_items.append(
            f'<li class="phase-item" title="{esc(", ".join(node_ids))}">'
            f'<span class="phase-index">PHASE {phase_index:02d}</span>'
            f'<strong>{esc(phase["label"])}</strong>'
            f'<small>{len(node_ids)} source nodes</small></li>'
        )
    path_items = []
    for path_index, node_id in enumerate(master.get("mainPath", []), start=1):
        path_items.append(
            f'<li><span class="path-index">{path_index:02d}</span>'
            f'<strong>{esc(node_labels[node_id])}</strong><code>{esc(node_id)}</code></li>'
        )

    tabs = []
    sections = []
    standalone = []
    for index, panel in enumerate(panel_html):
        active = index == 0
        tab_id = f"tab-{panel['id']}"
        view_id = f"view-{panel['id']}"
        tabs.append(
            f'<button class="tab" id="{esc(tab_id)}" role="tab" type="button" '
            f'aria-controls="{esc(view_id)}" aria-selected="{"true" if active else "false"}" '
            f'tabindex="{"0" if active else "-1"}" data-view="{esc(panel["id"])}">'
            f'<span class="tab-index">{index + 1:02d}</span>'
            f'<span class="tab-name">{esc(panel["tabLabel"])}</span>'
            f'<span class="tab-count">{panel["edges"]} edges</span></button>'
        )
        frame_src = f' src="{esc(panel["href"])}"' if active else f' data-src="{esc(panel["href"])}"'
        sections.append(
            f'<section class="view" id="{esc(view_id)}" role="tabpanel" '
            f'aria-labelledby="{esc(tab_id)}" tabindex="0"{"" if active else " hidden"}>'
            f'<div class="view-heading"><div><p class="view-kicker">VIEW {index + 1:02d} / {len(panel_html):02d} '
            f'<span>· {panel["nodes"]} nodes · {panel["edges"]} relationships</span></p>'
            f'<h2>{esc(panel["title"])}</h2><p class="view-subtitle">{esc(panel["subtitle"])}</p></div>'
            f'<a class="standalone" href="{esc(panel["href"])}" target="_blank" rel="noopener">'
            f'Open standalone <span aria-hidden="true">↗</span></a></div>'
            f'<iframe title="{esc(panel["title"])} — Archify workflow" loading="{"eager" if active else "lazy"}"'
            f'{frame_src} referrerpolicy="no-referrer"></iframe></section>'
        )
        standalone.append(f'<a href="{esc(panel["href"])}">{index + 1:02d} · {esc(panel["title"])}</a>')

    html_page = f'''<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description" content="Source-audited Archify workflow for the Llama Agent document RAG path: 28 nodes and 53 relationships across seven coordinated, Showcase-validated views.">
  <meta name="theme-color" content="#101522">
  <title>Llama Agent · Document RAG workflow</title>
  <style>
    :root {{ color-scheme: dark; font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; background: #101522; color: #edf1f7; font-synthesis: none; }}
    * {{ box-sizing: border-box; }}
    body {{ margin: 0; min-width: 320px; background: radial-gradient(ellipse at 18% -20%, #20354c 0, transparent 43%), #101522; }}
    a {{ color: #9ed9d4; }}
    .shell {{ width: min(1440px, 100% - 40px); margin: 0 auto; padding: clamp(24px, 4vw, 52px) 0 34px; }}
    header {{ margin-bottom: 26px; }}
    .eyebrow {{ display: flex; align-items: center; gap: 10px; color: #91b9bd; font-size: 11px; font-weight: 750; letter-spacing: .16em; text-transform: uppercase; }}
    .eyebrow::before {{ content: ""; width: 24px; height: 1px; background: #53c4b7; }}
    .hero {{ display: flex; align-items: flex-end; justify-content: space-between; gap: 28px; margin-top: 16px; }}
    h1 {{ margin: 0; max-width: 780px; font-size: clamp(32px, 5.2vw, 58px); font-weight: 680; letter-spacing: -.045em; line-height: 1.02; }}
    .lede {{ max-width: 760px; margin: 14px 0 0; color: #b9c4d4; font-size: clamp(15px, 1.7vw, 18px); line-height: 1.55; }}
    .stats {{ flex: 0 0 auto; display: grid; grid-template-columns: repeat(3, auto); gap: 10px; }}
    .stat {{ min-width: 100px; padding: 12px 14px; border: 1px solid #314154; border-radius: 12px; background: #151e2c; }}
    .stat strong {{ display: block; color: #f4f7fb; font-size: 22px; font-weight: 720; letter-spacing: -.03em; }}
    .stat span {{ display: block; margin-top: 3px; color: #91a2b6; font-size: 11px; }}
    .source-line {{ display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin: 20px 0 0; color: #91a2b6; font-size: 12px; }}
    .source-line code {{ padding: 3px 7px; border: 1px solid #314154; border-radius: 6px; color: #d2e4ea; background: #151e2c; }}
    .notice {{ margin: 22px 0 18px; padding: 13px 16px; border: 1px solid #294b50; border-left: 3px solid #53c4b7; border-radius: 10px; background: #14232b; color: #c0d2d7; font-size: 13px; line-height: 1.5; }}
    .notice strong {{ color: #e1f5f0; }}
    .master-guide {{ margin: 0 0 20px; padding: 16px; border: 1px solid #29394b; border-radius: 12px; background: #141d2a; }}
    .guide-heading {{ display: flex; align-items: baseline; justify-content: space-between; gap: 14px; margin-bottom: 12px; }}
    .guide-heading h2 {{ color: #e9f1f7; font-size: 16px; }}
    .guide-count {{ color: #8799ad; font-size: 11px; }}
    .phase-list {{ display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 8px; margin: 0; padding: 0; list-style: none; }}
    .phase-item {{ display: flex; min-height: 74px; flex-direction: column; justify-content: center; gap: 4px; padding: 10px 12px; border: 1px solid #304055; border-radius: 9px; background: #182434; }}
    .phase-index {{ color: #77d0c3; font-size: 9px; font-weight: 760; letter-spacing: .12em; }}
    .phase-item strong {{ color: #e4ebf2; font-size: 12px; line-height: 1.3; }}
    .phase-item small {{ color: #8596a9; font-size: 10px; }}
    .route-details {{ margin-top: 12px; border-top: 1px solid #29394b; padding-top: 10px; }}
    .route-details summary {{ width: fit-content; color: #a8c7c8; font-size: 11px; cursor: pointer; }}
    .route-details summary:hover {{ color: #e2fffb; }}
    .main-path {{ display: flex; overflow-x: auto; gap: 0; margin: 10px 0 0; padding: 0 2px 7px; list-style: none; scrollbar-color: #46566b transparent; }}
    .main-path li {{ position: relative; display: flex; min-width: 142px; flex: 0 0 auto; flex-direction: column; gap: 3px; padding: 9px 26px 9px 10px; border: 1px solid #344457; border-radius: 8px; background: #192535; }}
    .main-path li + li {{ margin-left: 14px; }}
    .main-path li + li::before {{ position: absolute; left: -15px; top: 50%; color: #5ebfb4; content: "→"; transform: translateY(-50%); }}
    .path-index {{ color: #78cfc3; font-size: 9px; font-weight: 760; }}
    .main-path strong {{ color: #e4edf5; font-size: 11px; line-height: 1.25; }}
    .main-path code {{ color: #8294a8; font-size: 9px; }}
    .tabs {{ display: flex; gap: 8px; overflow-x: auto; padding: 4px 2px 11px; scrollbar-color: #46566b transparent; }}
    .tab {{ display: grid; grid-template-columns: 27px auto auto; align-items: center; gap: 8px; flex: 0 0 auto; min-height: 46px; padding: 8px 12px; border: 1px solid #2c394a; border-radius: 10px; color: #b5c1d0; background: #151e2c; cursor: pointer; text-align: left; transition: border-color .16s, background .16s, color .16s; }}
    .tab:hover {{ border-color: #61758b; color: #eef4fa; }}
    .tab[aria-selected="true"] {{ border-color: #53c4b7; color: #f3fffc; background: #193139; box-shadow: 0 0 0 1px #53c4b722 inset; }}
    .tab:focus-visible, .standalone:focus-visible, a:focus-visible {{ outline: 2px solid #8de3d7; outline-offset: 3px; }}
    .tab-index {{ color: #74cfc3; font-size: 11px; font-weight: 760; font-variant-numeric: tabular-nums; }}
    .tab-name {{ font-size: 13px; font-weight: 660; white-space: nowrap; }}
    .tab-count {{ padding-left: 7px; border-left: 1px solid #435165; color: #8292a6; font-size: 10px; white-space: nowrap; }}
    .view {{ overflow: hidden; border: 1px solid #344357; border-radius: 16px; background: #f7f8fa; box-shadow: 0 20px 60px #050a1266; }}
    .view[hidden] {{ display: none; }}
    .view-heading {{ display: flex; align-items: flex-end; justify-content: space-between; gap: 18px; padding: 18px 22px 16px; background: #172332; }}
    .view-kicker {{ margin: 0 0 6px; color: #78cfc3; font-size: 10px; font-weight: 750; letter-spacing: .13em; text-transform: uppercase; }}
    .view-kicker span {{ color: #8ea0b3; font-weight: 550; letter-spacing: .01em; text-transform: none; }}
    h2 {{ margin: 0; color: #f4f7fa; font-size: clamp(17px, 2.4vw, 23px); font-weight: 670; letter-spacing: -.02em; }}
    .view-subtitle {{ margin: 6px 0 0; color: #a5b2c1; font-size: 12px; line-height: 1.45; }}
    .standalone {{ flex: 0 0 auto; display: inline-flex; align-items: center; gap: 7px; padding: 8px 10px; border: 1px solid #3c5165; border-radius: 8px; color: #c5e8e4; font-size: 11px; font-weight: 650; text-decoration: none; }}
    .standalone:hover {{ border-color: #73cfc4; color: white; }}
    iframe {{ display: block; width: 100%; height: min(78vh, 900px); min-height: 640px; border: 0; background: #f7f8fa; }}
    footer {{ margin-top: 24px; color: #93a1b2; font-size: 12px; line-height: 1.65; }}
    footer p {{ max-width: 1080px; margin: 0 0 12px; }}
    footer strong {{ color: #cbd5e1; }}
    .standalone-list {{ display: flex; flex-wrap: wrap; gap: 8px 16px; }}
    .standalone-list a {{ color: #93c9c4; text-decoration-color: #527d7b; text-underline-offset: 3px; }}
    .standalone-list a:hover {{ color: #d5fffa; }}
    @media (max-width: 760px) {{
      .shell {{ width: min(100% - 24px, 1440px); padding-top: 25px; }}
      .hero {{ align-items: flex-start; flex-direction: column; }}
      .stats {{ width: 100%; grid-template-columns: repeat(3, 1fr); }}
      .stat {{ min-width: 0; padding: 10px; }}
      .phase-list {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
      .guide-heading {{ align-items: flex-start; flex-direction: column; gap: 5px; }}
      .view-heading {{ align-items: flex-start; flex-direction: column; padding: 16px; }}
      .standalone {{ align-self: flex-start; }}
      iframe {{ height: 76vh; min-height: 560px; }}
    }}
    @media (prefers-reduced-motion: reduce) {{ *, *::before, *::after {{ scroll-behavior: auto !important; transition-duration: .01ms !important; }} }}
  </style>
</head>
<body>
  <div class="shell">
    <header>
      <div class="eyebrow">Archify · source-audited workflow</div>
      <div class="hero">
        <div>
          <h1>Document RAG, end to end.</h1>
          <p class="lede">A complete map of Llama Agent’s document retrieval path—from owner-scoped upload through conditional retrieval, answer checks, failure handling, and observability.</p>
        </div>
        <div class="stats" aria-label="Topology totals">
          <div class="stat"><strong>28</strong><span>unique nodes</span></div>
          <div class="stat"><strong>53</strong><span>relationships</span></div>
          <div class="stat"><strong>07</strong><span>Showcase views</span></div>
        </div>
      </div>
      <p class="source-line"><span>Repository source snapshot</span><code>{esc(revision_short)}</code><span>· citations, edge labels, and branch conditions retained</span></p>
      <div class="notice"><strong>Full topology, split for legibility.</strong> Every one of the 53 master relationships appears in exactly one validated panel. Boundary nodes repeat across panels as context; source-audit notes travel with the relevant view. No relationship is omitted or merged.</div>
      <section class="master-guide" aria-labelledby="master-guide-title">
        <div class="guide-heading"><h2 id="master-guide-title">Master workflow phases</h2><span class="guide-count">{len(master.get("phases", []))} phases · {len(master.get("mainPath", []))} highlighted path nodes</span></div>
        <ol class="phase-list">{''.join(phase_items)}</ol>
        <details class="route-details"><summary>Expand the source-highlighted main path</summary>
          <ol class="main-path">{''.join(path_items)}</ol>
        </details>
      </section>
    </header>
    <main>
      <nav class="tabs" role="tablist" aria-label="Document RAG workflow panels">
        {''.join(tabs)}
      </nav>
      <div class="deck">
        {''.join(sections)}
      </div>
      <noscript><p class="notice">Panel switching needs JavaScript. Use the standalone links below to open each Archify view directly.</p></noscript>
    </main>
    <footer>
      <p><strong>Integrity note.</strong> The authoritative source remains the complete 28-node / 53-edge workflow. Panel sources copy node records, relationship records, and source-audit notes unchanged; only the presentation is partitioned. Master phases and highlighted main path are retained in the guide and receipt. Each panel independently passes Archify Showcase layout validation.</p>
      <div class="standalone-list" aria-label="Standalone panel links">{''.join(standalone)}</div>
    </footer>
  </div>
  <script>
    (function () {{
      var tabs = Array.prototype.slice.call(document.querySelectorAll('[role="tab"]'));
      var panels = Array.prototype.slice.call(document.querySelectorAll('[role="tabpanel"]'));
      function activate(tab, moveFocus) {{
        var id = tab.getAttribute('data-view');
        tabs.forEach(function (item) {{
          var selected = item === tab;
          item.setAttribute('aria-selected', selected ? 'true' : 'false');
          item.tabIndex = selected ? 0 : -1;
          if (selected && moveFocus) item.focus();
        }});
        panels.forEach(function (panel) {{
          var selected = panel.id === 'view-' + id;
          panel.hidden = !selected;
          if (!selected) return;
          var frame = panel.querySelector('iframe');
          if (frame && !frame.hasAttribute('src')) frame.setAttribute('src', frame.getAttribute('data-src'));
        }});
      }}
      tabs.forEach(function (tab, index) {{
        tab.addEventListener('click', function () {{ activate(tab, false); }});
        tab.addEventListener('keydown', function (event) {{
          var next = index;
          if (event.key === 'ArrowRight') next = (index + 1) % tabs.length;
          else if (event.key === 'ArrowLeft') next = (index + tabs.length - 1) % tabs.length;
          else if (event.key === 'Home') next = 0;
          else if (event.key === 'End') next = tabs.length - 1;
          else return;
          event.preventDefault();
          activate(tabs[next], true);
        }});
      }});
    }}());
  </script>
</body>
</html>
'''

    page_bytes = html_page.encode("utf-8")
    PAGE_PATH.parent.mkdir(parents=True, exist_ok=True)
    PAGE_PATH.write_bytes(page_bytes)

    receipt = {
        "schemaVersion": 1,
        "kind": "panelized-archify-workflow",
        "status": "validated",
        "master": {
            "source": str(MASTER.relative_to(REPO)),
            "sha256": sha256(master_bytes),
            "repositoryRevision": revision,
            "nodes": len(master_nodes),
            "relationships": len(master_edges),
            "behaviorCards": len(master_cards),
            "phases": len(master.get("phases", [])),
            "mainPathNodes": len(master.get("mainPath", [])),
        },
        "sourceSemantics": expected_master_semantics,
        "presentation": {
            "path": str(PAGE_PATH.relative_to(REPO)),
            "sha256": sha256(page_bytes),
            "bytes": len(page_bytes),
            "edgeCoverage": "every master edge appears in exactly one panel",
            "nodeCoverage": "all master nodes appear; boundary nodes may repeat",
            "behaviorCardCoverage": "every master note appears in exactly one panel",
            "phaseCoverage": "master phase records are preserved verbatim in the receipt and displayed above the views",
            "mainPathCoverage": "master mainPath order is preserved verbatim in the receipt and expandable page guide",
        },
        "showcase": {"passed": len(panel_records), "total": len(panel_records), "contract": "readable-v2"},
        "panels": panel_records,
        "browserVisualCheck": "not-run; Chrome/Chromium is unavailable in this environment",
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "ok": True,
        "page": str(PAGE_PATH.relative_to(REPO)),
        "receipt": str(RECEIPT_PATH.relative_to(REPO)),
        "topology": {"nodes": len(master_nodes), "relationships": len(master_edges)},
        "showcase": f"{len(panel_records)}/{len(panel_records)} panels passed",
        "bytes": len(page_bytes),
    }, indent=2))


if __name__ == "__main__":
    main()
