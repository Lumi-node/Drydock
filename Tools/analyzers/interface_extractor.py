#!/usr/bin/env python3
"""
Interface Extractor - Extract public API surfaces from codebases.

Answers: "What does this module/package expose?" without reading implementations.
An AI agent uses this to understand boundaries - what can be imported, called,
or composed from each part of a project.

Extracts:
  - Public function signatures (with types)
  - Public class interfaces (public methods, no internals)
  - Exported types, interfaces, enums
  - Module-level __all__ / export declarations
  - Package-level re-exports

Supports: Python, JavaScript/TypeScript, Rust, Go, C#

Output: JSON (default) or markdown (--markdown)

Usage:
    python interface_extractor.py <project_path>
    python interface_extractor.py <project_path> --output interfaces.json
    python interface_extractor.py src/core/ --markdown
"""

import argparse
import ast
import json
import os
import re
from collections import defaultdict
from pathlib import Path
from typing import Optional


SKIP_DIRS = {
    '.git', 'node_modules', '__pycache__', 'venv', '.venv',
    'dist', 'build', 'target', '.next', 'vendor', 'test',
    'tests', '__tests__', 'coverage', '.tox', '.eggs',
}


def extract_python_interface(filepath: Path) -> Optional[dict]:
    """Extract public interface from a Python file."""
    try:
        content = filepath.read_text(encoding='utf-8', errors='ignore')
        tree = ast.parse(content)
    except (SyntaxError, UnicodeDecodeError):
        return None

    interface = {
        "exports": [],
        "classes": [],
        "functions": [],
        "types": [],
        "constants": [],
    }

    # Check for __all__
    all_names = None
    for node in ast.iter_child_nodes(tree):
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == '__all__':
                    if isinstance(node.value, (ast.List, ast.Tuple)):
                        all_names = set()
                        for elt in node.value.elts:
                            if isinstance(elt, ast.Constant) and isinstance(elt.value, str):
                                all_names.add(elt.value)
                    interface["exports"] = [
                        {"name": n} for n in sorted(all_names)
                    ] if all_names else []

    for node in ast.iter_child_nodes(tree):
        # Skip private names
        name = getattr(node, 'name', None)
        if name and name.startswith('_') and not name.startswith('__'):
            continue

        # If __all__ exists, only include listed names
        if all_names is not None and name and name not in all_names:
            continue

        if isinstance(node, ast.ClassDef):
            cls_info = {
                "name": node.name,
                "bases": [ast.unparse(b) for b in node.bases],
                "decorators": [ast.unparse(d) for d in node.decorator_list],
                "methods": [],
                "class_methods": [],
                "properties": [],
                "line": node.lineno,
            }

            # Get docstring
            if (node.body and isinstance(node.body[0], ast.Expr)
                    and isinstance(node.body[0].value, ast.Constant)
                    and isinstance(node.body[0].value.value, str)):
                doc = node.body[0].value.value.strip()
                # First line only
                cls_info["doc"] = doc.split('\n')[0]

            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    if item.name.startswith('_') and item.name != '__init__':
                        continue

                    sig = _python_func_sig(item)

                    if any(isinstance(d, ast.Name) and d.id == 'property'
                           for d in item.decorator_list):
                        cls_info["properties"].append(sig)
                    elif any(isinstance(d, ast.Name) and d.id == 'classmethod'
                             for d in item.decorator_list):
                        cls_info["class_methods"].append(sig)
                    elif any(isinstance(d, ast.Name) and d.id == 'staticmethod'
                             for d in item.decorator_list):
                        cls_info["class_methods"].append(sig)
                    else:
                        cls_info["methods"].append(sig)

            interface["classes"].append(cls_info)

        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            sig = _python_func_sig(node)

            # Get docstring
            if (node.body and isinstance(node.body[0], ast.Expr)
                    and isinstance(node.body[0].value, ast.Constant)
                    and isinstance(node.body[0].value.value, str)):
                doc = node.body[0].value.value.strip()
                sig["doc"] = doc.split('\n')[0]

            interface["functions"].append(sig)

        elif isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id.isupper():
                    try:
                        val = ast.unparse(node.value)
                        if len(val) < 120:
                            interface["constants"].append({
                                "name": target.id,
                                "value": val,
                                "line": node.lineno,
                            })
                    except Exception:
                        pass

        # TypeAlias (Python 3.12+) or simple type assignments
        elif isinstance(node, ast.AnnAssign):
            if isinstance(node.target, ast.Name):
                name = node.target.name if hasattr(node.target, 'name') else node.target.id
                if node.annotation:
                    ann = ast.unparse(node.annotation)
                    if 'TypeAlias' in ann or 'TypeVar' in ann:
                        val = ast.unparse(node.value) if node.value else ""
                        interface["types"].append({
                            "name": name,
                            "definition": val[:100],
                            "line": node.lineno,
                        })

    # Remove empty sections
    return {k: v for k, v in interface.items() if v}


def _python_func_sig(node) -> dict:
    """Build a function signature dict from a Python AST node."""
    args = []
    for arg in node.args.args:
        if arg.arg in ('self', 'cls'):
            continue
        a = {"name": arg.arg}
        if arg.annotation:
            a["type"] = ast.unparse(arg.annotation)
        args.append(a)

    # Defaults
    num_defaults = len(node.args.defaults)
    if num_defaults:
        non_default_count = len(args) - num_defaults
        for i, default in enumerate(node.args.defaults):
            idx = non_default_count + i
            if idx < len(args):
                try:
                    args[idx]["default"] = ast.unparse(default)[:40]
                except Exception:
                    pass

    # *args, **kwargs
    if node.args.vararg:
        args.append({"name": f"*{node.args.vararg.arg}"})
    if node.args.kwarg:
        args.append({"name": f"**{node.args.kwarg.arg}"})

    sig = {
        "name": node.name,
        "args": args,
        "line": node.lineno,
    }

    if node.returns:
        sig["returns"] = ast.unparse(node.returns)

    if isinstance(node, ast.AsyncFunctionDef):
        sig["async"] = True

    return sig


def extract_js_ts_interface(filepath: Path) -> Optional[dict]:
    """Extract public interface from a JS/TS file."""
    try:
        content = filepath.read_text(encoding='utf-8', errors='ignore')
    except Exception:
        return None

    interface = {
        "exports": [],
        "classes": [],
        "functions": [],
        "types": [],
        "constants": [],
    }

    lines = content.split('\n')

    for i, line in enumerate(lines, 1):
        # Exported functions
        m = re.match(
            r'^export\s+(?:default\s+)?(?:async\s+)?function\s+(\w+)\s*'
            r'(?:<[^>]*>)?\s*\(([^)]*)\)(?:\s*:\s*([^\{]+))?',
            line
        )
        if m:
            interface["functions"].append({
                "name": m.group(1),
                "args_raw": m.group(2).strip()[:100],
                "returns": m.group(3).strip() if m.group(3) else None,
                "line": i,
            })
            continue

        # Exported arrow functions
        m = re.match(
            r'^export\s+(?:default\s+)?(?:const|let)\s+(\w+)\s*'
            r'(?::\s*[^=]+)?\s*=\s*(?:async\s+)?'
            r'(?:\(([^)]*)\)|(\w+))\s*(?::\s*([^\s=>]+))?\s*=>',
            line
        )
        if m:
            interface["functions"].append({
                "name": m.group(1),
                "args_raw": (m.group(2) or m.group(3) or "").strip()[:100],
                "line": i,
            })
            continue

        # Exported classes
        m = re.match(
            r'^export\s+(?:default\s+)?(?:abstract\s+)?class\s+(\w+)'
            r'(?:\s+extends\s+([\w.]+))?'
            r'(?:\s+implements\s+([\w.,\s]+))?',
            line
        )
        if m:
            interface["classes"].append({
                "name": m.group(1),
                "extends": m.group(2),
                "implements": [x.strip() for x in m.group(3).split(',')] if m.group(3) else [],
                "line": i,
            })
            continue

        # Exported interfaces
        m = re.match(
            r'^export\s+(?:default\s+)?interface\s+(\w+)'
            r'(?:\s+extends\s+([\w.,\s]+))?',
            line
        )
        if m:
            interface["types"].append({
                "name": m.group(1),
                "kind": "interface",
                "extends": [x.strip() for x in m.group(2).split(',')] if m.group(2) else [],
                "line": i,
            })
            continue

        # Exported types
        m = re.match(r'^export\s+type\s+(\w+)(?:<[^>]*>)?\s*=\s*(.+)', line)
        if m:
            interface["types"].append({
                "name": m.group(1),
                "kind": "type",
                "definition": m.group(2).strip()[:100],
                "line": i,
            })
            continue

        # Exported enums
        m = re.match(r'^export\s+(?:const\s+)?enum\s+(\w+)', line)
        if m:
            interface["types"].append({
                "name": m.group(1),
                "kind": "enum",
                "line": i,
            })
            continue

        # Exported constants
        m = re.match(r'^export\s+const\s+(\w+)\s*(?::\s*([^=]+))?\s*=\s*(.+)', line)
        if m:
            interface["constants"].append({
                "name": m.group(1),
                "type": m.group(2).strip() if m.group(2) else None,
                "value": m.group(3).strip()[:80],
                "line": i,
            })
            continue

        # Re-exports
        m = re.match(r'^export\s*\{([^}]+)\}\s*(?:from\s*[\'"]([^\'"]+)[\'"])?', line)
        if m:
            names = [n.strip().split(' as ')[-1].strip()
                     for n in m.group(1).split(',')]
            source = m.group(2)
            for name in names:
                if name:
                    interface["exports"].append({
                        "name": name,
                        "from": source,
                        "line": i,
                    })

        # export * from
        m = re.match(r'^export\s*\*\s*(?:as\s+(\w+)\s+)?from\s*[\'"]([^\'"]+)[\'"]', line)
        if m:
            interface["exports"].append({
                "name": m.group(1) or "*",
                "from": m.group(2),
                "line": i,
            })

    return {k: v for k, v in interface.items() if v}


def extract_rust_interface(filepath: Path) -> Optional[dict]:
    """Extract public interface from a Rust file."""
    try:
        content = filepath.read_text(encoding='utf-8', errors='ignore')
    except Exception:
        return None

    interface = {
        "functions": [],
        "structs": [],
        "traits": [],
        "enums": [],
        "types": [],
    }

    lines = content.split('\n')

    for i, line in enumerate(lines, 1):
        # Public functions
        m = re.match(
            r'^pub(?:\([^)]*\))?\s+(?:async\s+)?(?:unsafe\s+)?fn\s+(\w+)'
            r'\s*(?:<[^>]*>)?\s*\(([^)]*)\)(?:\s*->\s*(.+?))?(?:\s*(?:where|{))',
            line
        )
        if m:
            interface["functions"].append({
                "name": m.group(1),
                "args_raw": m.group(2).strip()[:100],
                "returns": m.group(3).strip() if m.group(3) else None,
                "line": i,
            })

        # Public structs
        m = re.match(r'^pub(?:\([^)]*\))?\s+struct\s+(\w+)', line)
        if m:
            interface["structs"].append({"name": m.group(1), "line": i})

        # Public traits
        m = re.match(r'^pub(?:\([^)]*\))?\s+trait\s+(\w+)', line)
        if m:
            interface["traits"].append({"name": m.group(1), "line": i})

        # Public enums
        m = re.match(r'^pub(?:\([^)]*\))?\s+enum\s+(\w+)', line)
        if m:
            interface["enums"].append({"name": m.group(1), "line": i})

        # Type aliases
        m = re.match(r'^pub(?:\([^)]*\))?\s+type\s+(\w+)(?:<[^>]*>)?\s*=\s*(.+);', line)
        if m:
            interface["types"].append({
                "name": m.group(1),
                "definition": m.group(2).strip()[:100],
                "line": i,
            })

    return {k: v for k, v in interface.items() if v}


def extract_go_interface(filepath: Path) -> Optional[dict]:
    """Extract public interface from a Go file (exported = capitalized)."""
    try:
        content = filepath.read_text(encoding='utf-8', errors='ignore')
    except Exception:
        return None

    interface = {
        "functions": [],
        "structs": [],
        "interfaces": [],
        "methods": [],
        "types": [],
    }

    lines = content.split('\n')

    # Get package name
    pkg = None
    for line in lines:
        m = re.match(r'^package\s+(\w+)', line)
        if m:
            pkg = m.group(1)
            break

    for i, line in enumerate(lines, 1):
        # Exported functions (capitalized)
        m = re.match(r'^func\s+([A-Z]\w*)\s*\(([^)]*)\)(?:\s*(?:\(([^)]*)\)|(\S+)))?', line)
        if m:
            interface["functions"].append({
                "name": m.group(1),
                "args_raw": m.group(2).strip()[:100],
                "returns": (m.group(3) or m.group(4) or "").strip()[:60] or None,
                "line": i,
            })

        # Exported methods
        m = re.match(
            r'^func\s+\(\w+\s+\*?(\w+)\)\s+([A-Z]\w*)\s*\(([^)]*)\)'
            r'(?:\s*(?:\(([^)]*)\)|(\S+)))?',
            line
        )
        if m:
            interface["methods"].append({
                "receiver": m.group(1),
                "name": m.group(2),
                "args_raw": m.group(3).strip()[:100],
                "returns": (m.group(4) or m.group(5) or "").strip()[:60] or None,
                "line": i,
            })

        # Exported structs
        m = re.match(r'^type\s+([A-Z]\w*)\s+struct\b', line)
        if m:
            interface["structs"].append({"name": m.group(1), "line": i})

        # Exported interfaces
        m = re.match(r'^type\s+([A-Z]\w*)\s+interface\b', line)
        if m:
            interface["interfaces"].append({"name": m.group(1), "line": i})

    result = {k: v for k, v in interface.items() if v}
    if pkg and result:
        result["package"] = pkg
    return result


LANG_MAP = {
    '.py': ('python', extract_python_interface),
    '.js': ('javascript', extract_js_ts_interface),
    '.jsx': ('javascript', extract_js_ts_interface),
    '.mjs': ('javascript', extract_js_ts_interface),
    '.ts': ('typescript', extract_js_ts_interface),
    '.tsx': ('typescript', extract_js_ts_interface),
    '.rs': ('rust', extract_rust_interface),
    '.go': ('go', extract_go_interface),
}


def extract_interfaces(project_path: str) -> dict:
    """Extract all public interfaces from a project."""
    project = Path(project_path).resolve()

    modules = {}
    lang_summary = defaultdict(int)

    for root, dirs, files in os.walk(project):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith('.')]

        for filename in sorted(files):
            filepath = Path(root) / filename
            ext = filepath.suffix.lower()

            if ext not in LANG_MAP:
                continue

            lang, extractor = LANG_MAP[ext]
            interface = extractor(filepath)

            if interface:
                rel_path = str(filepath.relative_to(project))
                interface["lang"] = lang
                modules[rel_path] = interface
                lang_summary[lang] += 1

    return {
        "project": project.name,
        "root": str(project),
        "summary": {
            "modules_with_interfaces": len(modules),
            "by_language": dict(lang_summary),
        },
        "modules": modules,
    }


def format_markdown(data: dict) -> str:
    """Format interfaces as markdown."""
    lines = [
        f"# Interfaces: {data['project']}",
        "",
        f"**Modules with public interfaces:** {data['summary']['modules_with_interfaces']}",
        "",
    ]

    for mod_path, iface in sorted(data['modules'].items()):
        lines.append(f"## `{mod_path}`")
        lines.append("")

        if iface.get("package"):
            lines.append(f"**Package:** `{iface['package']}`")
            lines.append("")

        if iface.get("exports"):
            export_strs = []
            for e in iface["exports"]:
                if isinstance(e, str):
                    export_strs.append(f"`{e}`")
                else:
                    src = f" (from {e.get('from', '?')})" if e.get('from') else ""
                    export_strs.append(f"`{e['name']}`{src}")
            lines.append("**Exports:** " + ", ".join(export_strs))
            lines.append("")

        for cls in iface.get("classes", []):
            bases = f" extends {', '.join(cls.get('bases', []))}" if cls.get('bases') else ""
            lines.append(f"### class `{cls['name']}`{bases}")
            if cls.get("doc"):
                lines.append(f"  {cls['doc']}")
            lines.append("")

            for method in cls.get("methods", []) + cls.get("class_methods", []):
                args_str = ", ".join(
                    f"{a['name']}: {a.get('type', '?')}" for a in method.get("args", [])
                )
                ret = f" -> {method['returns']}" if method.get("returns") else ""
                lines.append(f"- `{method['name']}({args_str}){ret}`")

            for prop in cls.get("properties", []):
                ret = f": {prop['returns']}" if prop.get("returns") else ""
                lines.append(f"- (property) `{prop['name']}{ret}`")

            lines.append("")

        for func in iface.get("functions", []):
            if func.get("args"):
                args_str = ", ".join(
                    f"{a['name']}: {a.get('type', '?')}" for a in func["args"]
                )
            else:
                args_str = func.get("args_raw", "")

            ret = f" -> {func['returns']}" if func.get("returns") else ""
            prefix = "async " if func.get("async") else ""
            doc = f"  # {func['doc']}" if func.get("doc") else ""
            lines.append(f"- `{prefix}{func['name']}({args_str}){ret}`{doc}")

        if iface.get("functions"):
            lines.append("")

        for t in iface.get("types", []):
            kind = t.get("kind", "type")
            defn = f" = {t['definition']}" if t.get("definition") else ""
            lines.append(f"- ({kind}) `{t['name']}{defn}`")

        for t in iface.get("traits", []):
            lines.append(f"- (trait) `{t['name']}`")

        for s in iface.get("structs", []):
            lines.append(f"- (struct) `{s['name']}`")

        for e in iface.get("enums", []):
            lines.append(f"- (enum) `{e['name']}`")

        if iface.get("constants"):
            lines.append("")
            for c in iface["constants"]:
                lines.append(f"- const `{c['name']}` = {c.get('value', '?')}")

        lines.append("")

    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(
        description="Extract public interfaces for AI agent consumption"
    )
    parser.add_argument("project_path", help="Path to project")
    parser.add_argument("--output", "-o", help="Output file (default: stdout)")
    parser.add_argument("--markdown", "-m", action="store_true",
                       help="Output as markdown instead of JSON")
    parser.add_argument("--compact", "-c", action="store_true",
                       help="Compact JSON output")

    args = parser.parse_args()

    project_path = Path(args.project_path).resolve()
    print(f"Extracting interfaces: {project_path}", flush=True)

    data = extract_interfaces(str(project_path))

    if args.markdown:
        output = format_markdown(data)
    else:
        indent = None if args.compact else 2
        output = json.dumps(data, indent=indent, default=str)

    if args.output:
        Path(args.output).write_text(output)
        print(f"Interfaces written to: {args.output}")
        print(f"  Modules: {data['summary']['modules_with_interfaces']}")
    else:
        print(output)


if __name__ == "__main__":
    main()
