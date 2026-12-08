#!/usr/bin/env python3
"""Render a project_map.json specification into a graphify-style interactive HTML map."""

from __future__ import annotations

import argparse
import html
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

VIS_NETWORK_CDN = "https://unpkg.com/vis-network@9.1.6/standalone/umd/vis-network.min.js"
VIS_NETWORK_SRI = "sha384-Ux6phic9PEHJ38YtrijhkzyJ8yQlH8i/+buBR8s3mAZOJrP1gwyvAcIYl3GWtpX1"

DEFAULT_GROUPS = [
    {"id": "main", "label_zh": "主入口脚本", "label_en": "Main / Entry", "color": "#4A90D9"},
    {"id": "core", "label_zh": "核心算法模块", "label_en": "Core Modules", "color": "#7B5EA7"},
    {"id": "tool", "label_zh": "工具与验证脚本", "label_en": "Tools & Utilities", "color": "#2AACB8"},
    {"id": "sim", "label_zh": "物理仿真模型", "label_en": "Simulation Models", "color": "#E8853D"},
    {"id": "ml", "label_zh": "ML 模型与权重", "label_en": "ML Weights", "color": "#D94F4F"},
    {"id": "data", "label_zh": "数据与图表产物", "label_en": "Data & Figures", "color": "#4CAF50"},
    {"id": "legacy", "label_zh": "测试与归档", "label_en": "Test & Legacy", "color": "#9E9E9E"},
    {"id": "docs", "label_zh": "文档与文献", "label_en": "Docs & Literature", "color": "#F5C518"},
]

I18N = {
    "zh": {
        "html_lang": "zh-CN",
        "default_title": "Project Map - 项目文件关系图",
        "theme_aria": "主题切换",
        "light": "浅色",
        "dark": "深色",
        "system": "跟随系统",
        "search_ph": "搜索文件名、路径或功能...",
        "node_info": "节点详情",
        "click_hint": "点击任意节点查看职责、输入输出与依赖",
        "groups_title": "模块分组",
        "select_all": "全选",
        "edge_data": "实线：数据流（上游 → 下游）",
        "edge_call": "虚线：调用依赖（被调用方 → 调用方）",
        "stats": "{n} 个节点 · {m} 条关系 · {k} 个分组",
        "drag_tip": "拖拽调整分组顺序，或按上下方向键",
        "move_aria": "移动 ",
        "type_label": "分组",
        "role_label": "角色",
        "path_label": "路径",
        "summary_label": "职责",
        "inputs_label": "输入",
        "outputs_label": "输出",
        "degree_label": "连接数",
        "neighbors_label": "关联节点",
        "node_unit": "个节点",
        "data_tag": "数据流: 上游 → 下游",
        "call_tag": "调用依赖: 被调用方 → 调用方",
        "rel_in_data": "来自",
        "rel_out_data": "输出至",
        "rel_in_call": "调用自",
        "rel_out_call": "服务于",
    },
    "en": {
        "html_lang": "en",
        "default_title": "Project Map - Architecture Graph",
        "theme_aria": "Theme",
        "light": "Light",
        "dark": "Dark",
        "system": "System",
        "search_ph": "Search files, paths, or roles...",
        "node_info": "Node Info",
        "click_hint": "Click a node to inspect summary, I/O, and links",
        "groups_title": "Groups",
        "select_all": "Select All",
        "edge_data": "Solid: Data Flow (upstream → downstream)",
        "edge_call": "Dashed: Call Dependency (callee → caller)",
        "stats": "{n} nodes · {m} edges · {k} groups",
        "drag_tip": "Drag to reorder, or use Up/Down arrow keys",
        "move_aria": "Move ",
        "type_label": "Group",
        "role_label": "Role",
        "path_label": "Path",
        "summary_label": "Summary",
        "inputs_label": "Inputs",
        "outputs_label": "Outputs",
        "degree_label": "Degree",
        "neighbors_label": "Neighbors",
        "node_unit": "nodes",
        "data_tag": "Data Flow: upstream → downstream",
        "call_tag": "Call Dependency: callee → caller",
        "rel_in_data": "from",
        "rel_out_data": "to",
        "rel_in_call": "called from",
        "rel_out_call": "serves",
    },
}


def _js_safe(obj: object) -> str:
    """Serialize JSON safely for inline <script> blocks by escaping '<'."""
    return json.dumps(obj, ensure_ascii=False).replace("<", "\\u003c")


def _resolve_groups(spec: dict, lang: str) -> tuple[dict[str, dict], list[dict]]:
    """Build ordered group metadata covering defaults and any custom groups in spec."""
    by_id: dict[str, dict] = {}
    ordered_ids: list[str] = []
    for g in DEFAULT_GROUPS:
        gid = g["id"]
        by_id[gid] = {
            "id": gid,
            "label": g[f"label_{lang}"],
            "color": g["color"],
        }
        ordered_ids.append(gid)

    for g in spec.get("groups", []):
        gid = str(g["id"])
        lbl = g.get(f"label_{lang}") or g.get("label") or by_id.get(gid, {}).get("label") or gid
        color = g.get("color") or by_id.get(gid, {}).get("color") or "#4E79A7"
        if gid not in by_id:
            ordered_ids.append(gid)
        by_id[gid] = {"id": gid, "label": str(lbl), "color": str(color)}

    return by_id, [by_id[gid] for gid in ordered_ids]


def render_html(spec: dict, lang: str = "zh") -> str:
    """Render a project_map.json dict to a self-contained vis-network HTML document."""
    if lang not in I18N:
        raise ValueError(f"Unsupported lang {lang!r}; expected 'zh' or 'en'")
    t = I18N[lang]

    raw_nodes = spec.get("nodes", [])
    raw_edges = spec.get("edges", [])
    if not raw_nodes:
        raise ValueError("project_map.json contains no nodes")

    group_map, ordered_groups = _resolve_groups(spec, lang)
    node_ids = {str(n["id"]) for n in raw_nodes}
    degrees: dict[str, int] = {nid: 0 for nid in node_ids}

    for i, e in enumerate(raw_edges):
        src, dst = str(e.get("from", "")), str(e.get("to", ""))
        if src not in node_ids or dst not in node_ids:
            raise ValueError(f"Edge #{i} references unknown node: {src!r} -> {dst!r}")
        degrees[src] += 1
        degrees[dst] += 1

    max_deg = max(degrees.values(), default=1) or 1
    always_label = len(raw_nodes) <= 40

    vis_nodes = []
    used_groups: dict[str, int] = {}
    for n in raw_nodes:
        nid = str(n["id"])
        gid = str(n.get("group") or "core")
        if gid not in group_map:
            group_map[gid] = {"id": gid, "label": gid, "color": "#4E79A7"}
            ordered_groups.append(group_map[gid])
        gmeta = group_map[gid]
        used_groups[gid] = used_groups.get(gid, 0) + 1

        deg = degrees[nid]
        size = round(10.0 + 30.0 * (deg / max_deg), 1) if max_deg > 0 else 14.0
        font_size = 12 if (always_label or deg >= max_deg * 0.15) else 0
        label = str(n.get("label") or nid)
        summary = str(n.get("summary") or "")
        tooltip = f"{label}\n{summary}" if summary else label

        vis_nodes.append({
            "id": nid,
            "label": label,
            "color": {
                "background": gmeta["color"],
                "border": gmeta["color"],
                "highlight": {"background": "#ffffff", "border": gmeta["color"]},
            },
            "size": size,
            "font": {"size": font_size, "color": "#ffffff"},
            "title": tooltip,
            "group": gid,
            "group_label": gmeta["label"],
            "role": str(n.get("role") or gmeta["label"]),
            "path": str(n.get("path") or ""),
            "summary": summary,
            "inputs": [str(x) for x in (n.get("inputs") or [])],
            "outputs": [str(x) for x in (n.get("outputs") or [])],
            "degree": deg,
        })

    vis_edges = []
    for e in raw_edges:
        kind = str(e.get("kind") or "data").lower()
        if kind not in ("data", "call"):
            kind = "data"
        rel = str(e.get("label") or ("outputs" if kind == "data" else "calls"))
        tag = t["data_tag"] if kind == "data" else t["call_tag"]
        is_call = kind == "call"
        vis_edges.append({
            "from": str(e["from"]),
            "to": str(e["to"]),
            "kind": kind,
            "rel": rel,
            "title": f"{rel} [{tag}]",
            "dashes": [6, 4] if is_call else False,
            "width": 1.5 if is_call else 2,
            "color": {"color": "#8fa8c8", "opacity": 0.55 if is_call else 0.8},
        })

    legend = [
        {"id": g["id"], "color": g["color"], "label": g["label"], "count": used_groups[g["id"]]}
        for g in ordered_groups
        if used_groups.get(g["id"], 0) > 0
    ]

    title = str(spec.get("title") or t["default_title"])
    stats_text = t["stats"].format(n=len(vis_nodes), m=len(vis_edges), k=len(legend))

    return f"""<!DOCTYPE html>
<html lang="{t["html_lang"]}">
<head>
<meta charset="UTF-8">
<title>{html.escape(title)}</title>
<script src="{VIS_NETWORK_CDN}"
        integrity="{VIS_NETWORK_SRI}"
        crossorigin="anonymous"></script>
<style>
  :root {{
    --bg: #0f0f1a; --panel: #1a1a2e; --border: #2a2a4e; --input-border: #3a3a5e;
    --text: #e0e0e0; --text-2: #aaa; --text-3: #ccc; --muted: #777; --count: #888;
    --neighbor-border: #3a3a5e; --node-label: #ffffff;
  }}
  [data-theme="light"] {{
    --bg: #ffffff; --panel: #f8f9fa; --border: #d9dee5; --input-border: #c3cad4;
    --text: #222222; --text-2: #555555; --text-3: #333333; --muted: #777777; --count: #666666;
    --neighbor-border: #cccccc; --node-label: #222222;
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ background: var(--bg); color: var(--text); font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Microsoft YaHei", sans-serif; display: flex; height: 100vh; overflow: hidden; }}
  #canvas-wrap {{ flex: 1; position: relative; min-width: 0; }}
  #graph {{ width: 100%; height: 100%; }}
  #map-title {{ position: absolute; top: 12px; left: 16px; z-index: 10; padding: 6px 12px; border-radius: 6px; background: var(--panel); border: 1px solid var(--border); font-size: 13px; font-weight: 600; color: var(--text); opacity: 0.92; pointer-events: none; }}
  #sidebar {{ width: 300px; background: var(--panel); border-left: 1px solid var(--border); display: flex; flex-direction: column; overflow: hidden; }}
  #theme-wrap {{ display: flex; gap: 4px; padding: 8px 12px; border-bottom: 1px solid var(--border); }}
  #theme-wrap button {{ flex: 1; background: var(--bg); color: var(--text-2); border: 1px solid var(--input-border); border-radius: 4px; padding: 4px 0; font-size: 11px; cursor: pointer; }}
  #theme-wrap button:hover {{ color: var(--text); }}
  #theme-wrap button[aria-pressed="true"] {{ background: #4E79A7; border-color: #4E79A7; color: #fff; }}
  #search-wrap {{ padding: 12px; border-bottom: 1px solid var(--border); }}
  #search {{ width: 100%; background: var(--bg); border: 1px solid var(--input-border); color: var(--text); padding: 7px 10px; border-radius: 6px; font-size: 13px; outline: none; }}
  #search:focus {{ border-color: #4E79A7; }}
  #search-results {{ max-height: 150px; overflow-y: auto; padding: 4px 12px; border-bottom: 1px solid var(--border); display: none; }}
  .search-item {{ padding: 5px 6px; cursor: pointer; border-radius: 4px; font-size: 12px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
  .search-item:hover {{ background: var(--border); }}
  #info-panel {{ padding: 14px; border-bottom: 1px solid var(--border); min-height: 160px; max-height: 46vh; overflow-y: auto; }}
  #info-panel h3, #legend-wrap h3 {{ font-size: 12px; color: var(--text-2); margin-bottom: 8px; text-transform: uppercase; letter-spacing: 0.05em; }}
  #info-content {{ font-size: 12.5px; color: var(--text-3); line-height: 1.55; }}
  #info-content .field {{ margin-bottom: 6px; word-break: break-word; }}
  #info-content .field b {{ color: var(--text); }}
  #info-content .empty {{ color: var(--muted); font-style: italic; }}
  .badge {{ display: inline-block; padding: 1px 6px; border-radius: 4px; font-size: 11px; color: #fff; margin-left: 6px; vertical-align: middle; }}
  .neighbor-link {{ display: block; padding: 3px 6px; margin: 3px 0; border-radius: 3px; cursor: pointer; font-size: 12px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; border-left: 3px solid var(--neighbor-border); }}
  .neighbor-link:hover {{ background: var(--border); }}
  .neighbor-meta {{ color: var(--text-2); font-size: 11px; margin-right: 4px; }}
  #neighbors-list {{ max-height: 160px; overflow-y: auto; margin-top: 4px; }}
  #legend-wrap {{ flex: 1; overflow-y: auto; padding: 12px; }}
  #legend-controls {{ display: flex; align-items: center; gap: 8px; margin-bottom: 8px; padding: 4px 0; }}
  #legend-controls label {{ display: flex; align-items: center; gap: 6px; cursor: pointer; font-size: 12px; color: var(--text-2); user-select: none; }}
  #legend-controls label:hover {{ color: var(--text); }}
  .legend-item {{ display: flex; align-items: center; gap: 8px; padding: 4px 0; cursor: pointer; border-radius: 4px; font-size: 12px; }}
  .legend-item:hover {{ background: var(--border); padding-left: 4px; }}
  .legend-item.dimmed {{ opacity: 0.35; }}
  .legend-grip {{ cursor: grab; color: inherit; background: transparent; border: 0; }}
  .legend-dot {{ width: 11px; height: 11px; border-radius: 50%; flex-shrink: 0; }}
  .legend-label {{ flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
  .legend-count {{ color: var(--count); font-size: 11px; }}
  .legend-cb, #select-all-cb {{ appearance: none; -webkit-appearance: none; width: 14px; height: 14px; border: 1.5px solid var(--input-border); border-radius: 3px; background: var(--bg); cursor: pointer; position: relative; flex-shrink: 0; }}
  .legend-cb:checked, #select-all-cb:checked {{ background: #4E79A7; border-color: #4E79A7; }}
  .legend-cb:checked::after, #select-all-cb:checked::after {{ content: ''; position: absolute; left: 3.5px; top: 1px; width: 4px; height: 7px; border: solid #fff; border-width: 0 2px 2px 0; transform: rotate(45deg); }}
  #select-all-cb:indeterminate {{ background: #4E79A7; border-color: #4E79A7; }}
  #select-all-cb:indeterminate::after {{ content: ''; position: absolute; left: 2px; top: 5px; width: 8px; height: 2px; background: #fff; border: none; transform: none; }}
  #edge-legend {{ padding: 10px 12px; border-top: 1px solid var(--border); font-size: 11px; color: var(--text-2); line-height: 1.7; }}
  .edge-row {{ display: flex; align-items: center; gap: 8px; }}
  .edge-sample {{ width: 26px; height: 0; flex-shrink: 0; }}
  .edge-solid {{ border-top: 2px solid #8fa8c8; }}
  .edge-dashed {{ border-top: 2px dashed #8fa8c8; opacity: 0.75; }}
  #stats {{ padding: 9px 14px; border-top: 1px solid var(--border); font-size: 11px; color: var(--muted); }}
</style>
<script>
(function () {{
  var pref = null;
  try {{ pref = localStorage.getItem('project-map-theme'); }} catch (e) {{}}
  var t = pref === 'light' ? 'light'
    : pref === 'system' && window.matchMedia && window.matchMedia('(prefers-color-scheme: light)').matches ? 'light'
    : 'dark';
  document.documentElement.setAttribute('data-theme', t);
}})();
</script>
</head>
<body>
<div id="canvas-wrap">
  <div id="map-title">{html.escape(title)}</div>
  <div id="graph"></div>
</div>
<div id="sidebar">
  <div id="theme-wrap" role="group" aria-label="{html.escape(t["theme_aria"])}">
    <button type="button" data-theme-choice="light">{html.escape(t["light"])}</button>
    <button type="button" data-theme-choice="dark">{html.escape(t["dark"])}</button>
    <button type="button" data-theme-choice="system">{html.escape(t["system"])}</button>
  </div>
  <div id="search-wrap">
    <input id="search" type="text" placeholder="{html.escape(t["search_ph"])}" autocomplete="off">
    <div id="search-results"></div>
  </div>
  <div id="info-panel">
    <h3>{html.escape(t["node_info"])}</h3>
    <div id="info-content"><span class="empty">{html.escape(t["click_hint"])}</span></div>
  </div>
  <div id="legend-wrap">
    <h3>{html.escape(t["groups_title"])}</h3>
    <div id="legend-controls">
      <label><input type="checkbox" id="select-all-cb" checked onchange="toggleAllGroups(!this.checked)">{html.escape(t["select_all"])}</label>
    </div>
    <div id="legend"></div>
  </div>
  <div id="edge-legend">
    <div class="edge-row"><span class="edge-sample edge-solid"></span><span>{html.escape(t["edge_data"])}</span></div>
    <div class="edge-row"><span class="edge-sample edge-dashed"></span><span>{html.escape(t["edge_call"])}</span></div>
  </div>
  <div id="stats">{html.escape(stats_text)}</div>
</div>
<script>
const T = {_js_safe(t)};
const RAW_NODES = {_js_safe(vis_nodes)};
const RAW_EDGES = {_js_safe(vis_edges)};
const LEGEND = {_js_safe(legend)};

function esc(s) {{
  return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;').replace(/'/g,'&#39;');
}}

function enableLegendReordering(legend) {{
  const rows = Array.from(legend.children);
  const key = 'project-map-legend-order:' + location.pathname;
  try {{
    const saved = JSON.parse(localStorage.getItem(key));
    if (Array.isArray(saved)) {{
      const remaining = new Map(rows.map(r => [r.dataset.group, r]));
      for (const id of saved) {{
        if (remaining.has(id)) {{ legend.append(remaining.get(id)); remaining.delete(id); }}
      }}
      for (const r of remaining.values()) legend.append(r);
    }}
  }} catch (_) {{}}
  function move(row, before) {{
    legend.insertBefore(row, before);
    const ids = Array.from(legend.children, item => item.dataset.group);
    try {{ localStorage.setItem(key, JSON.stringify(ids)); }} catch (_) {{}}
  }}
  let dragged = null;
  for (const row of rows) {{
    const grip = document.createElement('button');
    grip.type = 'button';
    grip.className = 'legend-grip';
    grip.title = T.drag_tip;
    grip.setAttribute('aria-label', T.move_aria + row.querySelector('.legend-label').textContent);
    grip.textContent = '↕';
    grip.draggable = true;
    grip.addEventListener('click', e => e.stopPropagation());
    grip.addEventListener('keydown', e => {{
      const up = e.key === 'ArrowUp', down = e.key === 'ArrowDown';
      if (!up && !down) return;
      e.preventDefault();
      if (up && row.previousElementSibling) move(row, row.previousElementSibling);
      if (down && row.nextElementSibling) move(row, row.nextElementSibling.nextElementSibling);
      grip.focus();
    }});
    grip.addEventListener('dragstart', e => {{ dragged = row; e.dataTransfer.effectAllowed = 'move'; e.dataTransfer.setData('text/plain', row.dataset.group); }});
    grip.addEventListener('dragend', () => {{ dragged = null; }});
    row.addEventListener('dragover', e => {{ if (dragged) e.preventDefault(); }});
    row.addEventListener('drop', e => {{
      if (!dragged || dragged === row) return;
      e.preventDefault();
      const rect = row.getBoundingClientRect();
      move(dragged, e.clientY < rect.top + rect.height / 2 ? row : row.nextElementSibling);
      dragged = null;
    }});
    row.prepend(grip);
  }}
}}

const nodesDS = new vis.DataSet(RAW_NODES.map((n, i) => Object.assign({{}}, n, {{
  x: 35 * Math.sqrt(i) * Math.cos(i * 2.4),
  y: 35 * Math.sqrt(i) * Math.sin(i * 2.4),
}})));

const edgesDS = new vis.DataSet(RAW_EDGES.map((e, i) => ({{
  id: i, from: e.from, to: e.to, label: '', title: e.title,
  dashes: e.dashes, width: e.width, color: e.color,
  arrows: {{ to: {{ enabled: true, scaleFactor: 0.6 }} }},
}})));

const container = document.getElementById('graph');
const network = new vis.Network(container, {{ nodes: nodesDS, edges: edgesDS }}, {{
  physics: {{
    enabled: true,
    solver: 'forceAtlas2Based',
    forceAtlas2Based: {{
      gravitationalConstant: -70, centralGravity: 0.006,
      springLength: 135, springConstant: 0.075, damping: 0.4, avoidOverlap: 0.85,
    }},
    stabilization: {{ iterations: 220, fit: true }},
  }},
  interaction: {{ hover: true, tooltipDelay: 100, hideEdgesOnDrag: true }},
  nodes: {{ shape: 'dot', borderWidth: 1.5 }},
  edges: {{ smooth: {{ type: 'continuous', roundness: 0.2 }}, selectionWidth: 3 }},
}});

const THEME_KEY = 'project-map-theme';
const themeMQ = window.matchMedia ? window.matchMedia('(prefers-color-scheme: light)') : null;
let themeLabelColor = '#ffffff';
function themePref() {{
  let p = null;
  try {{ p = localStorage.getItem(THEME_KEY); }} catch (_) {{}}
  return (p === 'light' || p === 'dark' || p === 'system') ? p : null;
}}
function applyTheme(pref) {{
  const t = pref === 'light' ? 'light' : (pref === 'system' && themeMQ && themeMQ.matches) ? 'light' : 'dark';
  document.documentElement.setAttribute('data-theme', t);
  document.querySelectorAll('[data-theme-choice]').forEach(b => {{
    b.setAttribute('aria-pressed', String(b.dataset.themeChoice === (pref || 'dark')));
  }});
  const labelColor = getComputedStyle(document.documentElement).getPropertyValue('--node-label').trim();
  if (labelColor && labelColor !== themeLabelColor) {{
    themeLabelColor = labelColor;
    nodesDS.update(nodesDS.get().map(n => ({{ id: n.id, font: Object.assign({{}}, n.font, {{ color: labelColor }}) }})));
  }}
}}
document.querySelectorAll('[data-theme-choice]').forEach(b => {{
  b.addEventListener('click', () => {{
    const pref = b.dataset.themeChoice;
    try {{ localStorage.setItem(THEME_KEY, pref); }} catch (_) {{}}
    applyTheme(pref);
  }});
}});
if (themeMQ) {{
  const onChange = () => {{ if (themePref() === 'system') applyTheme('system'); }};
  if (themeMQ.addEventListener) themeMQ.addEventListener('change', onChange);
  else if (themeMQ.addListener) themeMQ.addListener(onChange);
}}
applyTheme(themePref());

network.once('stabilizationIterationsDone', () => {{
  network.setOptions({{ physics: {{ enabled: false }} }});
}});

function showInfo(nodeId) {{
  const n = nodesDS.get(nodeId);
  if (!n) return;
  const relItems = [];
  RAW_EDGES.forEach(e => {{
    if (e.from === nodeId) {{
      const nb = nodesDS.get(e.to);
      const tag = e.kind === 'call' ? T.rel_out_call : T.rel_out_data;
      relItems.push({{ nid: e.to, nb, prefix: `→ ${{tag}} (${{e.rel}})` }});
    }} else if (e.to === nodeId) {{
      const nb = nodesDS.get(e.from);
      const tag = e.kind === 'call' ? T.rel_in_call : T.rel_in_data;
      relItems.push({{ nid: e.from, nb, prefix: `← ${{tag}} (${{e.rel}})` }});
    }}
  }});

  let h = `<div class="field"><b>${{esc(n.label)}}</b><span class="badge" style="background:${{esc(n.color.background)}}">${{esc(n.role)}}</span></div>`;
  if (n.path) h += `<div class="field">${{esc(T.path_label)}}: <code>${{esc(n.path)}}</code></div>`;
  h += `<div class="field">${{esc(T.type_label)}}: ${{esc(n.group_label)}} · ${{esc(T.degree_label)}}: ${{n.degree}}</div>`;
  if (n.summary) h += `<div class="field">${{esc(T.summary_label)}}: ${{esc(n.summary)}}</div>`;
  if (n.inputs && n.inputs.length) h += `<div class="field">${{esc(T.inputs_label)}}: ${{esc(n.inputs.join(', '))}}</div>`;
  if (n.outputs && n.outputs.length) h += `<div class="field">${{esc(T.outputs_label)}}: ${{esc(n.outputs.join(', '))}}</div>`;
  if (relItems.length) {{
    const links = relItems.map(r => {{
      const c = r.nb ? r.nb.color.background : '#555';
      const lbl = r.nb ? r.nb.label : r.nid;
      return `<span class="neighbor-link" style="border-left-color:${{esc(c)}}" data-nid="${{esc(r.nid)}}"><span class="neighbor-meta">${{esc(r.prefix)}}</span>${{esc(lbl)}}</span>`;
    }}).join('');
    h += `<div class="field" style="margin-top:8px;color:var(--text-2);font-size:11px">${{esc(T.neighbors_label)}} (${{relItems.length}})</div><div id="neighbors-list">${{links}}</div>`;
  }}
  document.getElementById('info-content').innerHTML = h;
}}

function focusNode(nodeId) {{
  network.focus(nodeId, {{ scale: 1.4, animation: true }});
  network.selectNodes([nodeId]);
  showInfo(nodeId);
}}

document.addEventListener('click', e => {{
  const el = e.target.closest('.neighbor-link');
  if (el && el.dataset.nid !== undefined) focusNode(el.dataset.nid);
}});

let hoveredNodeId = null;
network.on('hoverNode', p => {{ hoveredNodeId = p.node; container.style.cursor = 'pointer'; }});
network.on('blurNode', () => {{ hoveredNodeId = null; container.style.cursor = 'default'; }});
container.addEventListener('click', () => {{
  if (hoveredNodeId !== null) {{ showInfo(hoveredNodeId); network.selectNodes([hoveredNodeId]); }}
}});
network.on('click', p => {{
  if (p.nodes.length > 0) showInfo(p.nodes[0]);
  else if (hoveredNodeId === null) document.getElementById('info-content').innerHTML = `<span class="empty">${{esc(T.click_hint)}}</span>`;
}});

const searchInput = document.getElementById('search');
const searchResults = document.getElementById('search-results');
searchInput.addEventListener('input', () => {{
  const q = searchInput.value.toLowerCase().trim();
  searchResults.innerHTML = '';
  if (!q) {{ searchResults.style.display = 'none'; return; }}
  const matches = RAW_NODES.filter(n =>
    n.label.toLowerCase().includes(q) ||
    (n.path && n.path.toLowerCase().includes(q)) ||
    (n.summary && n.summary.toLowerCase().includes(q))
  ).slice(0, 20);
  if (!matches.length) {{ searchResults.style.display = 'none'; return; }}
  searchResults.style.display = 'block';
  matches.forEach(n => {{
    const el = document.createElement('div');
    el.className = 'search-item';
    el.textContent = n.label;
    el.style.borderLeft = `3px solid ${{n.color.background}}`;
    el.style.paddingLeft = '8px';
    el.onclick = () => {{
      focusNode(n.id);
      searchResults.style.display = 'none';
      searchInput.value = '';
    }};
    searchResults.appendChild(el);
  }});
}});
document.addEventListener('click', e => {{
  if (!searchResults.contains(e.target) && e.target !== searchInput) searchResults.style.display = 'none';
}});

const hiddenGroups = new Set();
const selectAllCb = document.getElementById('select-all-cb');
function updateSelectAllState() {{
  const total = LEGEND.length;
  const hidden = hiddenGroups.size;
  selectAllCb.checked = hidden === 0;
  selectAllCb.indeterminate = hidden > 0 && hidden < total;
}}
function toggleAllGroups(hide) {{
  document.querySelectorAll('.legend-item').forEach(item => item.classList.toggle('dimmed', hide));
  document.querySelectorAll('.legend-cb').forEach(cb => {{ cb.checked = !hide; }});
  LEGEND.forEach(c => {{ if (hide) hiddenGroups.add(c.id); else hiddenGroups.delete(c.id); }});
  nodesDS.update(RAW_NODES.map(n => ({{ id: n.id, hidden: hide }})));
  updateSelectAllState();
}}

const legendEl = document.getElementById('legend');
LEGEND.forEach(c => {{
  const item = document.createElement('div');
  item.className = 'legend-item';
  item.dataset.group = c.id;
  const cb = document.createElement('input');
  cb.type = 'checkbox';
  cb.className = 'legend-cb';
  cb.checked = true;
  cb.addEventListener('change', e => {{
    e.stopPropagation();
    if (cb.checked) {{ hiddenGroups.delete(c.id); item.classList.remove('dimmed'); }}
    else {{ hiddenGroups.add(c.id); item.classList.add('dimmed'); }}
    nodesDS.update(RAW_NODES.filter(n => n.group === c.id).map(n => ({{ id: n.id, hidden: !cb.checked }})));
    updateSelectAllState();
  }});
  item.innerHTML = `<div class="legend-dot" style="background:${{esc(c.color)}}"></div>
    <span class="legend-label">${{esc(c.label)}}</span>
    <span class="legend-count">${{c.count}}</span>`;
  item.prepend(cb);
  item.onclick = e => {{
    if (e.target === cb) return;
    cb.checked = !cb.checked;
    cb.dispatchEvent(new Event('change'));
  }};
  legendEl.appendChild(item);
}});
enableLegendReordering(legendEl);
</script>
</body>
</html>
"""


def _find_browser() -> str | None:
    """Locate Edge or Chrome for optional headless PNG export."""
    candidates = [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    ]
    for c in candidates:
        if Path(c).is_file():
            return c
    for cmd in ("msedge", "msedge.exe", "google-chrome", "chromium", "chrome"):
        found = shutil.which(cmd)
        if found:
            return found
    return None


def export_png(html_path: Path, png_path: Path, width: int = 1600, height: int = 1000) -> None:
    """Render HTML to a 2x-DPI PNG via headless Chromium/Edge."""
    browser = _find_browser()
    if not browser:
        raise RuntimeError("No Edge/Chrome browser executable found for --png export")
    png_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="project_map_edge_") as profile_dir:
        cmd = [
            browser,
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--hide-scrollbars",
            f"--user-data-dir={profile_dir}",
            "--force-device-scale-factor=2",
            f"--window-size={width},{height}",
            "--virtual-time-budget=6000",
            f"--screenshot={png_path.resolve()}",
            html_path.resolve().as_uri(),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=45)
        if res.returncode != 0 or not png_path.is_file():
            raise RuntimeError(f"Headless screenshot failed ({res.returncode}): {res.stderr or res.stdout}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Render project_map.json to interactive HTML (and optional PNG).")
    parser.add_argument("input_json", type=Path, help="Path to project_map.json")
    parser.add_argument("-o", "--output", type=Path, default=Path("project_map.html"), help="Output HTML path")
    parser.add_argument("--lang", choices=("zh", "en"), default="zh", help="UI language (default: zh)")
    parser.add_argument("--png", nargs="?", const="AUTO", default=None, help="Also export PNG (default: <output>.png)")
    args = parser.parse_args()

    spec = json.loads(args.input_json.read_text(encoding="utf-8-sig"))
    html_out = render_html(spec, lang=args.lang)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(html_out, encoding="utf-8")
    print(f"HTML written: {args.output}")

    if args.png is not None:
        png_path = args.output.with_suffix(".png") if args.png == "AUTO" else Path(args.png)
        export_png(args.output, png_path)
        print(f"PNG written: {png_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
