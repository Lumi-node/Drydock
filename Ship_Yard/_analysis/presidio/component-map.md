# Component Map: Presidio

## Visual Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         API / ENTRY LAYER                                   │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐   │
│  │ analyzer     │  │ anonymizer   │  │ image-       │  │ CLI          │   │
│  │ app.py       │  │ app.py       │  │ redactor     │  │ cli.py       │   │
│  │ (Flask)      │  │ (Flask)      │  │ app.py       │  │ (argparse)   │   │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘   │
└─────────┼─────────────────┼─────────────────┼─────────────────┼────────────┘
          │                 │                 │                 │
          ▼                 ▼                 ▼                 ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                         ENGINE LAYER                                        │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐   │
│  │ Analyzer     │  │ Anonymizer   │  │ ImageRedactor│  │ Structured   │   │
│  │ Engine       │  │ Engine       │  │ Engine       │  │ Engine       │   │
│  │ (427 lines)  │  │ (267 lines)  │  │              │  │              │   │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘  └──────────────┘   │
└─────────┼─────────────────┼─────────────────┼──────────────────────────────┘
          │                 │                 │
          ▼                 ▼                 ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                       PLUGIN / STRATEGY LAYER                               │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐                      │
│  │ Recognizer   │  │ Operators    │  │ OCR Engines  │                      │
│  │ Registry     │  │ Factory      │  │ (Tesseract,  │                      │
│  │ (338 lines)  │  │              │  │  Azure DI)   │                      │
│  └──────┬───────┘  └──────┬───────┘  └──────────────┘                      │
└─────────┼─────────────────┼────────────────────────────────────────────────┘
          │                 │
          ▼                 ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                    IMPLEMENTATION LAYER                                      │
│  ┌─────────────────────────────────────┐  ┌────────────────────────────┐    │
│  │        RECOGNIZERS (50+)            │  │     OPERATORS (10+)        │    │
│  │  ┌─────────┐ ┌─────────┐ ┌───────┐ │  │  ┌────────┐ ┌────────┐    │    │
│  │  │ Pattern │ │   NER   │ │  LLM  │ │  │  │Replace │ │ Redact │    │    │
│  │  │ (regex) │ │ (spaCy) │ │(GPT-4)│ │  │  │  Mask  │ │  Hash  │    │    │
│  │  └─────────┘ └─────────┘ └───────┘ │  │  │Encrypt │ │ Custom │    │    │
│  └─────────────────────────────────────┘  └────────────────────────────┘    │
│                                                                             │
│  ┌─────────────────────────────────────┐                                    │
│  │        NLP ENGINES (3)              │                                    │
│  │  ┌─────────┐ ┌─────────┐ ┌───────┐ │                                    │
│  │  │  spaCy  │ │ Stanza  │ │ HF    │ │                                    │
│  │  └─────────┘ └─────────┘ └───────┘ │                                    │
│  └─────────────────────────────────────┘                                    │
└─────────────────────────────────────────────────────────────────────────────┘
```

## Component Inventory

### Engine Layer

| Component | Files | Core LoC | Deps In | Deps Out | Extract? |
|-----------|-------|----------|---------|----------|----------|
| AnalyzerEngine | 1 | 427 | API layer, ImageRedactor | Registry, NlpEngine, Enhancer | Reference |
| AnonymizerEngine | 1 | 267 | API layer, Structured | EngineBase, OperatorsFactory | Reference |
| EngineBase | 1 | 113 | AnonymizerEngine, DeanonymizeEngine | TextReplaceBuilder, OperatorsFactory | Reference |
| ImageRedactorEngine | 2 | ~300 | API layer | AnalyzerEngine, OCR | No |
| StructuredEngine | 1 | ~150 | API layer | AnalyzerEngine, AnonymizerEngine | No |
| BatchAnalyzerEngine | 1 | ~100 | - | AnalyzerEngine | No |

### Plugin/Strategy Layer

| Component | Files | Core LoC | Deps In | Deps Out | Extract? |
|-----------|-------|----------|---------|----------|----------|
| RecognizerRegistry | 3 | 338 | AnalyzerEngine | EntityRecognizer, PatternRecognizer | **YES** |
| OperatorsFactory | 1 | ~120 | EngineBase | Operator implementations | **YES** |
| ContextAwareEnhancer | 2 | ~200 | AnalyzerEngine | NlpArtifacts | Maybe |

### Implementation Layer - Recognizers

| Component | Files | Core LoC | Deps In | Deps Out | Extract? |
|-----------|-------|----------|---------|----------|----------|
| EntityRecognizer (ABC) | 1 | 214 | All recognizers | RecognizerResult | **YES** |
| PatternRecognizer | 1 | 298 | 30+ recognizers | Pattern, EntityRecognizer | **YES** |
| SpacyRecognizer | 1 | ~100 | Registry | NlpArtifacts | Study |
| LMRecognizer | 1 | ~150 | LLM recognizers | openai, langextract | Study |
| CreditCardRecognizer | 1 | ~80 | Registry | PatternRecognizer (Luhn) | Study |
| 45+ other recognizers | 45+ | ~3000 | Registry | PatternRecognizer | Study |

### Implementation Layer - Operators

| Component | Files | Core LoC | Deps In | Deps Out | Extract? |
|-----------|-------|----------|---------|----------|----------|
| Operator (ABC) | 1 | ~50 | All operators | - | **YES** |
| Replace | 1 | ~30 | Factory | Operator | **YES** |
| Mask | 1 | ~50 | Factory | Operator | **YES** |
| Hash | 1 | ~40 | Factory | Operator, hashlib | **YES** |
| Encrypt/Decrypt | 2 | ~80 | Factory | Operator, AESCipher | **YES** |
| Custom | 1 | ~30 | Factory | Operator | **YES** |

### Implementation Layer - NLP Engines

| Component | Files | Core LoC | Deps In | Deps Out | Extract? |
|-----------|-------|----------|---------|----------|----------|
| NlpEngine (ABC) | 1 | 66 | All NLP impls | NlpArtifacts | **YES** |
| SpacyNlpEngine | 1 | ~350 | NlpEngineProvider | spacy | Study |
| StanzaNlpEngine | 1 | ~200 | NlpEngineProvider | stanza | Study |
| TransformersNlpEngine | 1 | ~250 | NlpEngineProvider | transformers | Study |

## Dependency Graph

```
                  AnalyzerEngine
                 ╱      │       ╲
                ╱       │        ╲
               ▼        ▼         ▼
     RecognizerRegistry  NlpEngine  ContextAwareEnhancer
         │       │        │    │            │
         │       │        │    │            │
         ▼       ▼        ▼    ▼            ▼
    EntityRec  PatternRec  spaCy Stanza   NlpArtifacts
        │          │       HF
        │          │
        ▼          ▼
   RecognizerResult  Pattern


                  AnonymizerEngine
                        │
                        ▼
                    EngineBase
                   ╱          ╲
                  ▼            ▼
          OperatorsFactory   TextReplaceBuilder
              │
              ▼
        Operator (ABC)
       ╱  │  │  │  ╲
      ▼   ▼  ▼  ▼   ▼
  Replace Mask Hash Encrypt Custom ...
```

## Coupling Analysis

### Tightly Coupled (Hard to Extract Alone)

- `AnalyzerEngine` ↔ `RecognizerRegistry`: Engine depends on registry for recognizer lookup; registry needs engine's NLP context
- `AnalyzerEngine` ↔ `NlpEngine`: Engine passes NlpArtifacts to every recognizer
- `ContextAwareEnhancer` ↔ `NlpArtifacts`: Enhancer needs lemmatized tokens

### Loosely Coupled (Easy to Extract)

- `RecognizerRegistry`: Only needs `EntityRecognizer` interface. YAML/dict loading is self-contained.
- `Operator` ABC + implementations: Zero dependency on analyzer side. Self-contained strategy pattern.
- `PatternRecognizer`: Only needs `regex` package and base classes.
- `NlpEngine` ABC: Pure interface, no implementation dependencies.
- Individual recognizers (e.g., `CreditCardRecognizer`): Each is self-contained with its own regex + validation.

## Extraction Order

Recommended order based on dependencies:

1. **EntityRecognizer ABC** - Foundation interface, no dependencies
2. **RecognizerResult + Pattern** - Data classes used by everything
3. **PatternRecognizer** - Depends only on #1 and #2
4. **RecognizerRegistry** - Depends on #1, loads instances of #3
5. **Operator ABC** - Independent foundation, no analyzer deps
6. **Operator implementations** - Each depends only on #5
7. **OperatorsFactory** - Depends on #5, #6
8. **NlpEngine ABC** - Independent interface
9. **ContextAwareEnhancer** - Optional, depends on NlpArtifacts

## Notes

- The registry pattern in Presidio is a direct analog to Oryx's `IProgrammingPlatform` + DI container, but implemented in Python with explicit registration instead of attribute-based discovery.
- The operator system is cleanly separated from the analyzer system - they share only `RecognizerResult` as a data contract. This makes it possible to extract either side independently.
- Country-specific recognizers are self-contained: each carries its own regex patterns and validation logic. They can be cherry-picked individually.

---

*Analysis by: Drydock*
*Last Updated: 2026-01-29*
