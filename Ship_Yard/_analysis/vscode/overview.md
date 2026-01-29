# VS Code - Project Overview

## Source

| Field | Value |
|-------|-------|
| Origin | Microsoft |
| Repository | https://github.com/microsoft/vscode |
| Local Path | `Ship_Yard/_intake/vscode/` |
| License | MIT |
| Primary Language | TypeScript (6,095 files, 76MB) |
| Intake Date | 2025-01-29 |
| Node Version | 22.21.1 |

## What Is It?

VS Code is Microsoft's **open-source code editor** built on Electron. It's the most popular code editor in the world with:

- **Monaco Editor** - The core text editing component
- **Language Server Protocol (LSP)** - Standard for code intelligence
- **Extension System** - Thousands of plugins
- **Integrated Terminal** - Built-in shell
- **Debugger** - Multi-language debugging
- **Git Integration** - Version control built-in

## Why It's In Drydock

### HIGH VALUE Components for Extraction

| Component | Location | Value for Drydock |
|-----------|----------|-------------------|
| **Symbol Indexing** | `src/vs/workbench/services/search/` | Fast codebase scanning |
| **Language Services** | `src/vs/editor/common/languages/` | Code understanding |
| **AST/Tokenization** | `src/vs/editor/common/tokenization/` | Parse any language |
| **File Search (ripgrep)** | `src/vs/workbench/services/search/` | Blazing fast search |
| **Text Model** | `src/vs/editor/common/model/` | Efficient text handling |
| **URI Handling** | `src/vs/base/common/uri.ts` | Cross-platform paths |
| **Event System** | `src/vs/base/common/event.ts` | Reactive patterns |
| **Cancellation** | `src/vs/base/common/cancellation.ts` | Async control |

### MEDIUM VALUE Components

| Component | Location | Value |
|-----------|----------|-------|
| **Configuration** | `src/vs/platform/configuration/` | Settings management |
| **Files Service** | `src/vs/platform/files/` | Cross-platform file ops |
| **Logging** | `src/vs/platform/log/` | Structured logging |
| **Storage** | `src/vs/platform/storage/` | Persistence |
| **Commands** | `src/vs/platform/commands/` | Command pattern |

## Architecture

```
src/vs/
├── base/           # ★ GOLD - Core utilities, zero dependencies
│   ├── common/     # Platform-independent utilities
│   ├── browser/    # Browser-specific utilities
│   └── node/       # Node.js utilities
│
├── editor/         # ★ GOLD - Monaco editor (extractable as standalone)
│   ├── common/     # Core editor logic
│   ├── browser/    # Editor UI
│   ├── contrib/    # Editor features (find, folding, etc.)
│   └── standalone/ # Standalone Monaco build
│
├── platform/       # Platform services (97 services!)
│   ├── files/      # ★ File system abstraction
│   ├── search/     # ★ Code search
│   ├── configuration/  # Settings
│   ├── log/        # Logging
│   └── ...         # Many more services
│
├── workbench/      # Full VS Code IDE
│   ├── services/   # ★ IDE services (search, symbols)
│   ├── contrib/    # Features (terminal, debug, git)
│   └── api/        # Extension API
│
├── code/           # Electron integration
│   ├── electron-main/
│   └── electron-browser/
│
└── server/         # VS Code Server (remote)
```

## Key Files to Study

| Purpose | File |
|---------|------|
| Symbol types | `src/vs/editor/common/languages.ts` |
| Tokenization | `src/vs/editor/common/tokenizationRegistry.ts` |
| Text model | `src/vs/editor/common/model/textModel.ts` |
| Search service | `src/vs/workbench/services/search/common/search.ts` |
| Symbol search | `src/vs/workbench/services/search/common/searchService.ts` |
| File service | `src/vs/platform/files/common/files.ts` |
| URI handling | `src/vs/base/common/uri.ts` |
| Event emitter | `src/vs/base/common/event.ts` |

## Extraction Priority

### Phase 1: Base Utilities (Standalone)
- `src/vs/base/common/` - Can be extracted with zero deps
- Event system, URI handling, async utilities, data structures

### Phase 2: Editor Core
- Monaco editor - Already has standalone build
- Tokenization, syntax highlighting

### Phase 3: Search & Symbols
- File search (ripgrep integration)
- Symbol indexing
- Language services

### Phase 4: Platform Services
- Configuration management
- File service abstraction
- Logging

## Drydock Use Cases

### 1. Enhanced Code Analysis
Use VS Code's tokenization to understand code structure:
```
Drydock/Tools/analyzers/vscode_tokenizer.py
  → Uses Monaco tokenization to parse any language
  → Extracts symbols, classes, functions
  → Maps dependencies at code level
```

### 2. Fast Codebase Search
Use ripgrep integration for blazing search:
```
Drydock/Tools/analyzers/vscode_search.py
  → Wrapper around VS Code's search
  → Symbol-aware search
  → Regex with context
```

### 3. Symbol Mapping
Use language services for code comprehension:
```
Drydock/Tools/analyzers/symbol_mapper.py
  → Extract all symbols from codebase
  → Build call graphs
  → Map dependencies
```

## Build Instructions

```bash
# VS Code build
cd Ship_Yard/_intake/vscode
yarn install
yarn compile
```

## Related Analysis

- [architecture.md](architecture.md) - Detailed architecture
- [components/base.md](components/base.md) - Base utilities analysis
- [components/editor.md](components/editor.md) - Monaco editor analysis
- [components/search.md](components/search.md) - Search services analysis

---

*Analysis by: Drydock*
*Last Updated: 2025-01-29*
