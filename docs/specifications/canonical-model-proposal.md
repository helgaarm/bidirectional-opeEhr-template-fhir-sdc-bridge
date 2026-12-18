# Linked intermediate representation proposal

Status: historical Milestone 0 proposal. The approved Milestone 1 experimental `0.1.0` contracts are documented in [canonical-model-v1.md](canonical-model-v1.md). This illustrative draft is not an accepted wire format and is not migrated automatically.

## Four linked parts

| Part | Preserves | Does not imply |
|---|---|---|
| Clinical constraint graph | RM class, composition/entry structure, archetype identity, paths, constraints, semantics | That a form question identifies a reusable archetype |
| Form and behaviour model | Questions, groups, display items, order, translations, controls, visibility, initial/calculated/extraction expressions | That presentation hierarchy is clinical storage hierarchy |
| Binding manifest | Source-target relationships, original identifiers, source constructs, mapping decisions, versions, loss and approvals | That metadata preserved outside the target is executable there |
| Clinical instance mapping | Typed values, repeated-instance identities, paths, event/subject context, null semantics and provenance | That missing mandatory clinical context can be synthesized |

```mermaid
classDiagram
  class ModelPackage {
    schemaVersion
    sourceDigest
    metadata
    dependencyLock
  }
  class ClinicalNode {
    id
    rmClass
    typeAlternatives
    occurrences
    existence
    cardinality
    terminologyBindings
    sourcePath
  }
  class FormItem {
    id
    linkId
    kind
    labels
    help
    order
    controls
    behaviour
  }
  class Binding {
    sourceRefs
    targetRefs
    classification
    preconditions
    transformations
    losses
    approval
  }
  class Expression {
    language
    version
    context
    originalText
    typedAst
    translationStatus
  }
  class SourceConstruct {
    namespace
    version
    pointer
    value
    digest
    preservationPurpose
  }
  ModelPackage "1" --> "*" ClinicalNode
  ModelPackage "1" --> "*" FormItem
  ModelPackage "1" --> "*" Binding
  Binding --> ClinicalNode
  Binding --> FormItem
  FormItem --> Expression
  Binding --> SourceConstruct
```

## Required field families for the future schema

- Metadata: identifier, canonical URI, title, description, version, publisher, authors, licence, status, language and translated text, source format/version, provenance, related artefacts and immutable dependencies.
- Clinical nodes: all RM structural classes; containment edges separate from specialization and slot references; stable node identifiers; archetype ID and node ID; openEHR path, FHIR element path, concept bindings; alternative types and choice groups.
- Constraints: distinguish container cardinality, child occurrences and attribute existence. Represent lower/upper bounds with explicit inclusivity and unbounded state. Preserve precision, units, numeric/temporal/string bounds, regex dialect, allowed/default values, nullability, null flavours and dependent conditions.
- Semantics: subject, encounter, participation, timing, event interval and statistic, protocol, state, clinical provenance. Include `unknown`/`unresolved` rather than fabricate defaults.
- Terminology: code, system, version, display, language, binding strength, mapping equivalence, verification state and source evidence. Local openEHR codes remain in their archetype-scoped namespace until an approved binding exists.
- Form: group/question/display distinction, ordering, labels/help/instructions, navigation, controls, read-only/hidden state, enablement vs visibility, initial/populated/calculated values, candidate answers, extraction and execution requirements.
- Bindings: many-to-many source/target refs, rule/version, source assumptions, classification, original types/paths/expressions, reversibility, approval, loss, required extensions and supported execution environment.
- Instances: model and mapping locks, repeated-group occurrence identifiers (not only array positions), typed values with temporal precision/timezone, missing/null/unknown distinctions, source timestamps, provenance and separately validated execution context.

## Illustrative fragment (proposal, not a valid operational template)

```json
{
  "schemaVersion": "0.1.0-draft",
  "clinical": {
    "nodes": [{
      "id": "quantity-1",
      "rmClass": "ELEMENT",
      "typeAlternatives": ["DV_QUANTITY"],
      "semantics": {"concept": {"status": "unresolved"}},
      "occurrences": {"min": 0, "max": 1},
      "source": {"path": "/example/value", "format": "illustrative"}
    }]
  },
  "form": {
    "items": [{"id": "question-1", "kind": "question", "answerType": "quantity"}]
  },
  "bindings": [{
    "sourceRefs": ["quantity-1"],
    "targetRefs": ["question-1"],
    "classification": "conditional",
    "preconditions": ["Unit semantics and precision constraints must be representable"],
    "approval": {"status": "draft"}
  }]
}
```

## Expression boundary

Translate only a defined, typed AST subset with explicit variable scope, units, null propagation, temporal precision, collection semantics and truth tables. Initially preserve original FHIRPath, CQL, AQL and assertions as non-executable source constructs. A textual rewrite is not a translation. Untranslated required behaviour blocks strict conversion. Later equivalence tests must include empty collections, missing values, repeated answers, unit conversions and temporal boundaries.

## Migration rules proposed for Milestone 1

1. Every package declares schema and standard versions plus dependency digests.
2. Migrations are explicit, deterministic functions producing a migration report; reject unknown major versions.
3. Do not silently reinterpret constraints or merge clinical/form nodes. Preserve old IDs and a migration map.
4. Round-trip a migrated package against fixtures; keep original source separately for reconstruction evidence.
5. Treat a change in clinical interpretation as a mapping version/review event, not merely a JSON schema upgrade.

Owner review must settle the minimum typed clinical graph before its JSON Schema and public SDK types become contracts. The PoC's narrow manifest is not this future schema.
