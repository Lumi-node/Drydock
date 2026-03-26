# Component Deep Dive: AnonymizerEngine

## Source

| Attribute | Value |
|-----------|-------|
| **Project** | Presidio |
| **Component** | AnonymizerEngine + EngineBase |
| **Location** | `presidio-anonymizer/presidio_anonymizer/anonymizer_engine.py`, `core/engine_base.py` |
| **Lines** | 267 + 113 = 380 |
| **Extraction** | REFERENCE (study the operator dispatch pattern) |

## Purpose

`AnonymizerEngine` takes text and a list of detected entities (from the Analyzer), then applies configured operators (replace, redact, mask, hash, encrypt, etc.) to produce anonymized text. It handles conflict resolution, entity merging, and right-to-left text replacement.

## Class Hierarchy

```
EngineBase (ABC)                    # core/engine_base.py - 113 lines
├── AnonymizerEngine                # anonymizer_engine.py - 267 lines
└── DeanonymizeEngine               # deanonymize_engine.py
```

## Key Methods

### `anonymize()` - Main Entry Point

```python
def anonymize(
    self,
    text: str,
    analyzer_results: List[RecognizerResult],
    operators: Optional[Dict[str, OperatorConfig]] = None,
    conflict_resolution: ConflictResolutionStrategy = MERGE_SIMILAR_OR_CONTAINED,
) -> EngineResult
```

**Algorithm (5 steps):**

```
1. Copy results          ← Avoid mutating caller's data
2. Sort by (start, end)  ← Required for downstream merge logic
3. Conflict resolution   ← Merge overlapping same-type entities,
                           remove cross-type conflicts (keep higher score)
4. Whitespace merge      ← Merge adjacent same-type entities separated by spaces
5. Operate               ← Dispatch to operators, build output text
```

### `EngineBase._operate()` - Operator Dispatch

```python
def _operate(self, text, pii_entities, operators_metadata, operator_type) -> EngineResult
```

**Algorithm:**
1. Create `TextReplaceBuilder` from original text
2. Sort entities in reverse order (right-to-left to preserve offsets)
3. For each entity:
   a. Get operator config for this entity type (or DEFAULT)
   b. Look up operator class from `OperatorsFactory`
   c. Validate params
   d. Call `operator.operate(params, text_to_operate_on)`
   e. Replace text segment, track insertion index
4. Normalize result indexes (convert right-to-left to left-to-right)
5. Return `EngineResult` with anonymized text + item metadata

### Conflict Resolution Strategy

```python
class ConflictResolutionStrategy(Enum):
    MERGE_SIMILAR_OR_CONTAINED = 1  # default - merge same-type overlaps
    REMOVE_INTERSECTIONS = 2         # adjust boundaries of overlapping entities
```

**Merge logic:**
- Same entity type + overlapping spans → merge (expand boundaries, keep max score)
- Different entity types + overlapping → keep the one with higher score
- Adjacent same-type entities separated by whitespace → merge

## Operator Config Pattern

Operators are configured per entity type with a fallback to `DEFAULT`:

```python
operators = {
    "PERSON": OperatorConfig("replace", {"new_value": "[NAME]"}),
    "PHONE_NUMBER": OperatorConfig("mask", {"chars_to_mask": 8, "masking_char": "*"}),
    "CREDIT_CARD": OperatorConfig("encrypt", {"key": "..."}),
    "DEFAULT": OperatorConfig("replace"),  # fallback
}
```

Resolution: entity type key → DEFAULT key → error.

## Text Replacement Strategy

The engine processes entities **right-to-left** (reverse sorted by position) to avoid offset invalidation:

```
Original:  "Call John at 555-1234 or email john@x.com"
                 ^^^^    ^^^^^^^^         ^^^^^^^^^^
                 PERSON  PHONE            EMAIL

Process EMAIL first (rightmost), then PHONE, then PERSON.
Each replacement doesn't shift the positions of earlier entities.
```

## Dynamic Operator Registration

```python
# Add custom operator at runtime
engine.add_anonymizer(MyCustomOperator)

# Remove operator
engine.remove_anonymizer(MyCustomOperator)

# List available operators
engine.get_anonymizers()  # ["replace", "redact", "mask", "hash", ...]
```

## Drydock Value

**Study the following patterns:**

1. **Right-to-left text replacement** - Solves the offset-shift problem when replacing variable-length spans
2. **Per-type operator dispatch with DEFAULT fallback** - Clean config pattern for heterogeneous processing
3. **Conflict resolution** - Practical algorithm for handling overlapping detections
4. **Immutable input** - Copies analyzer results before mutating, preserving caller's data

---

*Analysis by: Drydock*
*Last Updated: 2026-01-29*
