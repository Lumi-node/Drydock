# Component Deep Dive: AnalyzerEngine

## Source

| Attribute | Value |
|-----------|-------|
| **Project** | Presidio |
| **Component** | AnalyzerEngine |
| **Location** | `presidio-analyzer/presidio_analyzer/analyzer_engine.py` |
| **Lines** | 427 |
| **Extraction** | REFERENCE (study, don't extract directly) |

## Purpose

`AnalyzerEngine` is the **top-level orchestrator** for PII detection. It coordinates the NLP engine, recognizer registry, and context enhancer into a single `analyze()` call that takes text and returns detected entities.

## Class Signature

```python
class AnalyzerEngine:
    def __init__(
        self,
        registry: RecognizerRegistry = None,           # plugin registry
        nlp_engine: NlpEngine = None,                   # NLP backend
        app_tracer: AppTracer = None,                   # request tracing
        log_decision_process: bool = False,             # debug logging
        default_score_threshold: float = 0,             # min confidence
        supported_languages: List[str] = None,          # ["en"] default
        context_aware_enhancer: ContextAwareEnhancer = None,  # score booster
    )
```

## Key Methods

### `analyze()` - Main Entry Point

```python
def analyze(
    self,
    text: str,
    language: str,
    entities: Optional[List[str]] = None,       # filter to specific types
    score_threshold: Optional[float] = None,    # override default threshold
    return_decision_process: bool = False,      # include explanation
    ad_hoc_recognizers: List[EntityRecognizer] = None,  # one-time recognizers
    context: Optional[List[str]] = None,        # boost words
    allow_list: Optional[List[str]] = None,     # whitelist
    allow_list_match: str = "exact",            # or "regex"
    nlp_artifacts: Optional[NlpArtifacts] = None,  # precomputed NLP
) -> List[RecognizerResult]
```

**Algorithm:**
1. Get recognizers from registry (filtered by language + entities)
2. Run NLP pipeline on text (or use precomputed artifacts)
3. For each recognizer: lazy-load if needed, then call `analyze()`
4. Enhance scores using context (both recognizer-level and global)
5. Remove duplicates (same span + type, keep highest score)
6. Filter by score threshold
7. Apply allow-list exclusions
8. Optionally strip decision process from results

### `get_recognizers()` - List Available Recognizers

```python
def get_recognizers(self, language: str = None) -> List[EntityRecognizer]
```

### `get_supported_entities()` - List Detectable Entity Types

```python
def get_supported_entities(self, language: str = None) -> List[str]
```

## Architecture Decisions

### Lazy Loading
Recognizers are loaded on first use (`recognizer.is_loaded` check), not at registry time. This keeps startup fast when many recognizers are registered but few are needed.

### Context Enhancement (Two Levels)
1. **Recognizer-level**: Each recognizer can override `enhance_using_context()` for entity-specific logic
2. **Global-level**: `ContextAwareEnhancer` applies cross-recognizer context boosting using lemmatized tokens

### Allow-List Support
Supports both exact match and regex-based whitelisting to exclude known safe values from results.

### Ad-Hoc Recognizers
Temporary recognizers can be passed per-request without modifying the registry. Useful for user-specific patterns.

## Dependencies

| Dependency | Type | Purpose |
|------------|------|---------|
| `RecognizerRegistry` | Internal | Recognizer storage and filtering |
| `NlpEngine` | Internal | Text preprocessing |
| `NlpEngineProvider` | Internal | Default NLP engine creation |
| `RecognizerRegistryProvider` | Internal | Default registry creation |
| `ContextAwareEnhancer` | Internal | Score boosting |
| `AppTracer` | Internal | Request tracing |
| `regex` | External | Allow-list regex matching |

## Drydock Value

**Study only** - The orchestration logic itself is too tightly coupled to Presidio's specific data types to extract generically. However, the *pattern* it implements is valuable:

- **Lazy plugin loading** in a registry-based system
- **Two-level enhancement** (plugin-level + global-level post-processing)
- **Per-request plugin injection** (ad-hoc recognizers)
- **Decision audit trail** that can be toggled on/off

---

*Analysis by: Drydock*
*Last Updated: 2026-01-29*
