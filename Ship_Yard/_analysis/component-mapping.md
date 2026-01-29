# Component Mapping: Semantic Kernel ↔ DynaBots → DynaKernel

This document maps components between source projects and defines the target architecture.

## Legend

| Symbol | Meaning |
|--------|---------|
| ✅ | Extract from source |
| 🔄 | Adapt/modify from source |
| 🆕 | Build new |
| ❌ | Do not include |
| 🔀 | Merge from both |

---

## Core Layer

| DynaKernel Component | Semantic Kernel Source | DynaBots Source | Action |
|---------------------|------------------------|-----------------|--------|
| **Kernel** | `kernel.py` | `orchestrator.py` | 🔀 SK structure + DynaBots execution |
| **Plugin** | `functions/kernel_plugin.py` | - | ✅ Extract from SK |
| **KernelFunction** | `functions/kernel_function.py` | - | 🔄 Make DAG-aware |
| **Arguments** | `functions/kernel_arguments.py` | - | ✅ Extract from SK |
| **Filters** | `filters/` | - | 🔄 Add DAG-level filters |

## Provider Layer

| DynaKernel Component | Semantic Kernel Source | DynaBots Source | Action |
|---------------------|------------------------|-----------------|--------|
| **ProviderBase** | `services/ai_service_client_base.py` | - | ✅ Extract from SK |
| **OpenAI** | `connectors/ai/open_ai/` | OpenAI client | 🔄 Adapt from SK |
| **Anthropic** | `connectors/ai/anthropic/` | - | ✅ Extract from SK |
| **Google** | `connectors/ai/google/` | - | ✅ Extract from SK |
| **Ollama** | `connectors/ai/ollama/` | - | ✅ Extract from SK |
| **ProviderSelector** | `services/ai_service_selector.py` | - | 🔄 Add cost/latency routing |

## Orchestration Layer

| DynaKernel Component | Semantic Kernel Source | DynaBots Source | Action |
|---------------------|------------------------|-----------------|--------|
| **DAG** | - | `domain/entities/dag.py` | ✅ Extract from DynaBots |
| **DAGNode** | - | `domain/entities/dag_node.py` | ✅ Extract from DynaBots |
| **WaveExecutor** | - | `domain/services/conditional_executor.py` | ✅ Extract from DynaBots |
| **IntentClassifier** | - | `domain/services/intent_classifier.py` | 🔄 Multi-provider |
| **TaskDecomposer** | - | `domain/services/task_decomposer.py` | 🔄 Plugin-aware |
| **DAGBuilder** | - | `domain/services/dag_builder.py` | ✅ Extract from DynaBots |

## State Layer

| DynaKernel Component | Semantic Kernel Source | DynaBots Source | Action |
|---------------------|------------------------|-----------------|--------|
| **Workflow** | - | `domain/entities/workflow.py` | ✅ Extract from DynaBots |
| **TaskResult** | - | `domain/value_objects/task_result.py` | ✅ Extract from DynaBots |
| **ContextManager** | - | `domain/services/context_manager.py` | 🔄 Enhance |
| **PatternCache** | - | `domain/services/pattern_cache.py` | ✅ Extract from DynaBots |
| **ExecutionHistory** | - | `adapters/database/execution_history_repository.py` | ✅ Extract from DynaBots |
| **CheckpointManager** | - | - | 🆕 Build new |

## Template Layer

| DynaKernel Component | Semantic Kernel Source | DynaBots Source | Action |
|---------------------|------------------------|-----------------|--------|
| **PromptTemplate** | `prompt_template/` | - | ✅ Extract from SK |
| **Handlebars** | `prompt_template/handlebars_prompt_template.py` | - | ✅ Extract from SK |
| **Jinja2** | `prompt_template/jinja2_prompt_template.py` | - | ✅ Extract from SK |

## Adapter Layer

| DynaKernel Component | Semantic Kernel Source | DynaBots Source | Action |
|---------------------|------------------------|-----------------|--------|
| **Teams** | - | `adapters/teams/` | ✅ Extract from DynaBots |
| **Database** | - | `adapters/database/` | ✅ Extract from DynaBots |
| **AuditLogger** | - | `adapters/logging/` | ✅ Extract from DynaBots |
| **API** | - | - | 🆕 Build new |
| **CLI** | - | - | 🆕 Build new |

---

## What We're NOT Including

| Component | Source | Reason |
|-----------|--------|--------|
| .NET implementation | SK | Python-only for now |
| Java implementation | SK | Python-only for now |
| Sequential Planner | SK | DAG replaces this |
| Basic Memory | SK | Our state layer is better |
| Agents framework | SK | Our orchestration is better |
| Vector stores | SK | Future phase |

---

## Extraction Priority

### Phase 1: Core Abstractions
1. `Kernel` (SK base + DynaBots execution)
2. `Plugin` + `KernelFunction` (SK)
3. `Filters` (SK, extended)
4. `ProviderBase` (SK)

### Phase 2: Orchestration
1. `DAG` + `DAGNode` (DynaBots)
2. `WaveExecutor` (DynaBots)
3. `IntentClassifier` (DynaBots, multi-provider)
4. `TaskDecomposer` (DynaBots, plugin-aware)

### Phase 3: State Management
1. `Workflow` + `TaskResult` (DynaBots)
2. `ContextManager` (DynaBots, enhanced)
3. `PatternCache` (DynaBots)
4. `CheckpointManager` (new)

### Phase 4: Providers
1. OpenAI/Azure (SK)
2. Anthropic (SK)
3. Ollama (SK)
4. Others as needed

### Phase 5: Adapters & Polish
1. Teams (DynaBots)
2. Database (DynaBots)
3. API (new)
4. CLI (new)

---

## Key Integration Challenges

### 1. Plugin ↔ DAG Node Mapping
How do plugin functions become executable DAG nodes?

**Proposed Solution:**
```python
# DAG node references plugin function
node = DAGNode(
    id="search_emails",
    plugin="EmailPlugin",
    function="search",
    parameters={"query": "{{$user_query}}"}
)
```

### 2. Multi-Level Filters
SK has 3 filter types. We need more for DAG execution.

**Proposed Solution:**
```python
class FilterLevel(Enum):
    FUNCTION = "function"      # SK: single function
    PROMPT = "prompt"          # SK: prompt rendering
    NODE = "node"              # NEW: DAG node execution
    WAVE = "wave"              # NEW: parallel wave
    DAG = "dag"                # NEW: entire DAG
    WORKFLOW = "workflow"      # NEW: request lifecycle
```

### 3. Provider Selection in DAG Context
Different nodes might need different providers.

**Proposed Solution:**
```python
node = DAGNode(
    ...
    execution_settings=PromptExecutionSettings(
        service_id="anthropic",  # Override default
        model_id="claude-3-opus"
    )
)
```

### 4. Context Isolation Between Nodes
How to pass minimal context while maintaining isolation?

**Proposed Solution:**
- Each node declares its input requirements
- ContextManager builds minimal context from declared dependencies
- Results stored in workflow state, referenced by ID

---

## Next Steps

1. [ ] Create detailed extraction plans for Phase 1 components
2. [ ] Set up DynaKernel project structure
3. [ ] Begin core abstraction extraction
4. [ ] Write integration tests for extracted components

---

*Created: 2025-01-29*
*Last Updated: 2025-01-29*
