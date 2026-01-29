# Vision: DynaKernel

## What We're Building

DynaKernel is a next-generation AI orchestration framework that combines:

- **Semantic Kernel's elegance**: Plugin architecture, provider abstraction, filter middleware
- **DynaBots' power**: DAG-based execution, wave parallelism, dynamic workflows

The result: A provider-agnostic, DAG-first, ultimately parallel framework for building intelligent AI applications.

## Why

### The Problem

**Semantic Kernel** offers beautiful abstractions but:
- Sequential execution by default
- No built-in parallelism
- Basic state management
- Planners feel bolted-on

**DynaBots** offers powerful orchestration but:
- Locked to Azure OpenAI
- Custom architecture (not pluggable)
- Enterprise-specific (Teams-focused)
- No plugin ecosystem

### The Solution

Merge the best of both worlds:

| Feature | Source | Benefit |
|---------|--------|---------|
| Plugin architecture | SK | Extensibility, ecosystem |
| Provider abstraction | SK | Model agnostic |
| Filter middleware | SK | Cross-cutting concerns |
| Prompt templates | SK | Reusable prompts |
| DAG execution | DynaBots | Complex workflows |
| Wave parallelism | DynaBots | 3-5x faster |
| Conditional execution | DynaBots | Smart skipping |
| Context optimization | DynaBots | Token efficiency |
| State persistence | DynaBots | Enterprise ready |

## Principles

1. **DAG-First Execution**
   - Every workflow is a DAG, even single-node ones
   - Parallelism is the default, not an afterthought

2. **Provider Agnostic**
   - Swap providers without code changes
   - Support local models (Ollama) to cloud (OpenAI, Anthropic)

3. **Plugin Extensibility**
   - Functions group into plugins
   - Plugins register with kernel
   - DAG nodes reference plugin functions

4. **Minimal Context, Maximum Efficiency**
   - Pass only what each node needs
   - Compress/summarize large results
   - Predictive prefetching

5. **Enterprise Ready**
   - Execution history
   - Audit logging
   - Checkpointing and recovery

6. **No Fat Files**
   - Each module focused (<300 lines)
   - Clear separation of concerns
   - Easy to understand, test, extend

## Success Criteria

- [ ] Can run a DAG with 10 parallel nodes successfully
- [ ] Can swap between OpenAI and Ollama with config change only
- [ ] Can register custom plugins without modifying core
- [ ] Can filter at function, node, wave, and DAG levels
- [ ] Can checkpoint and resume a failed workflow
- [ ] Execution history queryable via API
- [ ] 60%+ token reduction vs naive context passing
- [ ] Comprehensive test coverage (>80%)

## Non-Goals

- **UI Framework**: DynaKernel is backend only
- **Vector Stores**: Future phase (use SK's if needed)
- **Multi-language**: Python first, others later
- **.NET Parity**: Not maintaining .NET version
- **Backwards Compatibility**: Fresh start, clean APIs

## Architecture Preview

```
┌─────────────────────────────────────────────────────────────────┐
│                         DynaKernel                              │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │                     CORE LAYER                           │   │
│  │  Kernel │ Plugins │ Functions │ Filters │ Templates     │   │
│  └─────────────────────────────────────────────────────────┘   │
│                              │                                  │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │                   PROVIDER LAYER                         │   │
│  │  OpenAI │ Anthropic │ Google │ Ollama │ Selector        │   │
│  └─────────────────────────────────────────────────────────┘   │
│                              │                                  │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │                 ORCHESTRATION LAYER                      │   │
│  │  DAG │ Nodes │ Waves │ Executor │ Router │ Decomposer   │   │
│  └─────────────────────────────────────────────────────────┘   │
│                              │                                  │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │                     STATE LAYER                          │   │
│  │  Workflow │ Context │ Results │ History │ Checkpoints   │   │
│  └─────────────────────────────────────────────────────────┘   │
│                              │                                  │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │                    ADAPTER LAYER                         │   │
│  │  Teams │ Slack │ API │ CLI │ Database │ Logging         │   │
│  └─────────────────────────────────────────────────────────┘   │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

## Roadmap

### Phase 1: Core Extraction
Extract and adapt core abstractions from Semantic Kernel.

### Phase 2: DAG Integration
Port DynaBots orchestration engine, integrate with plugins.

### Phase 3: State Layer
Port and enhance state management from DynaBots.

### Phase 4: Provider Ecosystem
Adapt SK connectors for DynaKernel.

### Phase 5: Adapters & Polish
Build adapters, documentation, examples.

---

*Created: 2025-01-29*
*Authors: Lumi Team*
