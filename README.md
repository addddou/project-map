# Project Map (`project-map`)

An Antigravity skill plugin that scans any scientific computing, engineering simulation, or ML/data project, traces file roles, call dependencies, and data flows, and renders a clear visual architecture map (Mermaid flowchart + high-DPI PNG export).

## Features

- **Automatic Workspace Inventory**: Scans Main/Entry scripts, `src/` core modules, `tools/` utilities, COMSOL `.mph` models, MATLAB `.m` scripts, Python/Keras ML pipelines, checkpoints, datasets (`.mat`, `.csv`, `.xlsx`, `.npz`), and literature (`.pdf`).
- **Clear Visual Semantics**:
  - **Color-coded nodes** by subsystem role (Main, Core, Tool, Simulation, ML Weights, Data/Figures, Legacy, Docs) with a matching bottom legend.
  - **Solid arrows (`-->`)** for **Data Flow** (upstream data/files → downstream consumers).
  - **Dashed arrows (`-.->`)** for **Call Dependencies** (callee → caller, e.g., core modules, LiveLink models, iterative feedback).
- **Strict Quality Rules**:
  - No label-obscured arrowheads (`nodeSpacing` / `rankSpacing` tuned for readability).
  - No false groupings (e.g., COMSOL `.mph` simulation models are kept separate from ML weight checkpoints).
  - No orphan-input nodes (every non-root node shows its inputs; terminal-only diagnostic scripts are explicitly annotated).
- **High-DPI PNG Export & Role Table**: Exports a crisp `project_map.png` to the project root and accompanies it with a File & Folder Role Table and execution order summary.

## Example Output

![Example Project Map](assets/example_project_map.png)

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
- `/project-map 梳理模型、训练/测试数据与脚本依赖，并导出 project_map.png`

## Structure

```text
project-map/
├── plugin.json
├── README.md
├── assets/
│   └── example_project_map.png
└── skills/
    └── project-map/
        └── SKILL.md
```
