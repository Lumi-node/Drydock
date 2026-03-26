# Component Deep Dive: Operator System

## Source

| Attribute | Value |
|-----------|-------|
| **Project** | Presidio |
| **Component** | Operator ABC + implementations + OperatorsFactory |
| **Location** | `presidio-anonymizer/presidio_anonymizer/operators/` |
| **Files** | 12 (`operator.py`, `operators_factory.py`, `replace.py`, `redact.py`, `mask.py`, `hash.py`, `encrypt.py`, `decrypt.py`, `custom.py`, `keep.py`, `aes_cipher.py`, `ahds_surrogate.py`) |
| **Extraction** | **HIGH** - clean strategy pattern |

## Purpose

The operator system provides **pluggable text transformation strategies** for anonymization. Each operator implements a single `operate()` method that takes text and params, returning transformed text. The `OperatorsFactory` serves as a registry and factory for operator instances.

## Operator Interface

```python
class OperatorType(Enum):
    Anonymize = "anonymize"
    Deanonymize = "deanonymize"

class Operator(ABC):
    """Abstract base for all operators."""

    @abstractmethod
    def operate(self, text: str, params: Dict = None) -> str:
        """Operate on the text. Return transformed text."""

    @abstractmethod
    def validate(self, params: Dict = None) -> None:
        """Validate operator parameters before use. Raise on invalid."""

    @abstractmethod
    def operator_name(self) -> str:
        """Return the operator name (e.g., 'replace', 'mask')."""

    @abstractmethod
    def operator_type(self) -> OperatorType:
        """Return whether this is an Anonymize or Deanonymize operator."""
```

## Built-In Operators

| Operator | Name | Type | Purpose | Params |
|----------|------|------|---------|--------|
| `Replace` | `replace` | Anonymize | Substitute with value | `new_value` (default: `<ENTITY_TYPE>`) |
| `Redact` | `redact` | Anonymize | Remove entirely | (none) |
| `Mask` | `mask` | Anonymize | Character masking | `masking_char`, `chars_to_mask`, `from_end` |
| `Hash` | `hash` | Anonymize | Cryptographic hash | `hash_type` (sha256/sha512/md5) |
| `Encrypt` | `encrypt` | Anonymize | AES encryption | `key` (128/192/256 bit) |
| `Decrypt` | `decrypt` | Deanonymize | AES decryption | `key` |
| `Custom` | `custom` | Anonymize | Lambda function | `lambda` (callable) |
| `Keep` | `keep` | Anonymize | No-op passthrough | (none) |
| `DeanonymizeKeep` | `keep` | Deanonymize | No-op for deanonymize | (none) |
| `AHDSSurrogate` | `ahds_surrogate` | Anonymize | Azure Health surrogate | Azure credentials |

## OperatorsFactory

```python
class OperatorsFactory:
    """Registry and factory for operator classes."""

    def __init__(self):
        self._anonymizers = {
            "replace": Replace, "redact": Redact, "mask": Mask,
            "hash": Hash, "encrypt": Encrypt, "custom": Custom,
            "keep": Keep,
        }
        self._deanonymizers = {
            "decrypt": Decrypt, "keep": DeanonymizeKeep,
        }

    def create_operator_class(self, operator_name: str, operator_type: OperatorType):
        """Look up and instantiate an operator by name and type."""

    def add_anonymize_operator(self, operator_cls: Type[Operator]):
        """Register a custom anonymize operator."""

    def remove_anonymize_operator(self, operator_cls: Type[Operator]):
        """Unregister an anonymize operator."""

    def get_anonymizers(self) -> Dict: ...
    def get_deanonymizers(self) -> Dict: ...
```

## Configuration Pattern

Operators are configured via `OperatorConfig`:

```python
class OperatorConfig:
    operator_name: str   # "replace", "mask", etc.
    params: Dict         # operator-specific parameters

# Usage:
operators = {
    "PERSON": OperatorConfig("replace", {"new_value": "[REDACTED]"}),
    "PHONE_NUMBER": OperatorConfig("mask", {"masking_char": "*", "chars_to_mask": 6}),
    "EMAIL_ADDRESS": OperatorConfig("hash", {"hash_type": "sha256"}),
    "DEFAULT": OperatorConfig("replace"),  # fallback
}
```

## Architecture Diagram

```
OperatorsFactory
    │
    ├── _anonymizers: Dict[str, Type[Operator]]
    │       "replace"  → Replace
    │       "redact"   → Redact
    │       "mask"     → Mask
    │       "hash"     → Hash
    │       "encrypt"  → Encrypt
    │       "custom"   → Custom
    │       "keep"     → Keep
    │
    └── _deanonymizers: Dict[str, Type[Operator]]
            "decrypt"  → Decrypt
            "keep"     → DeanonymizeKeep

              ┌──────────────────┐
              │   EngineBase     │
              │   ._operate()   │
              │                  │
              │  for each entity:│
              │    1. Look up    │──▶ OperatorsFactory.create_operator_class()
              │    2. Validate   │──▶ operator.validate(params)
              │    3. Execute    │──▶ operator.operate(text, params)
              └──────────────────┘
```

## Example: Mask Operator

```python
class Mask(Operator):
    def operate(self, text: str, params: Dict) -> str:
        masking_char = params.get("masking_char", "*")
        chars_to_mask = params.get("chars_to_mask", len(text))
        from_end = params.get("from_end", False)

        if from_end:
            masked = text[:len(text)-chars_to_mask] + masking_char * chars_to_mask
        else:
            masked = masking_char * chars_to_mask + text[chars_to_mask:]
        return masked

    def validate(self, params: Dict) -> None:
        if "masking_char" in params and len(params["masking_char"]) != 1:
            raise ValueError("masking_char must be a single character")

    def operator_name(self) -> str:
        return "mask"

    def operator_type(self) -> OperatorType:
        return OperatorType.Anonymize
```

## Drydock Value

**HIGH** - The operator system is a clean, self-contained Strategy pattern with factory:

1. **Operator ABC**: 4 abstract methods, zero dependencies on analyzer side
2. **OperatorsFactory**: Name-based lookup + dynamic registration
3. **OperatorConfig**: Declarative configuration per entity type
4. **Bidirectional**: Supports both anonymize and deanonymize operations

**Generalizable to** any text transformation pipeline:
- Data sanitization
- Template rendering operators
- ETL transformation steps
- Content filtering/moderation actions

**Extraction is clean**: The entire `operators/` directory has zero imports from the analyzer side. It depends only on `entities/` for `OperatorConfig`, `PIIEntity`, and `EngineResult`.

---

*Analysis by: Drydock*
*Last Updated: 2026-01-29*
