---
name: project-map
description: >-
  Scan a project workspace and visualize the structure, roles, and dependencies
  of all files (Main entry scripts, src/ core modules, tools/ utilities, MATLAB
  .m files, COMSOL .mph models, training/test data, Excel .xlsx/.csv, and PDF
  papers). Use when the user asks to visualize file relationships, identify the
  main script, understand what each folder/file (such as src/) does, or generate
  a project architecture/dependency map.
---

# Project Map (项目结构与代码关系可视化)

Quickly scan any scientific computing, engineering simulation, or ML/data project,
identify what every file and folder does, trace call chains and data flows, and
present a clear visual map.

## Workflow

### 1. Scan Workspace Inventory
1. List the project directory tree (depth 2–3), including file extensions, sizes,
   and modification times (ignore `.git`, `__pycache__`, `node_modules`, `.venv`).
2. Group discovered files by category:
   - **Main / Entry**: Top-level orchestration scripts (`main.*`, `run_*.m`,
     `train.py`, `eval.py`, `merge_*.m`, etc.).
   - **Core Modules (`src/`, `lib/`, `core/`)**: Reusable functions, physics
     extraction, neural network definitions, solvers.
   - **Utilities & Tools (`tools/`, `utils/`, `scripts/`)**: Inspection probes,
     dataset verification, plotting, one-off helpers.
   - **Simulation Files**: COMSOL `.mph`, Simulink `.slx` — physical simulation
     models driven by external solvers. Keep separate from ML model weights.
   - **ML / Trained Model Weights**: `.pt`, `.pth`, `.onnx`, `.h5`, `checkpoints/`
     — deep-learning artifacts. Keep separate from simulation files even if both
     happen to live under a folder called "model/".
   - **Data Artifacts (Train / Test / Output)**: `.mat`, `.csv`, `.xlsx`/`.xls`,
     `.npy`/`.npz`, `output/`, `test_results/`, `data/`.
   - **Literature & Docs**: `.pdf` papers, `.md` notes, `README.*`.

### 2. Inspect Responsibilities & Dependencies
For each code file (`.m`, `.py`, `.ipynb`, `.sh`, `.ps1`):
1. Read the header comments / docstrings and top-level imports / `addpath` /
   function definitions to determine its exact purpose.
2. Search for cross-references (e.g., `rg -n` for function names, file paths,
   `.mph`, `.csv`, `.mat`, `.xlsx`) to trace:
   - **Call relationships**: Which Main script calls which `src/` or `tools/`
     functions.
   - **Data & Model I/O**: Which script loads which `.mph` / `.xlsx` / `.mat` /
     `.csv` and writes which training/test outputs or figures.
3. For non-code files (`.mph`, `.xlsx`, `.csv`, `.pdf`, `test_results/`):
   - Note where they are referenced in code, or inspect CSV/Excel headers/row
     counts (and PDF filenames/metadata) so the user knows whether a dataset is
     for training, validation, testing, or reference literature.
4. Never guess uninspected file contents; if a file was not read (e.g., binary
   `.mph` or unread `.pdf`), label it by its observed references and metadata.
5. **Do NOT group unrelated things together just because they share a name or
   folder**: e.g., a COMSOL `.mph` simulation model and a deep-learning trained
   weight file are fundamentally different; never place them in the same subgraph
   simply because both are called "model".

### 3. Render Interactive Graph, PNG & Role Summary

#### Interactive Graph (Default — `project_map.html` + `project_map.png`)
By default, render a `graphify`-style interactive `vis-network` HTML map (`<project_root>/project_map.html`) plus a 2x-DPI snapshot (`<project_root>/project_map.png`) using the bundled renderer `scripts/render_map.py` (located beside this `SKILL.md`):

1. **Build `project_map.json`** in your scratch folder (`<appDataDir>/brain/<conversation-id>/scratch/project_map.json`) with all discovered nodes and directional edges:
   ```json
   {
     "title": "<Project Name> 项目架构与文件关系图",
     "nodes": [
       {
         "id": "run_batch",
         "label": "run_batch_gen.m",
         "group": "main",
         "path": "run_batch_gen.m",
         "role": "主入口脚本",
         "summary": "并行 LHS 采样并调用 COMSOL LiveLink 批量计算色散",
         "inputs": ["2Dband.mph", "src/extract_branch.m"],
         "outputs": ["output/dataset_2D_part*.mat/.csv"]
       }
     ],
     "edges": [
       {"from": "extract_branch", "to": "run_batch", "kind": "call", "label": "提供特征枝提取"},
       {"from": "run_batch", "to": "parts", "kind": "data", "label": "outputs"}
     ]
   }
   ```
   - **Valid `group` values** (mapped to `project-map`'s 8 subsystem colors):
     `main` (Main / Entry, blue `#4A90D9`), `core` (Core Modules, purple `#7B5EA7`), `tool` (Tools & Utilities, teal `#2AACB8`), `sim` (Simulation `.mph`/`.slx`, orange `#E8853D`), `ml` (ML Weights / Checkpoints, coral `#D94F4F`), `data` (Data & Figures, green `#4CAF50`), `legacy` (Test & Legacy, grey `#9E9E9E`), `docs` (Docs & Literature, yellow `#F5C518`).
   - **Edge Direction & Line Semantics (CRITICAL):**
     - Every edge is strictly directional (`from` → `to`).
     - `kind: "data"` (solid line): **`upstream data/file/array --> downstream consumer/artifact`** (`outputs`, `loads`, `saves`, `stats`).
     - `kind: "call"` (dashed line): **`callee -.-> caller`** (module/solver/weights providing functionality to the calling script, e.g., `extract_branch -.-> run_batch_gen`, `model.py -.-> train_surrogate.py`, `dispersion_metrics.py -.-> eval_surrogate.py`).
   - **No orphan-input nodes (except true root sources):** Every code, model, and artifact node—other than true root sources that require no upstream input (e.g., a `.mph` simulation file)—must have at least one incoming edge.
   - **No unexplained terminal sinks:** Every script that writes files or returns computed metrics must have outgoing edges, or explicitly note `(terminal output only)` in `summary`/`label`.
   - **Avoid false groupings:** Never assign `.mph` simulation files and ML checkpoints to the same `group` even if both live under `model/`.

2. **Render `project_map.html` and `project_map.png`:**
   ```powershell
   python "<skill_dir>/scripts/render_map.py" "<scratch_dir>/project_map.json" -o "<project_root>/project_map.html" --png "<project_root>/project_map.png"
   ```
   - Pass `--lang en` if the user asks for an English UI (default is `zh`).
   - Omit `--png` if the user asks for HTML only, or if headless Edge/Chrome is unavailable (fall back to Mermaid PNG export below if needed).
   - Always inspect `<project_root>/project_map.png` with `read_file` to verify nodes are readable, not clipped, and separated by subsystem colors with the sidebar & legend visible.

#### Mermaid Flowchart (Chat Summary / Fallback)
When embedding a quick visual directly in chat (or falling back if browser PNG export is unavailable):
- Prefer `flowchart TD` (or compact `flowchart LR`), apply matching `classDef` colors, use `-->` for data flow and `-.->` for `callee -.-> caller`, keep `nodeSpacing: 90, rankSpacing: 65`, quote labels containing parentheses/special chars, and include a compact legend.

Follow the diagram with a **File & Folder Role Table**:

| File / Folder | Role | What It Does | Calls / Depends On |
| :--- | :--- | :--- | :--- |
| ... | Main / Core / Tool / SimModel / MLModel / Data / Docs | Concise 1-line summary | Upstream & downstream links |

### 4. Highlight Entry Points & Next Actions
Conclude with:
- Which file(s) are the **Main entry points** and in what order they should be
  run (e.g., `run_batch_gen` -> `merge_dataset` -> `verify_dataset`).
- Any **unused / orphaned / temporary** files or unclear folders (such as
  unreferenced scripts or `test_results/`).
- Call out any cases where things share a name (e.g., "model") but belong to
  completely different subsystems, so the user is not confused.
