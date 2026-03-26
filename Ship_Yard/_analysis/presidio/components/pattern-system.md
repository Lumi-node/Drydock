# Component Deep Dive: Pattern Recognition System

## Source

| Attribute | Value |
|-----------|-------|
| **Project** | Presidio |
| **Component** | PatternRecognizer + Pattern + predefined recognizers |
| **Location** | `presidio-analyzer/presidio_analyzer/pattern_recognizer.py` |
| **Lines** | 298 (PatternRecognizer) |
| **Extraction** | **HIGH** - self-contained regex detection framework |

## Purpose

`PatternRecognizer` provides a **regex-based entity detection framework** with built-in validation hooks, deny-list support, performance timing, and explainability. It's the base class for 30+ predefined recognizers (credit cards, SSN, email, phone, IBAN, etc.).

## Inheritance Chain

```
EntityRecognizer (ABC)        # analyze(), load(), enhance_using_context()
    └── LocalRecognizer (ABC) # marker class (no remote calls)
        └── PatternRecognizer # regex + deny-list + validation hooks
            ├── CreditCardRecognizer   # Luhn checksum validation
            ├── UsSsnRecognizer        # SSN format + invalidation rules
            ├── EmailRecognizer        # email regex
            ├── PhoneRecognizer        # phonenumbers library
            ├── IbanRecognizer         # IBAN format + checksum
            └── ... 25+ more
```

## Class Signature

```python
class PatternRecognizer(LocalRecognizer):
    def __init__(
        self,
        supported_entity: str,                # e.g., "CREDIT_CARD"
        name: str = None,                      # auto-assigned from class name
        supported_language: str = "en",
        patterns: List[Pattern] = None,        # regex patterns
        deny_list: List[str] = None,           # exact-match word list
        context: List[str] = None,             # context words for score boost
        deny_list_score: float = 1.0,          # confidence for deny-list matches
        global_regex_flags: int = re.DOTALL | re.MULTILINE | re.IGNORECASE,
        version: str = "0.0.1",
    )
```

## Pattern Data Class

```python
class Pattern:
    name: str               # human-readable name
    regex: str              # the regex string
    score: float            # base confidence (0-1)
    compiled_regex: re.Pattern  # compiled (cached)
    compiled_with_flags: int    # flags used for compilation
```

## Key Methods

### `analyze()` - Detection Entry Point

```python
def analyze(self, text, entities, nlp_artifacts=None, regex_flags=None)
    -> List[RecognizerResult]
```

Calls `__analyze_patterns()` which iterates all patterns, runs regex matching, and builds results.

### `validate_result()` - Override Hook

```python
def validate_result(self, pattern_text: str) -> Optional[bool]:
    """Override to add checksum validation (e.g., Luhn for credit cards)."""
    return None  # None = no validation
```

- Returns `True` → score set to `MAX_SCORE` (1.0)
- Returns `False` → score set to `MIN_SCORE` (0) - result discarded
- Returns `None` → original pattern score kept

### `invalidate_result()` - Override Hook

```python
def invalidate_result(self, pattern_text: str) -> Optional[bool]:
    """Override to add pruning logic (e.g., reject all-same-digit SSN)."""
    return None
```

- Returns `True` → score set to `MIN_SCORE` (0) - result discarded
- Returns `None` or `False` → no change

### Deny-List to Regex Conversion

```python
def _deny_list_to_regex(self, deny_list: List[str]) -> Pattern:
    escaped = [re.escape(element) for element in deny_list]
    regex = r"(?:^|(?<=\W))(" + "|".join(escaped) + r")(?:(?=\W)|$)"
    return Pattern(name="deny_list", regex=regex, score=self.deny_list_score)
```

Converts `["Mr.", "Mrs.", "Dr."]` into a word-boundary-aware regex.

## Detection Algorithm Detail

```
For each Pattern:
    1. Compile regex (cached; recompile only if flags change)
    2. finditer(text)
    3. For each match:
        a. Get (start, end) span and matched text
        b. Skip empty matches
        c. Set score = pattern.score
        d. Run validate_result(matched_text)
           - True  → score = 1.0
           - False → score = 0 (skip)
           - None  → keep pattern score
        e. Run invalidate_result(matched_text)
           - True  → score = 0 (skip)
        f. If score > 0: build RecognizerResult with AnalysisExplanation
    4. remove_duplicates()
```

## Serialization (Dict/YAML)

```python
# Serialize
recognizer.to_dict()
# {"name": "CreditCardRecognizer", "supported_entity": "CREDIT_CARD",
#  "patterns": [...], "deny_list": [], "context": [...]}

# Deserialize
PatternRecognizer.from_dict(recognizer_dict)
```

## Example: How CreditCardRecognizer Extends This

```python
class CreditCardRecognizer(PatternRecognizer):
    PATTERNS = [
        Pattern("All CC", r"\b\d{4}[- ]?\d{4}[- ]?\d{4}[- ]?\d{4}\b", 0.5),
        Pattern("Amex",   r"\b3[47]\d{13}\b", 0.5),
    ]
    CONTEXT = ["credit", "card", "visa", "mastercard", "amex"]

    def __init__(self, ...):
        super().__init__(
            supported_entity="CREDIT_CARD",
            patterns=self.PATTERNS,
            context=self.CONTEXT,
        )

    def validate_result(self, pattern_text):
        sanitized = pattern_text.replace("-", "").replace(" ", "")
        return self.__luhn_checksum(sanitized)  # True/False

    @staticmethod
    def __luhn_checksum(card_number):
        # Luhn algorithm implementation
        ...
```

## Drydock Value

**HIGH** - The PatternRecognizer is a clean, self-contained framework for:

- Regex-based detection with confidence scoring
- Validation hooks (checksums, format rules)
- Invalidation hooks (pruning false positives)
- Built-in explainability (why was this matched?)
- Serialization to/from dict and YAML
- Deny-list support (word matching without regex)

Extraction requires only: `EntityRecognizer` ABC, `Pattern` data class, `RecognizerResult`, `AnalysisExplanation`, and the `regex` package.

---

*Analysis by: Drydock*
*Last Updated: 2026-01-29*
