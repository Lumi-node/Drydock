#!/usr/bin/env python3
"""
Context Compiler - One-shot project understanding for AI agents.

Runs all analyzers and compresses their output into a single structured
document optimized for AI consumption. This is the "drop an AI into a
project and it immediately understands everything" tool.

The output is designed to fit within a reasonable context window while
giving an AI agent enough information to:
  - Understand what the project does
  - Know where everything is
  - Understand the dependency structure
  - Know which components are extractable
  - Start working immediately

Usage:
    python context_compiler.py <project_path>
    python context_compiler.py <project_path> --output context.json
    python context_compiler.py <project_path> --output context.md --markdown
    python context_compiler.py <project_path> --budget 5000  # max ~5000 lines
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path
from datetime import datetime

# Import sibling analyzers
sys.path.insert(0, str(Path(__file__).parent))
from codemap import generate_codemap
from interface_extractor import extract_interfaces
from boundary_detector import detect_boundaries
from structure_analyzer import analyze_structure
from platform_detector import detect_all_platforms


def read_project_docs(project_path: Path) -> dict:
    """Read key documentation files for project understanding."""
    docs = {}

    doc_files = [
        "README.md", "README.rst", "README.txt", "README",
        "ARCHITECTURE.md", "DESIGN.md", "CONTRIBUTING.md",
        "docs/README.md", "docs/architecture.md",
    ]

    for doc_file in doc_files:
        filepath = project_path / doc_file
        if filepath.exists():
            try:
                content = filepath.read_text(encoding='utf-8', errors='ignore')
                # Truncate large docs
                if len(content) > 3000:
                    content = content[:3000] + "\n... (truncated)"
                docs[doc_file] = content
            except Exception:
                pass

    return docs


def detect_framework(project_path: Path) -> list[str]:
    """Detect frameworks and major libraries in use."""
    frameworks = []

    # Python
    for req_file in ["requirements.txt", "pyproject.toml", "setup.py", "Pipfile"]:
        filepath = project_path / req_file
        if filepath.exists():
            try:
                content = filepath.read_text(encoding='utf-8', errors='ignore').lower()
                checks = [
                    ("django", "Django"), ("flask", "Flask"), ("fastapi", "FastAPI"),
                    ("starlette", "Starlette"), ("celery", "Celery"),
                    ("sqlalchemy", "SQLAlchemy"), ("pydantic", "Pydantic"),
                    ("pytest", "pytest"), ("numpy", "NumPy"), ("pandas", "pandas"),
                    ("torch", "PyTorch"), ("tensorflow", "TensorFlow"),
                    ("transformers", "Transformers"), ("langchain", "LangChain"),
                    ("anthropic", "Anthropic SDK"), ("openai", "OpenAI SDK"),
                    ("boto3", "AWS SDK"), ("azure", "Azure SDK"),
                    ("semantic-kernel", "Semantic Kernel"),
                    ("httpx", "httpx"), ("aiohttp", "aiohttp"),
                    ("click", "Click"), ("typer", "Typer"),
                ]
                for marker, name in checks:
                    if marker in content and name not in frameworks:
                        frameworks.append(name)
            except Exception:
                pass

    # Node.js
    pkg_json = project_path / "package.json"
    if pkg_json.exists():
        try:
            data = json.loads(pkg_json.read_text())
            all_deps = {**data.get("dependencies", {}), **data.get("devDependencies", {})}
            checks = [
                ("react", "React"), ("next", "Next.js"), ("vue", "Vue"),
                ("nuxt", "Nuxt"), ("angular", "Angular"), ("svelte", "Svelte"),
                ("express", "Express"), ("fastify", "Fastify"), ("nest", "NestJS"),
                ("prisma", "Prisma"), ("drizzle", "Drizzle"), ("tailwindcss", "Tailwind"),
                ("typescript", "TypeScript"), ("jest", "Jest"), ("vitest", "Vitest"),
                ("vite", "Vite"), ("webpack", "webpack"), ("esbuild", "esbuild"),
            ]
            for marker, name in checks:
                for dep in all_deps:
                    if marker in dep.lower() and name not in frameworks:
                        frameworks.append(name)
                        break
        except Exception:
            pass

    # Rust
    cargo_toml = project_path / "Cargo.toml"
    if cargo_toml.exists():
        try:
            content = cargo_toml.read_text().lower()
            checks = [
                ("tokio", "Tokio"), ("actix", "Actix"), ("axum", "Axum"),
                ("serde", "Serde"), ("clap", "Clap"), ("diesel", "Diesel"),
                ("sqlx", "SQLx"), ("reqwest", "Reqwest"),
            ]
            for marker, name in checks:
                if marker in content and name not in frameworks:
                    frameworks.append(name)
        except Exception:
            pass

    return frameworks


def compile_context(
    project_path: str,
    budget: int = 8000,
    skip_graph: bool = False,
) -> dict:
    """Compile full project context."""

    project = Path(project_path).resolve()
    print(f"\nCompiling context for: {project.name}", flush=True)
    print(f"{'='*50}", flush=True)

    context = {
        "meta": {
            "project": project.name,
            "root": str(project),
            "compiled_at": datetime.now().isoformat(),
            "compiler_version": "1.0.0",
        },
    }

    # 1. Structure overview
    print("  [1/6] Analyzing structure...", flush=True)
    try:
        structure = analyze_structure(str(project))
        context["structure"] = {
            "total_files": structure["total_files"],
            "total_dirs": structure["total_dirs"],
            "total_size": structure["total_size_bytes"],
            "top_level_dirs": structure["top_level_dirs"],
            "file_types": {
                ext: data["count"]
                for ext, data in sorted(
                    structure["file_types"].items(),
                    key=lambda x: x[1]["count"],
                    reverse=True
                )[:15]
            },
            "largest_files": [
                {"path": f["path"], "size": f["size"]}
                for f in structure["largest_files"][:10]
            ],
        }
    except Exception as e:
        context["structure"] = {"error": str(e)}

    # 2. Platform detection
    print("  [2/6] Detecting platforms...", flush=True)
    try:
        platforms = detect_all_platforms(project)
        context["platforms"] = {
            "detected": [
                {
                    "name": p.platform,
                    "version": p.version,
                    "confidence": p.confidence,
                }
                for p in platforms.platforms
            ],
            "is_multi_platform": platforms.is_multi_platform,
        }
    except Exception as e:
        context["platforms"] = {"error": str(e)}

    # 3. Frameworks
    print("  [3/6] Detecting frameworks...", flush=True)
    context["frameworks"] = detect_framework(project)

    # 4. Code map (condensed)
    print("  [4/6] Building code map...", flush=True)
    try:
        codemap = generate_codemap(str(project), max_files=1500)
        context["codemap"] = {
            "languages": codemap["summary"]["languages"],
            "entry_points": codemap["entry_points"],
            # Only include files that have structure (classes/functions)
            "key_files": [],
        }

        for f in codemap["files"]:
            has_structure = any(
                f.get(k) for k in
                ["classes", "functions", "structs", "traits",
                 "interfaces", "enums", "impls", "exports"]
            )
            if has_structure and f.get("role") == "source":
                # Condense: just names, not full details
                entry = {"path": f["path"], "lines": f.get("line_count", 0)}

                for k in ["classes", "structs"]:
                    items = f.get(k, [])
                    if items:
                        entry[k] = [
                            {
                                "name": c["name"],
                                "methods": len(c.get("methods", [])),
                                "bases": c.get("bases", []),
                            }
                            for c in items
                        ]

                funcs = f.get("functions", [])
                if funcs:
                    entry["functions"] = [fn["name"] for fn in funcs]

                for k in ["traits", "interfaces", "enums"]:
                    items = f.get(k, [])
                    if items:
                        entry[k] = [x["name"] for x in items]

                exports = f.get("exports", [])
                if exports:
                    entry["exports"] = [e["name"] for e in exports]

                context["codemap"]["key_files"].append(entry)

    except Exception as e:
        context["codemap"] = {"error": str(e)}

    # 5. Interfaces (condensed)
    print("  [5/6] Extracting interfaces...", flush=True)
    try:
        interfaces = extract_interfaces(str(project))
        # Only include modules with meaningful public APIs
        context["interfaces"] = {
            "module_count": interfaces["summary"]["modules_with_interfaces"],
            "modules": {},
        }

        for mod_path, iface in interfaces["modules"].items():
            condensed = {}

            for cls in iface.get("classes", []):
                public_methods = [
                    m["name"] for m in cls.get("methods", [])
                    if not m["name"].startswith('_') or m["name"] == '__init__'
                ]
                if public_methods:
                    condensed.setdefault("classes", []).append({
                        "name": cls["name"],
                        "bases": cls.get("bases", []),
                        "methods": public_methods,
                    })

            func_names = [f["name"] for f in iface.get("functions", [])]
            if func_names:
                condensed["functions"] = func_names

            type_names = [t["name"] for t in iface.get("types", [])]
            if type_names:
                condensed["types"] = type_names

            export_names = [
                e["name"] if isinstance(e, dict) else e
                for e in iface.get("exports", [])
            ]
            if export_names:
                condensed["exports"] = export_names

            if condensed:
                context["interfaces"]["modules"][mod_path] = condensed

    except Exception as e:
        context["interfaces"] = {"error": str(e)}

    # 6. Boundaries (if not skipped)
    if not skip_graph:
        print("  [6/6] Detecting boundaries...", flush=True)
        try:
            boundaries = detect_boundaries(str(project), min_cluster=2)
            context["boundaries"] = {
                "clusters": [
                    {
                        "name": c.get("common_prefix") or f"cluster-{c['id']}",
                        "files": c["file_count"],
                        "cohesion": c["cohesion"],
                        "external_deps": c["external_dep_count"],
                        "extraction_risk": (
                            "low" if c["external_dep_count"] == 0 else
                            "medium" if c["external_dep_count"] <= 3 else "high"
                        ),
                    }
                    for c in boundaries["clusters"]
                ],
                "bridge_files": [
                    {"file": b["file"], "connects": b["connects_dirs"]}
                    for b in boundaries["bridges"][:10]
                ],
                "orphan_count": len(boundaries["orphans"]),
                "orphans": boundaries["orphans"][:20],
            }
        except Exception as e:
            context["boundaries"] = {"error": str(e)}
    else:
        print("  [6/6] Skipping boundary detection", flush=True)

    # 7. Project docs (bonus)
    docs = read_project_docs(project)
    if docs:
        context["docs"] = docs

    return context


def format_markdown(context: dict) -> str:
    """Format compiled context as markdown."""
    lines = [
        f"# Project Context: {context['meta']['project']}",
        "",
        f"*Compiled: {context['meta']['compiled_at']}*",
        "",
    ]

    # Structure
    s = context.get("structure", {})
    if s and "error" not in s:
        lines.extend([
            "## Structure",
            "",
            f"**{s.get('total_files', '?')} files** | "
            f"**{s.get('total_dirs', '?')} dirs** | "
            f"Top-level: {', '.join(f'`{d}`' for d in s.get('top_level_dirs', [])[:10])}",
            "",
        ])

    # Platforms & Frameworks
    platforms = context.get("platforms", {})
    frameworks = context.get("frameworks", [])
    if platforms.get("detected") or frameworks:
        lines.append("## Tech Stack")
        lines.append("")
        for p in platforms.get("detected", []):
            ver = f" {p['version']}" if p.get("version") else ""
            lines.append(f"- **{p['name']}**{ver} ({p['confidence']})")
        for f in frameworks:
            lines.append(f"- {f}")
        lines.append("")

    # Entry Points
    eps = context.get("codemap", {}).get("entry_points", [])
    if eps:
        lines.extend(["## Entry Points", ""])
        for ep in eps:
            lines.append(f"- `{ep['path']}` ({ep['type']})")
        lines.append("")

    # Key Files
    key_files = context.get("codemap", {}).get("key_files", [])
    if key_files:
        lines.extend(["## Key Source Files", ""])
        for f in key_files:
            parts = []
            for cls in f.get("classes", []) + f.get("structs", []):
                parts.append(f"class {cls['name']}({cls.get('methods', 0)} methods)")
            for fn_name in f.get("functions", [])[:5]:
                parts.append(f"fn {fn_name}")
            for t in f.get("traits", []) + f.get("interfaces", []):
                parts.append(f"interface {t}")

            detail = f" - {', '.join(parts)}" if parts else ""
            lines.append(f"- `{f['path']}` ({f.get('lines', '?')}L){detail}")
        lines.append("")

    # Boundaries
    bounds = context.get("boundaries", {})
    if bounds and "error" not in bounds:
        clusters = bounds.get("clusters", [])
        if clusters:
            lines.extend(["## Component Boundaries", "",
                          "| Component | Files | Cohesion | External Deps | Risk |",
                          "|-----------|-------|----------|---------------|------|"])
            for c in clusters:
                lines.append(
                    f"| `{c['name']}` | {c['files']} | "
                    f"{c['cohesion']} | {c['external_deps']} | "
                    f"{c['extraction_risk']} |"
                )
            lines.append("")

        bridges = bounds.get("bridge_files", [])
        if bridges:
            lines.extend(["### Bridge Files", ""])
            for b in bridges:
                lines.append(f"- `{b['file']}` connects {', '.join(b['connects'][:4])}")
            lines.append("")

    # Docs
    docs = context.get("docs", {})
    if docs:
        lines.extend(["## Project Documentation", ""])
        for filename, content in docs.items():
            lines.append(f"### {filename}")
            lines.append("")
            # Only first ~50 lines
            doc_lines = content.split('\n')[:50]
            lines.extend(doc_lines)
            if len(content.split('\n')) > 50:
                lines.append("*(truncated)*")
            lines.append("")

    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(
        description="Compile full project context for AI agent consumption"
    )
    parser.add_argument("project_path", help="Path to project")
    parser.add_argument("--output", "-o", help="Output file (default: stdout)")
    parser.add_argument("--markdown", "-m", action="store_true",
                       help="Output as markdown instead of JSON")
    parser.add_argument("--compact", "-c", action="store_true",
                       help="Compact JSON output")
    parser.add_argument("--skip-boundaries", action="store_true",
                       help="Skip boundary detection (faster)")
    parser.add_argument("--budget", type=int, default=8000,
                       help="Target output budget in lines (default: 8000)")

    args = parser.parse_args()

    project_path = Path(args.project_path).resolve()

    context = compile_context(
        str(project_path),
        budget=args.budget,
        skip_graph=args.skip_boundaries,
    )

    if args.markdown:
        output = format_markdown(context)
    else:
        indent = None if args.compact else 2
        output = json.dumps(context, indent=indent, default=str)

    if args.output:
        Path(args.output).write_text(output)
        print(f"\nContext compiled to: {args.output}")
        print(f"  Size: {len(output):,} chars")
    else:
        print(output)

    print(f"\nDone. Project '{context['meta']['project']}' is ready for AI agent consumption.")


if __name__ == "__main__":
    main()
