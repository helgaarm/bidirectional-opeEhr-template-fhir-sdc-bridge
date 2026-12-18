# Reviewing Helsenorge form requests offline

The [Task inspector](../../profiles/helsenorge/src/HelsenorgeTasks.java) asks which form a synthetic R4 request refers to. It returns `review` or `blocked`. It cannot contact a catalogue, resolve a person, authorize access, render a form, dispatch a Task or send an answer.

With the locked dependencies available, run from the repository root.

```sh
python3 scripts/core.py build
python3 scripts/helsenorge.py task examples/helsenorge/tasks/attached.json --release 4.0.1 --mode extended --date 2026-12-18
```

The [workshop example](../../examples/helsenorge/tasks/attached.json) contains a Task and three separate Questionnaires. In the JSON report, `task.taskPointer` locates the Task at `/entry/0/resource`. Its focus identifies the Nynorsk form at `task.focusPointer` = `/entry/2/resource`. The Bokmål and English forms remain visible in `task.variants`. The inspector leaves the language choice open. The samples deliberately omit production context including owner, requester, access metadata and deadlines. Never submit them.

## Skjema test client

The shared [Skjema repository](https://github.com/helgaarm/skjemaoppgave-testklient/blob/c45c7ab359123d06dd2e5ca8d041402bc19675d3/README.md#L1-L7) illustrates a sender for **Helsenorge only**. Its receipt concerns a Task submission. Receiving a completed QuestionnaireResponse requires a separate flow. The bridge reads synthetic files offline and never invokes this client.

| Context | What the bridge does |
|---|---|
| Generic R4 Questionnaire import | Preserves a supplied `Questionnaire.identifier` as metadata, even if its system is `http://helsenorge.no/fhir/skjema-id`. No catalogue lookup or Task routing follows. The generic Questionnaire inspector refuses a Task or a request Bundle. |
| Explicit Helsenorge Task review | Interprets `Task.focus.identifier` using the routes below. A catalogue identifier remains unresolved. A reference to an attachment can locate a form in this specific Bundle. |
| [Skjema sender validation](https://github.com/helgaarm/skjemaoppgave-testklient/blob/c45c7ab359123d06dd2e5ca8d041402bc19675d3/docs/integrasjonsguide.md#L39-L67) | The client requires active definitions at sending and describes a local maximum of 100 Questionnaires. The bridge reviews drafts and limits attached forms to 32. Neither limit defines Norwegian policy. The client’s submission and representation checks cannot authorize access in the bridge. |

The [external-filler example](https://github.com/helgaarm/ekstern-skemaoppgave-testklient/blob/2e14bd32fe78a944d6e6fdea42beb2b510ee2eee/README.md#L1-L7) illustrates another Helsenorge workflow. It launches an external form using `Task.instantiatesUri`. This inspector blocks that route.

## How a request identifies a form

[NHN Task, revision 124](https://helsenorge.atlassian.net/wiki/spaces/HELSENORGE/pages/742948883) describes `Task.focus.type` = `Questionnaire`. [Forms resources, revision 70](https://helsenorge.atlassian.net/wiki/spaces/HELSENORGE/pages/1008369665) distinguishes two catalogue identifiers. [Sending a form request, revision 21](https://helsenorge.atlassian.net/wiki/spaces/HELSENORGE/pages/1758822401) puts all attached language variants in the same Bundle and references one.

| Synthetic input | Exact `focus.identifier.system` | Interpretation of the string `focus.identifier.value` |
|---|---|---|
| [Logical form](../../examples/helsenorge/tasks/blankett-nummer.json) | `http://helsenorge.no/fhir/blankett-nummer` | A catalogue form for which the citizen may choose among available languages. |
| [Specific instance](../../examples/helsenorge/tasks/skjema-id.json) | `http://helsenorge.no/fhir/skjema-id` | A specific language instance in the catalogue. The ID alone tells this inspector nothing about the language. |
| [Attached definitions](../../examples/helsenorge/tasks/attached.json) | `urn:ietf:rfc:3986` | `urn:uuid:` followed by the exact GUID in a supplied Questionnaire's `id`. |

For either standalone catalogue Task, expect `TASK_CATALOGUE_UNRESOLVED`. The inspector treats the catalogue value as opaque. It never substitutes the Task's business `identifier`, the Questionnaire's `identifier`, its `url` or its `version` for a resource ID. An inline translation, similar title or matching item text cannot resolve a request. Task revision 124 separately marks multilingual Task text as currently unsupported.

## Local checks and review limits

These conservative checks apply only to the offline request inspector. NHN onboarding and full Task and Questionnaire validation remain separate.

- The request must use `ready` and either `proposal` or `plan`, as described for incoming tasks in revision 124. The inspector blocks external fillers (`instantiatesUri`), alternate protocols, literal focus references, mixed catalogue and attachment routes, unsupported modifiers, implicit rules and embedded `fhirVersion` declarations. It allows contained Organizations on the Task without resolving their identity.
- An attached request requires a `collection` with exactly one Task and 1–32 Questionnaires, in any order. Bundle links, entry requests, responses, search metadata, Task output and other entry types block this path. A missing `fullUrl` warns. When supplied, it must be a unique UUID URN agreeing with the resource ID if present. This is a local restriction on the broader R4 Bundle shape.
- Every attached Questionnaire needs a distinct GUID and language tag. Matching uses the exact UUID string. The inspector detects duplicate GUIDs and duplicate full language tags even across case differences. It never falls back to a base language. It blocks duplicate canonical URL and business version pairs and warns about missing URL or version. Only a unique, unblocked match gets a `focusPointer`. A `focusMatch` flag is comparison evidence even when the overall request is blocked.
- The inspector uses Java 21 language-tag syntax checks with a nonempty language and a local 64-character limit. It displays only exact `nb`, `nn`, `en`, `se`, `nb-NO`, `nn-NO`, `en-GB`, `en-US` and `se-NO` values. Other accepted tags receive `TASK_LANGUAGE_REVIEW` and remain in the source. These display limits prevent private-use data from appearing in reports. They establish no renderer support.
- Multiple forms always trigger `TASK_VARIANTS_UNVERIFIED`. The inspector uses Jackson tree equality to compare ordered items against the referenced form after removing `item.text` at every level. A difference triggers `TASK_VARIANT_DIFFERENCE`. Translated option displays may also differ. Review content, answer codes, constraints, access and translations independently. Identical structure cannot establish clinical equivalence.
- `TASK_ACCESS_REVIEW` always applies. The inspector leaves all recipient, representative, purpose, security and timing decisions to the responsible parties. `TASK_BUSINESS_IDENTIFIER_REVIEW` flags a missing or unfamiliar Task business identifier. The examples follow the single UUID URN pattern in revision 124. The report uses fixed codes and source pointers without returning the supplied identifiers, form text, people or endpoints.

## Delivery and terminology boundaries

[Task.input, revision 17](https://helsenorge.atlassian.net/wiki/spaces/HELSENORGE/pages/872415248) illustrates `Recipient` and `AccessibilityToResponse` under `http://helsenorge.no/fhir/task-input`. The examples use recipient type, connection type and HER-ID (`urn:oid:2.16.578.1.12.4.1.2`) for delivery, and describe restrictions requiring prior agreement. Any input triggers `TASK_INPUT_REVIEW`. These identifiers concern workflow. They confer no clinical coding, terminology licence, consent or permission to deliver.

[Oppgave API, revision 44](https://helsenorge.atlassian.net/wiki/spaces/HELSENORGE/pages/2109734913) describes authenticated POST to `/oppgave/v1/Task` or `/oppgave/v1/Bundle` and messaging. [Request examples, revision 22](https://helsenorge.atlassian.net/wiki/spaces/HELSENORGE/pages/1339424793) list a collection under HTTP POST. An XML comment in the forms resources page mentions a transaction for PUT. Confirm the transport agreement with NHN. This inspector implements no transport.

The reverse direction has a separate AMQP collection. The forms resources page describes a Questionnaire and QuestionnaireResponse plus PDF DocumentReference. Its prose says the PDF always accompanies a response, while its table says “if generated”. Confirm PDF requirements. A Task reply link uses both `replies` and a UUID URN from `Task.identifier`. Process `Dialog_Innbygger_Skjemainnsending` 1.1 also uses `replies` for a differently formatted ServiceRequest link. Such a link refers to an existing referral. Generated Observation, ServiceRequest and Condition entries can accompany the response in 1.1 and are excluded in version 1.0, which is being phased out. The unversioned SDC definition-based extraction link establishes neither an edition nor a deployed `$extract` operation.

The [NHN ledger](../research/evidence/fhir-helsenorge-sources.csv) records the revisions, dates and hashes checked on 2026-12-18 UTC. The [locked R4 core package](../../scripts/hl7-validator.lock.json) supplies the 4.0.1 Task, Reference, Bundle and Questionnaire definitions. The [Java tests](../../profiles/helsenorge/test/HelsenorgeTasksTest.java) check local behavior and redaction. [Independent base FHIR checks](../research/helsenorge-validation.md) cannot certify Helsenorge compatibility.
