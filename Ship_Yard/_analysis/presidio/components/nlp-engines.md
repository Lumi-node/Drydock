# Component Deep Dive: NLP Engine Abstraction

## Source

| Attribute | Value |
|-----------|-------|
| **Project** | Presidio |
| **Component** | NlpEngine ABC + implementations |
| **Location** | `presidio-analyzer/presidio_analyzer/nlp_engine/` |
| **Files** | 7 (`nlp_engine.py`, `spacy_nlp_engine.py`, `stanza_nlp_engine.py`, `transformers_nlp_engine.py`, `nlp_artifacts.py`, `nlp_engine_provider.py`, `__init__.py`) |
| **Core Lines** | 66 (ABC) |
| **Extraction** | **YES** (interface) / Study (implementations) |

## Purpose

The NLP engine abstraction lets Presidio swap between **spaCy**, **Stanza**, and **HuggingFace Transformers** with zero changes to the detection pipeline. Each engine implements the same interface, producing identical `NlpArtifacts` output.

## Interface (66 lines)

```python
class NlpEngine(ABC):
    """Abstraction layer over the NLP module."""

    @abstractmethod
    def load(self) -> None:
        """Load the NLP model."""

    @abstractmethod
    def is_loaded(self) -> bool:
        """Return True if the model is already loaded."""

    @abstractmethod
    def process_text(self, text: str, language: str) -> NlpArtifacts:
        """Execute the NLP pipeline on the given text and language."""

    @abstractmethod
    def process_batch(
        self, texts: Iterable[str], language: str,
        batch_size: int = 1, n_process: int = 1,
    ) -> Iterator[Tuple[str, NlpArtifacts]]:
        """Execute the NLP pipeline on a batch of texts."""

    @abstractmethod
    def is_stopword(self, word: str, language: str) -> bool: ...

    @abstractmethod
    def is_punct(self, word: str, language: str) -> bool: ...

    @abstractmethod
    def get_supported_entities(self) -> List[str]: ...

    @abstractmethod
    def get_supported_languages(self) -> List[str]: ...
```

## NlpArtifacts (Output Container)

```python
class NlpArtifacts:
    entities: List          # NER entities found by the NLP model
    tokens: List            # tokenized words
    lemmas: List[str]       # lemmatized tokens
    tokens_indices: List    # character offsets
    language: str           # detected/provided language
```

All three engines produce `NlpArtifacts` in the same format, so the rest of the system is engine-agnostic.

## Implementations

### SpacyNlpEngine (Default)

```
External dep: spacy (>=3.4.4) + language model (e.g., en_core_web_lg)
Speed:        Fast
Accuracy:     Good
Model size:   ~500MB (lg models)
```

### StanzaNlpEngine

```
External dep: stanza (>=1.10.1)
Speed:        Slower (neural models)
Accuracy:     Higher (academic NLP)
Model size:   ~300MB
```

### TransformersNlpEngine

```
External dep: transformers, spacy_huggingface_pipelines
Speed:        Variable (GPU helps)
Accuracy:     Highest (BERT/RoBERTa-based)
Model size:   ~500MB+
```

## Provider Pattern

```python
class NlpEngineProvider:
    """Factory that creates NLP engines from configuration."""

    def __init__(self, conf_file: str = None, nlp_configuration: Dict = None): ...

    def create_engine(self) -> NlpEngine:
        # Reads config to determine which engine class to instantiate
        # Loads appropriate model
        ...
```

Configuration example (YAML):
```yaml
nlp_engine_name: spacy
models:
  - lang_code: en
    model_name: en_core_web_lg
```

## Architecture Diagram

```
         NlpEngine (ABC)
        ╱      │       ╲
       ╱       │        ╲
      ▼        ▼         ▼
  SpacyNlp  StanzaNlp  TransformersNlp
  Engine     Engine      Engine
      │        │         │
      └────────┼─────────┘
               │
               ▼
         NlpArtifacts
      (unified output)
               │
               ▼
     AnalyzerEngine.analyze()
         (consumer)
```

## Drydock Value

**Interface: YES** - The `NlpEngine` ABC is a textbook example of the Strategy pattern for swappable backends:

- Clean 66-line interface with 8 abstract methods
- Unified output type (`NlpArtifacts`) decouples consumers from implementations
- Provider factory handles construction from config
- All implementations are opt-in via pip extras

**Generalizable to**: Any system that needs pluggable processing backends (e.g., OCR engines, ML model servers, data parsers).

**Implementations: Study** - Each implementation wraps a complex NLP library. The wrapping approach (normalize to common output) is more valuable than the specific code.

---

*Analysis by: Drydock*
*Last Updated: 2026-01-29*
