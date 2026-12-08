# Project Map (`project-map`)

An Antigravity skill plugin that scans any scientific computing, engineering simulation, or ML/data project, traces file roles, call dependencies, and data flows, and renders a **`graphify`-style interactive `vis-network` HTML graph** (`project_map.html`) alongside a high-DPI snapshot (`project_map.png`) and Role Table.

## Features

- **Scientific & Engineering Inventory**: Scans Main/Entry scripts, `src/` core modules, `tools/` utilities, COMSOL `.mph` models, MATLAB `.m` scripts, Python/Keras ML pipelines, checkpoints, datasets (`.mat`, `.csv`, `.xlsx`, `.npz`), and literature (`.pdf`).
- **`graphify`-Style Interactive UI (`project_map.html`)**:
  - Force-directed `vis-network` layout with degree-scaled nodes and automatic physics stabilization.
  - Dark / Light / System theme toggle (`localStorage` persisted).
  - Real-time node search (by filename, path, or summary) with click-to-focus.
  - Rich **Node Info** sidebar showing each node's role badge, file path, summary, inputs/outputs, degree, and clickable neighbor links.
  - Draggable/reorderable **Group Legend** with `Select All` and per-group visibility toggles.
- **Clear Visual Semantics**:
  - **8 subsystem color roles** (Main, Core, Tool, Simulation, ML Weights, Data/Figures, Legacy, Docs) — never conflating COMSOL `.mph` files with ML weight checkpoints.
  - **Solid arrows (`-->`)** for **Data Flow** (upstream data/files → downstream consumers).
  - **Dashed arrows (`-.->`)** for **Call Dependencies** (callee → caller, e.g., core modules, LiveLink models, iterative fitness evaluation).
- **Zero-Dependency Renderer (`scripts/render_map.py`)**: Pure Python 3 standard library script; optionally exports 2x-DPI `project_map.png` via headless Edge/Chrome.

## Example Output

![Example Interactive Project Map](assets/example_project_map.png)

## Installation

Clone this repository into your Antigravity plugins directory (`~/.gemini/config/plugins/project-map`):

```powershell
git clone https://github.com/addddou/project-map.git "$env:USERPROFILE\.gemini\config\plugins\project-map"
```

Or on macOS / Linux:

```bash
git clone https://github.com/addddou/project-map.git ~/.gemini/config/plugins/project-map
```

## Usage

Invoke the skill in Antigravity chat using `/project-map`:

- `/project-map 可视化当前项目的所有文件关系`
- `/project-map 找出这个项目的 main 主入口和 src 文件夹各文件的作用`
- `/project-map 梳理模型、训练/测试数据与脚本依赖，并导出交互图`

Or run the renderer directly from a `project_map.json` file:

```bash
python skills/project-map/scripts/render_map.py project_map.json -o project_map.html --png
# English UI:
python skills/project-map/scripts/render_map.py project_map.json -o project_map.html --lang en
```

## Structure

```text
project-map/
├── plugin.json
├── README.md
├── assets/
│   └── example_project_map.png
├── skills/
│   └── project-map/
│       ├── SKILL.md
│       └── scripts/
│           └── render_map.py
└── tests/
    └── test_render_map.py
```
