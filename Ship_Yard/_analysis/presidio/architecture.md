# Presidio - Architecture Analysis

## High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           PRESIDIO SYSTEM                                   │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                         API LAYER (Flask)                           │   │
│  │  presidio-analyzer/app.py    presidio-anonymizer/app.py            │   │
│  │    POST /analyze               POST /anonymize                     │   │
│  │    GET /recognizers             POST /deanonymize                   │   │
│  │    GET /supported_entities      GET /anonymizers                    │   │
│  │    GET /health                  GET /health                         │   │
│  │                                                                     │   │
│  │  presidio-image-redactor/app.py                                    │   │
│  │    POST /redact                                                     │   │
│  │    GET /health                                                      │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                           │                    │                            │
│                           ▼                    ▼                            │
│  ┌──────────────────────────────┐  ┌───────────────────────────────┐      │
│  │       ANALYZER ENGINE        │  │      ANONYMIZER ENGINE        │      │
│  │  analyzer_engine.py          │  │  anonymizer_engine.py         │      │
│  │  - Orchestrates detection    │  │  - Orchestrates redaction     │      │
│  │  - Coordinates recognizers   │  │  - Conflict resolution        │      │
│  │  - Context enhancement       │  │  - Entity merging             │      │
│  │  - Score filtering           │  │  - Operator dispatch          │      │
│  └──────────┬───────────────────┘  └───────────┬───────────────────┘      │
│             │                                   │                          │
│             ▼                                   ▼                          │
│  ┌──────────────────────────────┐  ┌───────────────────────────────┐      │
│  │     RECOGNIZER REGISTRY      │  │     OPERATORS FACTORY         │      │
│  │  recognizer_registry.py      │  │  operators_factory.py         │      │
│  │  - Holds all recognizers     │  │  - Holds all operators        │      │
│  │  - Language filtering        │  │  - Creates operator instances │      │
│  │  - Entity filtering          │  │  - Dynamic registration       │      │
│  │  - YAML/dict loading         │  │                               │      │
│  └──────────┬───────────────────┘  └───────────┬───────────────────┘      │
│             │                                   │                          │
│             ▼                                   ▼                          │
│  ┌──────────────────────────────┐  ┌───────────────────────────────┐      │
│  │       RECOGNIZERS (50+)      │  │       OPERATORS (10+)         │      │
│  │  ┌────────┐ ┌────────┐      │  │  ┌────────┐ ┌────────┐       │      │
│  │  │Pattern │ │  NLP   │      │  │  │Replace │ │ Redact │       │      │
│  │  │(regex) │ │(spaCy) │      │  │  │        │ │        │       │      │
│  │  └────────┘ └────────┘      │  │  └────────┘ └────────┘       │      │
│  │  ┌────────┐ ┌────────┐      │  │  ┌────────┐ ┌────────┐       │      │
│  │  │  LLM   │ │GLiNER  │      │  │  │  Mask  │ │  Hash  │       │      │
│  │  │(OpenAI)│ │ (NER)  │      │  │  │        │ │        │       │      │
│  │  └────────┘ └────────┘      │  │  └────────┘ └────────┘       │      │
│  │  Each: EntityRecognizer      │  │  ┌────────┐ ┌────────┐       │      │
│  └──────────────────────────────┘  │  │Encrypt │ │Custom  │       │      │
│             │                      │  │        │ │(lambda)│       │      │
│             ▼                      │  └────────┘ └────────┘       │      │
│  ┌──────────────────────────────┐  │  Each: Operator               │      │
│  │        NLP ENGINES           │  └───────────────────────────────┘      │
│  │  ┌────────┐ ┌────────┐      │                                         │
│  │  │ spaCy  │ │Stanza  │      │                                         │
│  │  └────────┘ └────────┘      │                                         │
│  │  ┌──────────────┐           │                                         │
│  │  │ Transformers │           │                                         │
│  │  └──────────────┘           │                                         │
│  │  Each: NlpEngine (ABC)      │                                         │
│  └──────────────────────────────┘                                         │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

## Directory Structure Map

```
presidio/
├── presidio-analyzer/                    # PII detection engine
│   ├── presidio_analyzer/
│   │   ├── analyzer_engine.py            # ★ Main orchestrator (427 lines)
│   │   ├── entity_recognizer.py          # ★ Abstract recognizer base
│   │   ├── local_recognizer.py           # Intermediate ABC (no remote calls)
│   │   ├── pattern_recognizer.py         # ★ Regex-based recognizer
│   │   ├── pattern.py                    # Pattern data class
│   │   ├── lm_recognizer.py             # Language model recognizer base
│   │   ├── recognizer_result.py          # Detection result data class
│   │   ├── analysis_explanation.py       # Why-was-this-detected trace
│   │   ├── app_tracer.py                # Request tracing
│   │   ├── batch_analyzer_engine.py      # Batch text processing
│   │   │
│   │   ├── recognizer_registry/          # ★ Plugin registry system
│   │   │   ├── recognizer_registry.py    #   Registry class (338 lines)
│   │   │   ├── recognizer_registry_provider.py  # Factory
│   │   │   └── recognizers_loader_utils.py      # Config/YAML loading
│   │   │
│   │   ├── nlp_engine/                   # ★ NLP abstraction layer
│   │   │   ├── nlp_engine.py             #   Abstract base (66 lines)
│   │   │   ├── spacy_nlp_engine.py       #   spaCy implementation
│   │   │   ├── stanza_nlp_engine.py      #   Stanza implementation
│   │   │   ├── transformers_nlp_engine.py #  Transformers implementation
│   │   │   ├── nlp_artifacts.py          #   NLP output container
│   │   │   └── nlp_engine_provider.py    #   Engine factory
│   │   │
│   │   ├── predefined_recognizers/       # 50+ built-in recognizers
│   │   │   ├── generic/                  #   Cross-language (email, phone, etc.)
│   │   │   ├── country_specific/         #   US, UK, India, Spain, etc.
│   │   │   ├── nlp_engine_recognizers/   #   NER-based (spaCy, Stanza, etc.)
│   │   │   ├── ner/                      #   GLiNER recognizer
│   │   │   └── third_party/             #   Azure AI, OpenAI, AHDS
│   │   │
│   │   ├── context_aware_enhancers/      # Score boosting from context
│   │   │   ├── context_aware_enhancer.py #   Abstract base
│   │   │   └── lemma_context_aware_enhancer.py  # Default implementation
│   │   │
│   │   ├── chunkers/                     # Text chunking for large inputs
│   │   ├── llm_utils/                    # LLM integration utilities
│   │   └── conf/                         # YAML config files
│   │
│   ├── app.py                            # Flask REST API
│   ├── pyproject.toml                    # Package config
│   └── tests/                            # Unit tests
│
├── presidio-anonymizer/                  # PII redaction engine
│   ├── presidio_anonymizer/
│   │   ├── anonymizer_engine.py          # ★ Main orchestrator (267 lines)
│   │   ├── deanonymize_engine.py         # Reversible de-anonymization
│   │   │
│   │   ├── core/                         # Engine infrastructure
│   │   │   ├── engine_base.py            # ★ Abstract base (113 lines)
│   │   │   └── text_replace_builder.py   # Text manipulation utility
│   │   │
│   │   ├── operators/                    # ★ Anonymization strategies
│   │   │   ├── operator.py              #   Abstract Operator + OperatorType
│   │   │   ├── operators_factory.py     #   Factory/registry for operators
│   │   │   ├── replace.py              #   Replace with value
│   │   │   ├── redact.py               #   Complete removal
│   │   │   ├── mask.py                 #   Character masking
│   │   │   ├── hash.py                 #   SHA256/512 hashing
│   │   │   ├── encrypt.py              #   AES encryption
│   │   │   ├── decrypt.py              #   AES decryption
│   │   │   ├── custom.py               #   Lambda function
│   │   │   ├── keep.py                 #   No-op passthrough
│   │   │   └── ahds_surrogate.py       #   Azure Health surrogate
│   │   │
│   │   ├── entities/                     # Data models
│   │   │   ├── recognizer_result.py
│   │   │   ├── operator_config.py
│   │   │   ├── conflict_resolution_strategy.py
│   │   │   └── engine/result/           # Result containers
│   │   │
│   │   └── services/                     # Helpers
│   │
│   ├── app.py                            # Flask REST API
│   └── tests/
│
├── presidio-image-redactor/              # Image PII redaction
│   ├── presidio_image_redactor/
│   │   ├── image_redactor_engine.py      # Standard images
│   │   ├── dicom_image_redactor_engine.py # Medical DICOM
│   │   ├── image_analyzer_engine.py      # Text extraction + analysis
│   │   ├── tesseract_ocr.py             # Tesseract OCR adapter
│   │   ├── document_intelligence_ocr.py  # Azure OCR adapter
│   │   └── bbox.py                       # Bounding box math
│   ├── app.py
│   └── tests/
│
├── presidio-cli/                         # Command-line interface
│   └── presidio_cli/
│       ├── cli.py                        # Argument parsing
│       ├── analyzer.py                   # Batch analysis logic
│       └── config.py                     # Configuration
│
├── presidio-structured/                  # Structured data processing
│   └── presidio_structured/
│       ├── structured_engine.py          # DataFrame/JSON engine
│       ├── analysis_builder.py           # Analysis generation
│       └── data/                         # Data processors
│
├── docs/                                 # MkDocs documentation
├── e2e-tests/                            # End-to-end tests
├── docker-compose.yml                    # Service orchestration
└── pyproject.toml                        # Root project config
```

## Design Patterns

### 1. Strategy Pattern (Recognizers, Operators, NLP Engines)

The entire system is built on swappable strategies:

```python
# Abstract interface
class EntityRecognizer(ABC):
    def analyze(self, text, entities, nlp_artifacts) -> List[RecognizerResult]: ...

# Concrete strategies
class PatternRecognizer(EntityRecognizer):    # regex-based
class SpacyRecognizer(EntityRecognizer):      # NER-based
class LMRecognizer(EntityRecognizer):         # LLM-based
class CreditCardRecognizer(PatternRecognizer): # domain-specific
```

**Drydock Value**: Extractable pattern for any pluggable detection/transformation system.

### 2. Registry Pattern (RecognizerRegistry)

Central registry holds, filters, and manages all recognizer instances:

```python
class RecognizerRegistry:
    def __init__(self, recognizers=None): ...
    def add_recognizer(self, recognizer): ...
    def remove_recognizer(self, name): ...
    def get_recognizers(self, language, entities): ...
    def load_predefined_recognizers(self): ...
    def add_recognizers_from_yaml(self, path): ...
    def add_pattern_recognizer_from_dict(self, d): ...
```

**Drydock Value**: **HIGH** - Directly reusable as a generic component registry.

### 3. Factory/Provider Pattern

Factories create configured instances from config files:

```python
class NlpEngineProvider:
    def create_engine(self) -> NlpEngine: ...

class RecognizerRegistryProvider:
    def create_recognizer_registry(self) -> RecognizerRegistry: ...
```

**Drydock Value**: Decouple construction from use. Clean for plugin systems.

### 4. Template Method (PatternRecognizer)

Base class defines the algorithm skeleton; subclasses override hooks:

```python
class PatternRecognizer:
    def analyze(self, text):           # template method
        results = self.__analyze_patterns(text)  # fixed algorithm
        return results

    def validate_result(self, text):    # hook - override in subclass
        return None                     # e.g., Luhn check for credit cards

    def invalidate_result(self, text):  # hook - override in subclass
        return None                     # e.g., reject all-same-digit SSN
```

**Drydock Value**: Reusable for any detection system with validation hooks.

### 5. Pipeline Pattern (End-to-End Flow)

```
Text
  ↓
NlpEngine.process_text()          → NlpArtifacts (tokens, entities, lemmas)
  ↓
RecognizerRegistry.get_recognizers() → filtered recognizer list
  ↓
[recognizer.analyze() for each]   → raw RecognizerResults
  ↓
ContextAwareEnhancer.enhance()    → boosted scores
  ↓
remove_duplicates()               → deduplicated results
  ↓
score_threshold filter            → final RecognizerResults
  ↓
AnonymizerEngine.anonymize()      → EngineResult (anonymized text)
```

### 6. Explain-Everything Pattern

Every detection carries a full audit trail:

```python
class AnalysisExplanation:
    recognizer: str          # which recognizer found it
    original_score: float    # initial confidence
    pattern_name: str        # which pattern matched
    pattern: str             # the actual regex
    validation_result: float # checksum result
    textual_explanation: str # human-readable reason
```

**Drydock Value**: Audit trail pattern for any decision system.

## Data Flow

### Detection Phase (Analyzer)

```
Input Text ("My SSN is 123-45-6789")
        │
        ▼
┌──────────────────┐
│  NLP Engine      │  ← spaCy/Stanza/Transformers
│  process_text()  │  → NlpArtifacts (tokens, NER entities, lemmas)
└──────────────────┘
        │
        ▼
┌──────────────────┐
│  Registry        │  ← get_recognizers(language="en", entities=None)
│  Filter          │  → [SSNRecognizer, NameRecognizer, EmailRecognizer, ...]
└──────────────────┘
        │
        ▼
┌──────────────────┐
│  Each Recognizer │  ← analyze(text, entities, nlp_artifacts)
│  .analyze()      │  → RecognizerResult(entity_type="US_SSN", start=10, end=21, score=0.85)
└──────────────────┘
        │
        ▼
┌──────────────────┐
│  Context Enhance │  ← "SSN" word nearby boosts score to 0.95
│  Score Boost     │
└──────────────────┘
        │
        ▼
┌──────────────────┐
│  Dedup + Filter  │  ← Remove overlaps, apply threshold
└──────────────────┘
        │
        ▼
   List[RecognizerResult]
```

### Anonymization Phase

```
Text + List[RecognizerResult]
        │
        ▼
┌──────────────────┐
│  Conflict        │  ← Merge overlapping entities of same type
│  Resolution      │  ← Remove conflicts (keep higher score)
└──────────────────┘
        │
        ▼
┌──────────────────┐
│  Whitespace      │  ← Merge adjacent same-type entities
│  Merge           │     separated only by spaces
└──────────────────┘
        │
        ▼
┌──────────────────┐
│  Operator        │  ← Get operator config per entity type
│  Dispatch        │  ← Fall back to DEFAULT operator
└──────────────────┘
        │
        ▼
┌──────────────────┐
│  TextReplace     │  ← Build output text (process right-to-left
│  Builder         │     to preserve character offsets)
└──────────────────┘
        │
        ▼
   EngineResult (text + items)
```

## Configuration Flow

```
Constructor args (highest priority)
        │
        ▼
  YAML config files (conf/)
        │
        ▼
  Provider defaults (lowest priority)
```

Key configuration points:
- `NlpEngineProvider` reads NLP config for model selection
- `RecognizerRegistryProvider` reads recognizer lists
- `RecognizerRegistry.add_recognizers_from_yaml()` for custom recognizers
- `OperatorConfig` dict per entity type for anonymization behavior

## Inheritance Hierarchy

```
EntityRecognizer (ABC)
├── LocalRecognizer (ABC - no remote calls)
│   ├── PatternRecognizer (regex + deny-list)
│   │   ├── CreditCardRecognizer
│   │   ├── EmailRecognizer
│   │   ├── PhoneRecognizer
│   │   ├── UsSsnRecognizer
│   │   ├── IbanRecognizer
│   │   └── ... (30+ country/generic recognizers)
│   ├── SpacyRecognizer (spaCy NER)
│   ├── StanzaRecognizer (Stanza NER)
│   ├── TransformersRecognizer (HuggingFace NER)
│   └── GLiNERRecognizer (Generalist NER)
└── LMRecognizer (LLM-based, abstract)
    ├── AzureOpenAILangExtractRecognizer
    └── OllamaLangExtractRecognizer

EngineBase (ABC)
├── AnonymizerEngine
└── DeanonymizeEngine

NlpEngine (ABC)
├── SpacyNlpEngine
├── StanzaNlpEngine
└── TransformersNlpEngine

Operator (ABC)
├── Replace
├── Redact
├── Mask
├── Hash
├── Encrypt
├── Decrypt
├── Custom
├── Keep
└── AHDSSurrogate
```

## Key Interfaces for Extraction

| Interface | Location | Purpose | Extract? |
|-----------|----------|---------|----------|
| `EntityRecognizer` | `entity_recognizer.py` | Recognizer abstraction | **YES** |
| `RecognizerRegistry` | `recognizer_registry/` | Plugin registry | **YES** |
| `NlpEngine` | `nlp_engine/nlp_engine.py` | NLP backend abstraction | **YES** |
| `Operator` | `operators/operator.py` | Transformation abstraction | **YES** |
| `PatternRecognizer` | `pattern_recognizer.py` | Regex detection with hooks | **YES** |
| `AnalyzerEngine` | `analyzer_engine.py` | Detection orchestration | REFERENCE |
| `AnonymizerEngine` | `anonymizer_engine.py` | Anonymization orchestration | REFERENCE |
| `ContextAwareEnhancer` | `context_aware_enhancers/` | Score boosting | MAYBE |

## Extraction Boundaries

### Clean Extraction (Minimal Dependencies)

- `RecognizerRegistry` - Self-contained, only needs `EntityRecognizer` interface
- `Operator` ABC + factory - Self-contained strategy pattern
- `PatternRecognizer` - Only needs `regex` package + base classes
- `NlpEngine` ABC - Pure interface, no dependencies

### Requires Adaptation

- `AnalyzerEngine` - Tightly couples registry, NLP engine, and enhancers
- Country-specific recognizers - Each carries its own regex/validation logic
- `ImageRedactorEngine` - Depends on Pillow, Tesseract, and analyzer

### Reference Only

- `ContextAwareEnhancer` - Interesting pattern but tightly coupled to NLP artifacts
- Flask API layer - Standard Flask, nothing novel to extract

---

*Analysis by: Drydock*
*Last Updated: 2026-01-29*
