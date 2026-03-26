# Component Deep Dive: RecognizerRegistry

## Source

| Attribute | Value |
|-----------|-------|
| **Project** | Presidio |
| **Component** | RecognizerRegistry |
| **Location** | `presidio-analyzer/presidio_analyzer/recognizer_registry/` |
| **Files** | 3 (`recognizer_registry.py`, `recognizer_registry_provider.py`, `recognizers_loader_utils.py`) |
| **Core Lines** | 338 (registry class) |
| **Extraction** | **HIGH PRIORITY** |

## Purpose

`RecognizerRegistry` is the **central plugin registry** that holds, manages, filters, and serves recognizer instances to the analyzer engine. It is the core extensibility mechanism of Presidio.

This component is the most directly reusable piece for a generic component registry system.

## Class Signature

```python
class RecognizerRegistry:
    def __init__(
        self,
        recognizers: Optional[Iterable[EntityRecognizer]] = None,
        global_regex_flags: Optional[int] = re.DOTALL | re.MULTILINE | re.IGNORECASE,
        supported_languages: Optional[List[str]] = None,  # default: ["en"]
    )
```

## Key Methods

### Registration

```python
# Add a recognizer instance
def add_recognizer(self, recognizer: EntityRecognizer) -> None

# Remove by name (optionally scoped by language)
def remove_recognizer(self, recognizer_name: str, language: str = None) -> None

# Add from a serialized dict
def add_pattern_recognizer_from_dict(self, recognizer_dict: Dict) -> None

# Add from a YAML file
def add_recognizers_from_yaml(self, yml_path: Union[str, Path]) -> None

# Add NLP-based recognizer matching the current NLP engine
def add_nlp_recognizer(self, nlp_engine: NlpEngine) -> None

# Bulk load all predefined recognizers
def load_predefined_recognizers(self, languages: List[str], nlp_engine: NlpEngine) -> None
```

### Querying

```python
# Get recognizers filtered by language + entities
def get_recognizers(
    self,
    language: str,
    entities: Optional[List[str]] = None,
    all_fields: bool = False,
    ad_hoc_recognizers: Optional[List[EntityRecognizer]] = None,
) -> List[EntityRecognizer]

# Get all supported entity types
def get_supported_entities(self, languages: List[str] = None) -> List[str]
```

## How It Works

### Registration Flow

```
                    ┌──────────────────┐
                    │                  │
  Python class ────▶│                  │
  Dict/JSON   ────▶│   Registry       │───▶ recognizers: List[EntityRecognizer]
  YAML file   ────▶│   .recognizers   │
  Predefined  ────▶│                  │
                    │                  │
                    └──────────────────┘
```

1. **Direct**: `add_recognizer(MyRecognizer())` - pass an instance
2. **Dict**: `add_pattern_recognizer_from_dict({"name": "...", "deny_list": [...]})` - deserialize
3. **YAML**: `add_recognizers_from_yaml("custom.yaml")` - load from config file
4. **Predefined**: `load_predefined_recognizers()` - bulk load 50+ built-ins

### Query Flow

```
get_recognizers(language="en", entities=["PHONE_NUMBER", "EMAIL"])
    │
    ├── Copy all registered recognizers
    ├── Merge in ad_hoc_recognizers (if any)
    ├── Filter by language == rec.supported_language
    ├── Filter by entity in rec.supported_entities
    └── Return matched list (raise ValueError if empty)
```

### NLP Recognizer Selection

The registry auto-selects the correct NER recognizer based on the NLP engine type:

```python
@staticmethod
def get_nlp_recognizer(nlp_engine: NlpEngine) -> Type[SpacyRecognizer]:
    if isinstance(nlp_engine, StanzaNlpEngine):
        return StanzaRecognizer
    if isinstance(nlp_engine, TransformersNlpEngine):
        return TransformersRecognizer
    return SpacyRecognizer  # default
```

## YAML Configuration Format

```yaml
recognizers:
  - name: "Titles Recognizer"
    supported_language: "de"
    supported_entity: "TITLE"
    deny_list:
      - "Mr."
      - "Mrs."
      - "Dr."

  - name: "Custom ID"
    supported_language: "en"
    supported_entity: "CUSTOM_ID"
    patterns:
      - name: "custom_id_pattern"
        regex: "ID-\\d{6}"
        score: 0.7
    context:
      - "identification"
      - "id number"
```

## Extraction Analysis

### What Makes This Generalizable

The registry pattern here is **not PII-specific**. The core operations are:

1. **Store** typed plugin instances in a list
2. **Filter** by metadata (language, capabilities)
3. **Load** from multiple sources (code, dict, YAML)
4. **Add/Remove** at runtime
5. **Query** by capability

### Generalization Plan

```python
# Generic version of the Presidio RecognizerRegistry:
class ComponentRegistry[T]:
    """Generic registry for any typed plugin system."""

    def __init__(self, components: Iterable[T] = None):
        self.components: List[T] = list(components) if components else []

    def add(self, component: T) -> None: ...
    def remove(self, name: str) -> None: ...
    def get(self, **filters) -> List[T]: ...
    def load_from_dict(self, d: Dict) -> None: ...
    def load_from_yaml(self, path: Path) -> None: ...
    def get_supported_capabilities(self) -> List[str]: ...
```

### Dependencies to Carry

| Dependency | Required? | Action |
|------------|-----------|--------|
| `EntityRecognizer` | Interface only | Generalize to `Component` ABC |
| `PatternRecognizer` | For dict/YAML loading | Generalize to factory pattern |
| `NlpEngine` | For NLP recognizer selection | Remove (Presidio-specific) |
| `regex` | For global regex flags | Keep or remove based on use case |
| `yaml` | For YAML loading | Keep |

### Modifications for Extraction

1. **Replace** `EntityRecognizer` with generic `Component` interface
2. **Remove** NLP-specific methods (`add_nlp_recognizer`, `get_nlp_recognizer`)
3. **Generalize** filtering from language/entity to arbitrary metadata
4. **Keep** YAML/dict loading (universally useful)
5. **Keep** add/remove/get pattern

## Provider Pattern

Presidio also includes a `RecognizerRegistryProvider` that creates pre-configured registries:

```python
class RecognizerRegistryProvider:
    def __init__(self, registry_configuration: Dict = None):
        self.registry_configuration = registry_configuration or {}

    def create_recognizer_registry(self) -> RecognizerRegistry:
        registry = RecognizerRegistry(
            supported_languages=self.registry_configuration.get("supported_languages")
        )
        return registry
```

This factory pattern separates construction config from the registry itself.

## Drydock Value

**HIGH** - This is the most directly extractable component for building a generic component registry. The pattern of typed plugins + metadata filtering + multi-source loading is applicable to:

- Tool registries (like Drydock's analyzers/extractors)
- Handler registries (like HTTP route handlers)
- Strategy registries (like build platform detectors)
- Any system where plugins are loaded, filtered, and dispatched

---

*Analysis by: Drydock*
*Last Updated: 2026-01-29*
