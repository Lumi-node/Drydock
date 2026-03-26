# Presidio - Project Overview

## Source

| Field | Value |
|-------|-------|
| Origin | Microsoft |
| Repository | https://github.com/microsoft/presidio |
| Local Path | `Ship_Yard/_intake/presidio/` |
| License | MIT |
| Primary Language | Python |
| Version | 2.2.360 (analyzer) |
| Intake Date | 2026-01-29 |

## What Is It?

Presidio (Latin: *praesidium* = protection, garrison) is a **context-aware, pluggable PII de-identification SDK**. It detects Personally Identifiable Information in text and images, then anonymizes it through configurable operators (replace, redact, mask, hash, encrypt, etc.).

Key capabilities:
1. **Detects** 50+ entity types (credit cards, SSN, names, emails, phones, etc.) using regex, NLP, and LLMs
2. **Anonymizes** detected entities using pluggable operators
3. **Redacts** PII from images and DICOM medical files via OCR
4. **Processes** structured data (DataFrames, JSON) for tabular PII removal
5. **Explains** every detection decision for auditability

## Why It's In Drydock

### For Extraction (Parts)

| Component | Value | Extraction Priority |
|-----------|-------|---------------------|
| Recognizer Registry | Pluggable component registry with YAML/dict loading | **HIGH** |
| Entity Recognizer Hierarchy | Abstract base + Pattern + NLP inheritance chain | **HIGH** |
| Operator System | Strategy pattern for text transformations | **HIGH** |
| Pattern Recognizer | Regex-based detection with validation hooks | MEDIUM |
| Context Aware Enhancer | Confidence boosting from surrounding words | MEDIUM |
| NLP Engine Abstraction | Pluggable NLP backends (spaCy/Stanza/Transformers) | MEDIUM |
| Conflict Resolution | Overlapping entity merging and deduplication | LOW |
| Flask API Layer | REST service pattern with health checks | LOW |

### For Study (Patterns)

| Pattern | Where It Appears | Reuse Value |
|---------|-----------------|-------------|
| Registry + Provider | `RecognizerRegistry` + `RecognizerRegistryProvider` | Generalizable to any plugin system |
| Strategy/Pluggable backends | `NlpEngine` ABC with 3 implementations | Generalizable to any swappable subsystem |
| Operator factory | `OperatorsFactory` with dynamic registration | Generalizable to any transformation pipeline |
| Context enhancement | `ContextAwareEnhancer` boosts scores from context | Novel approach to confidence scoring |
| Explain-everything | `AnalysisExplanation` tracks why each entity was flagged | Audit trail pattern |

## Key Characteristics

### Strengths

- **Modular**: Each component (analyzer, anonymizer, image-redactor) is a standalone pip package
- **Extensible**: Custom recognizers via Python class, YAML, or dict
- **Multi-NLP**: Swap between spaCy, Stanza, or Transformers with one config change
- **Multi-language**: Built-in support for English + country-specific recognizers
- **Auditable**: Every detection carries an `AnalysisExplanation` showing why
- **Production-ready**: Docker, Kubernetes, Flask APIs, PySpark support

### Considerations

- **Python-only**: No cross-language SDK (C#, Go, etc.)
- **NLP model size**: spaCy/Stanza models are 100MB+ downloads
- **No built-in persistence**: Results are in-memory, no database layer
- **Regex-heavy**: Many recognizers rely on regex patterns which can be fragile

## Project Stats

```
Modules:         5 (analyzer, anonymizer, image-redactor, cli, structured)
Recognizers:     50+ predefined
Operators:       10+ (replace, redact, mask, hash, encrypt, decrypt, custom, keep, AHDS)
NLP Engines:     3 (spaCy, Stanza, Transformers)
Languages:       Python 3.10 - 3.13
Core Engine LoC: ~1,300 (analyzer_engine + anonymizer_engine + registry)
```

## Related Analysis Documents

- [architecture.md](architecture.md) - Layered architecture breakdown
- [component-map.md](component-map.md) - Component inventory and dependency graph
- [components/analyzer-engine.md](components/analyzer-engine.md) - Analyzer orchestrator deep dive
- [components/recognizer-registry.md](components/recognizer-registry.md) - Registry pattern deep dive
- [components/anonymizer-engine.md](components/anonymizer-engine.md) - Anonymizer orchestrator
- [components/pattern-system.md](components/pattern-system.md) - Regex/pattern recognition
- [components/nlp-engines.md](components/nlp-engines.md) - NLP engine abstraction
- [components/operator-system.md](components/operator-system.md) - Anonymization operators

## Extraction Plan

See `_extraction/presidio/` for extracted components.

---

*Analysis by: Drydock*
*Last Updated: 2026-01-29*
