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

### 3. Render Visual Architecture & Role Summary

#### Mermaid Flowchart Rules (default output)

**Layout — aim for a square, not a wide banner:**
- Prefer `flowchart TD` (top-down) over `flowchart LR` (left-right) so the
  diagram grows vertically and stays compact.
- Use `subgraph` blocks to cluster related nodes; keep the number of top-level
  columns ≤ 3 so the chart does not become a wide horizontal strip.
- If you must use `flowchart LR`, balance the number of rows and columns so the
  aspect ratio stays close to 1:1.

**Data-flow pipeline — place intermediate processors IN the pipeline:**
- When a core function (e.g., `src/extract_branch.m`) is called inside a main
  script's loop and directly determines what gets written to output, place that
  function **between** the driving script and the output data nodes in the
  diagram — not off to the side — so the reader can see the full chain:
  `run_script → core_function → output_data`.
- Use a dashed back-edge (`-.->`) only for feedback or fallback paths (e.g.,
  retry loops), clearly labelled.

**Color coding to highlight component relationships:**
- Assign a consistent `style` or `classDef` color to each logical group so
  related nodes share a visual identity across the diagram:
  - **Main / Entry scripts** — blue tones (e.g., `fill:#4A90D9,color:#fff`)
  - **Core algorithm modules (src/)** — purple/violet (e.g., `fill:#7B5EA7,color:#fff`)
  - **Tools / Utilities** — teal/cyan (e.g., `fill:#2AACB8,color:#fff`)
  - **COMSOL / Simulation files (.mph)** — orange (e.g., `fill:#E8853D,color:#fff`)
  - **ML model weights / checkpoints** — coral/red (e.g., `fill:#D94F4F,color:#fff`)
  - **Output / Data artifacts** — green (e.g., `fill:#4CAF50,color:#fff`)
  - **Test / Legacy data** — grey (e.g., `fill:#9E9E9E,color:#fff`)
  - **Docs / Literature** — yellow (e.g., `fill:#F5C518,color:#333`)
- Apply `classDef` at the top of the diagram and assign classes to every node.
- **Color & Edge Legend (图例):** Always include a legend showing both:
  1. Every node color category used in the diagram (Main / Core / Tool / Simulation / ML Weights / Data / Legacy / Docs).
  2. Edge line styles distinguishing **Data Flow** (solid arrow `-->`: upstream data/file/array $\rightarrow$ downstream consumer/artifact) vs. **Call / Service Dependency** (dashed arrow `-.->`: **Callee $\dashrightarrow$ Caller**, e.g., module/solver/weights providing functionality to the calling script).
  When rendering to PNG/HTML, place a clean horizontal legend bar at the bottom; when rendering pure Mermaid markdown, include a compact `Legend` subgraph or note.
- **Edge Direction & Arrowhead Visibility (CRITICAL):**
  - Always use directional arrows (`-->` for data flow, `-.->` for callee-to-caller dependencies) — never use undirected links (`---`).
  - Keep direction 100% consistent: all data-flow edges point `source --> target`, and all call/service edges point `callee -.-> caller` (e.g., `extract_branch -.-> run_batch_gen`, `model -.-> train_surrogate`, `dispersion_metrics -.-> eval_surrogate`).
  - **Never let edge labels obscure arrowheads:** In `flowchart TD`, if two connected nodes sit side-by-side on the same horizontal rank, Mermaid's default `nodeSpacing` (~50 px) is often narrower than the edge label, causing the label box to cover the arrowhead so the direction becomes unreadable. To prevent this:
    1. Prefer vertical (top-down) chains (`A -->|label| B`) over horizontal same-rank edges whenever possible.
    2. Set generous spacing in Mermaid config (`flowchart: { nodeSpacing: 90, rankSpacing: 65 }`) so any remaining horizontal edges are long enough to show both the label and a clear arrowhead.
    3. Keep edge direction consistent with data/control flow (e.g., `producer -->|outputs| artifact -->|loads| consumer`, `module -->|defines| trainer`, `checkpoint -->|loads| eval_script`).
    4. **No orphan-input nodes (except true root sources):** Every code, model, and artifact node—other than true root sources that require no upstream input (e.g., a `.mph` simulation file)—must have at least one incoming arrow showing its input data, config, or caller (e.g., `dataset -->|loads| verify_dataset`, `ml_data -->|loads test| eval_surrogate`, `checkpoints -->|loads| eval_surrogate`).
    5. **No unexplained terminal sinks:** Every script that writes files (images `.png`, spreadsheets `.csv`/`.xlsx`, `.mat`, `.json`, etc.) or returns computed metrics to downstream scripts must have outgoing `-->|outputs|` or `-->|calls|` arrows to those target nodes. Only if a script genuinely writes no files and has no downstream callers (e.g., a terminal-only diagnostic probe like `inspect_model.m`), state its purpose and `(terminal output only)` directly in its node label.
- Quote node labels containing parentheses or special characters.

**Avoid false groupings:**
- Never place a COMSOL `.mph` and an ML weight file in the same subgraph just
  because they share a folder name like `model/`. Use separate subgraphs or
  standalone nodes and explain in the role table that they are unrelated.

**Interactive HTML Diagram** (when the user asks for an interactive / clickable
map and `generative_ui` is available):
- Render a clean interactive node-graph where clicking any file shows its role,
  summary, inputs, outputs, and callers.
- Apply the same color coding scheme described above.

**Export to PNG (Default — Always Save `project_map.png` to Project Root):**
- By default, always export the rendered Mermaid architecture diagram to `<project_root>/project_map.png` (in addition to or alongside the Mermaid markdown / role table).
- If `mmdc` (Mermaid CLI) or Playwright is unavailable, render a standalone HTML
  with `mermaid.js` (`flowchart: { useMaxWidth: false, nodeSpacing: 90, rankSpacing: 65 }`,
  SVG scaled to `96vw`/`96vh` inside a square viewport) using Edge/Chrome headless at 2x DPI:
  `msedge.exe --headless=new --disable-gpu --no-sandbox --hide-scrollbars --force-device-scale-factor=2 --window-size=1000,1000 --virtual-time-budget=5000 --screenshot="<project_root>/project_map.png" "file:///..."`
- Always inspect the generated PNG with `read_file` to verify:
  1. Text is crisp and the diagram fills the square canvas without excessive whitespace.
  2. **Every labelled edge has a clearly visible, unobstructed arrowhead** pointing
     from source to target (not covered by the edge label or clipped against a node
     border). If any arrowhead is obscured, increase `nodeSpacing`/`rankSpacing` or
     restructure the horizontal edge into a vertical step and re-export.
  3. **Color legend is present and legible**, matching every node color used in
     the diagram.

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
