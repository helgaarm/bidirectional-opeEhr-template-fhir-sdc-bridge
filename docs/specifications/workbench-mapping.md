# Spesifikasjon: integrert mapping i openEHR–FHIR SDC Bridge

Versjon: 0.3. Status: prosjektspesifikasjon med implementering i PR #19. Funksjonen inngår i openEHR–FHIR SDC Bridge og den eksisterende workbenchen. Gjenbrukskartleggingen nedenfor tok utgangspunkt i revisjon `111e56617ba7751f8e47a45e054d32699da1f643`. Se [brukerflyt](../tutorials/workbench-mapping.md), [implementasjonskontroller](../research/workbench-mapping-validation.md), [ADR 0035](../adr/0035-integrated-workbench-mapping.md), [prosjektstatus](../../PROJECT_STATUS.md) og [roadmap](../architecture/roadmap.md) for levert omfang. Registrering, inspeksjon, pakker, planer og prøvekjøring er integrert. Kjøring gjenbruker de to eksisterende syntetiske avtalene og atomiske batcher av disse; generelle split/merge-adaptere og vilkårlige instansmappinger er fortsatt utilgjengelige.

**1. Formål og avgrensning**

Den eksisterende workbenchen skal ha integrert registrering, redigering, vurdering, testing og gjenåpning av versjonerte mappingsett mellom én eller flere openEHR-templates og ett eller flere FHIR Questionnaires. Funksjonen eies av dagens applikasjon og bruker dens Java-kjerne, mellommodeller, review-mekanismer og lokale transport. Samme økt, modellidentitet og revisjonslås følger brukeren gjennom alle visninger.

Mapping defineres mellom modeller. Ved datakonvertering går instansene fra COMPOSITION til QuestionnaireResponse eller fra QuestionnaireResponse til COMPOSITION. Templaten er kontrakten for openEHR-instansen; Questionnaire er kontrakten for svarressursen.

Retninger skal kunne registreres på mappingsett, rute og enkeltkobling:

| Visning | Intern verdi | Betydning |
|---|---|---|
| TP → QR | `forward` | openEHR-instans → QuestionnaireResponse |
| QR → TP | `reverse` | QuestionnaireResponse → openEHR-instans |
| TP ↔ QR | Begge verdier, to separate ruter | Begge transformasjoner er definert for et oppgitt omfang |

`both` skal ikke innføres som en ny retning i eksisterende regelkontrakter. Toveis mapping er to uttrykkelige transformasjoner. Tapsfri retur er en egen, testet egenskap.

Funksjonen følger dagens lokale, syntetiske arbeidsmåte og grensene i [ADR 0012](../adr/0012-local-workbench.md). Produksjonstjeneste, brukerautentisering, CDR-tilkobling og klinisk skriveoperasjon inngår ikke i denne leveransen.

**2. Bekreftet eksisterende funksjonalitet og gjenbruk**

Lenkene nedenfor viser prosjektets komponenter og kontrakter. «Utvidelse» beskriver arbeid som gjenstår.

| Eksisterende del | Bekreftet funksjon | Utvidelse |
|---|---|---|
| [main.tsx](../../web/src/main.tsx) | Samler Workbench, Model library, Semantic review og fanene Mapping, Form preview, Source & target, Round trip og Report. Åpning av modell starter konvertering. | Behold navigasjonen. Legg til valg av et eksplisitt modellpar/mappingsett uten å kreve generering av ny motpart. |
| [workspace.ts](../../web/src/workspace.ts) | Representerer én kilde, ett konverteringsresultat og rader fra manifestet. | Utvid Workspace med modellreferanser, aktiv rute, retning og revisjonslås. Dagens konverteringsresultat blir en valgfri del av samme økt. En Row er fortsatt en visningsrad; N:M representeres av de kvalifiserte bindingene. |
| [Mapping.tsx](../../web/src/Mapping.tsx) | Søk, trevisning, feltinspektør, kardinalitet, tap og eksport av ikke-kjørbare forslag. | Gjenbruk visningene; legg til rutevalg, retning og flere endepunkter. Forslag skal fortsatt være adskilt fra verifiserte mappinger. |
| [Semantic review](../mappings/workbench-review.md) | Kandidater, alternativer, beslutninger, ekstern review-digest og verifisert eksport av review-referanser. Kan undersøke 1–8 WT-er. | Overfør valgt par og eksakte kildebyte fra Mapping. Gjenbruk eksisterende kvalifiseringsregler. Dagens review er ikke et generelt N:M-system eller en kjøretillatelse. |
| [MappingRegistry og ModelPackage](canonical-model-v1.md) | Retningsbestemte bindings- og egenskapsregler, preconditions, tap, evidens og review-status. `assess` er planlegging. | Referer disse kontraktene. Ikke innfør et parallelt regelspråk eller framstill planleggingsdekning som utført konvertering. |
| [ClinicalModel/ClinicalSample 0.3.0](clinical-model.md) | Klinisk scope, personer, hendelser, tidspresisjon, forekomster og fraværstilstander. | Gjenbruk der kilde og adapter har støtte. Ingen automatisk oppgradering fra 0.1.0 eller utfylling av manglende kliniske erklæringer. |
| [ClinicalData/DataPlan](../mappings/clinical-data.md) | Datakonvertering for to eksplisitt låste testavtaler, typed answer ledger, kontekst, spor og gjenlesing. Andre avgrensede record-ruter finnes separat. | Bruk eksisterende ruter gjennom adaptere. Ny mapping krever en eksplisitt implementert og testet adapter; en registeroppføring åpner ikke DataPlan. |
| [API/worker](../mappings/workbench-operations.md) | `POST /api/v1/run`, lukkede kommandoer og svarstrengene `result`, `target`, `explanation`. | Legg til avgrensede mapping-operasjoner i samme transport. Behold byteidentitet, begrensninger og blokkert resultat uten mål. |
| Form preview, Round trip, Report og Files i eksisterende UI | Forhåndsvisning, returkonvertering, rapporter og eksakt nedlasting. | Legg til instansvisning og rutefiltrering. Definisjons-round-trip må fortsatt skilles fra round-trip av faktiske svar. |

Workbench i `main.tsx` og `workspace.ts` eier én aktiv økt. `ModelDialog` får uttrykkelige handlinger for å velge og inspisere modeller uten å kalle `convert()`. Mapping, Semantic review, Form preview, Source & target, Round trip, Report og Files leser de samme modellreferansene. Navigasjon mellom disse visningene skal bevare utkastet.

Funksjonen bygges og leveres gjennom dagens `web/`, `core/`, `schemas/`, `contracts/` og testløp. Mappingdefinisjoner lagres gjennom arbeidsflatens eksisterende eksplisitte filimport/-eksport. Nye prosjektinterne kontrakter beskriver økten og rutene; eksisterende modell- og regelkontrakter er fortsatt autoritative for innholdet.

**3. Funksjonelle krav**

| ID | Krav |
|---|---|
| F01 | Velge flere kjente modeller, importere ukjente modeller eller opprette et mål-Questionnaire gjennom en støttet eksisterende generator. |
| F02 | Registrere ønskede retninger og separat støtte per rute og binding. |
| F03 | Vise forskjellen mellom registrert, review-verifisert og teknisk kjørbar mapping. |
| F04 | Redigere og gjenåpne mappingsett med modell-, regel- og evidenslåser uten å lagre svar automatisk. |
| F05 | Bevare gruppestruktur, foreldreforhold, forekomstidentitet, rekkefølge, klinisk scope og manglende verdier. |
| F06 | Kreve eksplisitt kontekst for returkonvertering og vise alle udekkede målkrav før kjøring. |
| F07 | Prøvekjøre hver retning og returnere separate struktur-, modell-, atferds- og evidensresultater. |
| F08 | Teste round-trip på faktisk målressurs og angitt kontekst; aldri rekonstruere svar fra en skjult originalkopi. |
| F09 | Støtte N:M i registreringsmodellen og kreve eksplisitte sammenstillingsregler før en N:M-rute kan kjøres. |
| F10 | Beholde eksisterende eksempler, refusjoner, kontraktversjoner og konverteringsvarsel uendret. |
| F11 | Bruke samme Workspace, modellreferanser, revisjonslås og ugyldiggjøring i alle eksisterende visninger. |
| F12 | Registrere nye kontrakter i prosjektets eksisterende schema-, kodegenererings-, Java-validerings- og CI-løp. |
| F13 | Beholde eksisterende API-/eksportsemantikk: tomt target sperrer måluttak, også når en rute har flere mål. |

**4. Begreper for kjent og ukjent kilde**

Det er kildens modellrevisjon som er kjent eller ukjent, ikke pasientens svar. Tilstanden beregnes ved import: `exact-match`, `new-revision`, `unregistered`, `unresolved-model` eller `conflict`. Identitet alene er utilstrekkelig; originalbyte og modellversjon må stemme med låsen. Samme ID og versjon med andre byte gir konflikt, ikke overskriving.

| Kildemodell | Målskjema | Flyt |
|---|---|---|
| Kjent | Kjent | Velg eksakte revisjoner og eksisterende mapping, eller opprett et nytt mappingsett. |
| Kjent | Nytt | Generer med valgt policy, vurder tap, fastsett målidentitet og opprett framoverrute. Bakoverrute opprettes bare ved eksplisitt valg. |
| Ukjent | Kjent | Importer tilgjengelig template/arketyper, inspiser og bind til rapporten; foreslå koblinger mot målet. |
| Ukjent | Nytt | Importer kildemodell først; generer mål når leser og policy støtter modellen. |

En rapport uten tilgjengelig modelldefinisjon kan undersøkes i en midlertidig inspeksjonsøkt og brukes som grunnlag for et instansavledet utkast med `derivation=instance-observed`. Bare en verdifri modelldefinisjon kan deretter tas inn i mappingpakken; rårapporten blir ikke et `ArtifactDocument`. Utkastet kan ikke bevise modellens fulle kardinalitet, obligatoriske verdier eller svarrom. Dersom leser/generator mangler, returneres en konkret blokkering. Første leveranse omfatter ikke automatisk PDF- eller friteksttolkning.

Ny generering skal beholde stabile `linkId`-er knyttet til modellidentitet. Spørsmålstekst og forekomstnummer er ikke nøkler. Kildeinstansens verdier skal ikke automatisk bli defaults eller `answerOption`-univers.

Et lokalt artefakt-ID må ikke brukes som oppdiktet publisistkanonisk URL. For et nytt gjenbrukbart Questionnaire oppgir modellansvarlig kanonisk URL, forretningsversjon og nødvendige publiseringserklæringer. Identiteten fryses og skjemaet valideres på nytt før det brukes som et versjonsbundet mål. Uten dette kan et utkast inspiseres som et eksplisitt lokalt par, men skal ikke få påstått SDC-konformitet eller universelt oppløselig Questionnaire-referanse.

**5. Logisk datamodell**

De to sentrale kontraktene for registrering og planlegging er `MappingWorkspacePackage` for serialisering og gjenåpning av workbenchens mappingtilstand, og `MappingPlan` for én retningsbestemt kjøreplan i Java-kjernen. De refererer de eksisterende modellene og reglene. Seksjon 10 beskriver i tillegg en eksportkontrakt for flere mål. Ingen av disse er en FHIR-ressurs eller et nytt uttrykksspråk. Kontraktene finnes som `workbench-mapping-*.schema.json` i prosjektets `schemas/` og som genererte typer i `contracts/`.

```mermaid
classDiagram
    MappingWorkspacePackage "1" *-- "1" MappingSetRevision
    MappingWorkspacePackage "1" *-- "1..*" ArtifactDocument
    MappingSetRevision "1" *-- "0..*" ModelRef
    MappingSetRevision "1" *-- "0..*" Route
    Route "1" *-- "0..*" BindingUse
    Route "1" --> "0..1" MappingPlan
    BindingUse --> ModelRef : kvalifiserte endepunkter
    BindingUse --> ExistingBinding : referanse
    BindingUse --> ExistingRegistryRule : referanse
    MappingPlan --> ReviewEvidence : verifisert separat
    MappingPlan --> TestEvidence : per retning
    RunReceipt --> MappingPlan : eksakt lås
```

`ArtifactDocument` lagrer modell-, regel- og review-dokumenter som eksakte UTF-8-strenger. Mappingpakken inneholder ikke kliniske instanser eller utfylte svar. Syntetiske testdata og kjøringskvitteringer eksporteres separat når brukeren velger det.

| Entitet | Obligatoriske felt | Valgfrie eller avledede felt og regler |
|---|---|---|
| `MappingWorkspacePackage` | `schemaVersion`, `kind`, `editingState`, `revisionRef`, `documents[]`, `evidenceRefs[]` | `kind=workbench-mapping-package`; `editingState=draft\|frozen`. `revisionRef` peker på et dokument med de eksakte revisjonsbytene. Evidensindeksen ligger utenfor den låste revisjonen. |
| `ArtifactDocument` | `id`, `mediaType`, `content`, `sha256` | Digest gjelder UTF-8 av nøyaktig `content`, ikke reserialisert JSON. ID-er er interne referanser, ikke filstier eller nettadresser. |
| `MappingSetRevision` | `id`, `version`, `title`, `usage`, `requestedDirections[]`, `models[]`, `routes[]` | `description`, `previousRevisionLock`. `usage=synthetic-review` i denne leveransen. Utkast kan ha tomme modell-, rute- og bindinglister. Frossen registrering krever minst én modell på hver side og fullstendige rutereferanser. |
| `ModelRef` | `alias`, `kind`, `documentRef`, `format`, `formatVersion`, `derivation`, `dependencyRefs[]` | `identity`, `businessVersion`, `canonical`, `rmVersion`, `profileLocks[]`, `neutralModelRef`. `kind=template\|questionnaire`. Manglende identitet er uttrykkelig uavklart. |
| `Route` | `id`, `direction`, `sourceAliases[]`, `targetAliases[]`, `scope`, `bindings[]`, `contextRequirements[]`, `assembly` | `pairedRouteId`, `implementationRef`. Hver rute har nøyaktig én retning. Etterfølgende review- og testbevis refererer til ruten uten å endre den. |
| `BindingUse` | `id`, `sourceEndpoints[]`, `targetEndpoints[]`, `property`, `disposition` | `existingBindingRef`, `registryRuleRef`, `implementationRef`, `parametersRef`, `rationale`. `disposition=proposed\|selected\|excluded`. Valgt kobling er ikke i seg selv godkjent; utelatelse krever begrunnelse og kan ha tom målliste. |
| `EndpointRef` | `modelAlias`, `graphKind`, `nodeId` | `sourceLocator`, `linkId`, `scopeId`. Alias og node-ID må peke på samme innleste modell; ekstra lokatorer kontrolleres, ikke brukes som alternativ fallback. |
| `ScopeDeclaration` | `sourceEndpointRefs[]`, `targetEndpointRefs[]`, `excludedEndpointRefs[]` | Beskriver mappingens avtalte omfang. Utelatelser forsvinner ikke fra totalrapporten. |
| `ContextRequirement` | `key`, `type`, `scopeId`, `sourceKind`, `required` | `sourceEndpointRef` eller en navngitt kjøringsparameter. `sourceKind=record\|execution-context`. Mappingpakken inneholder krav, ikke person- eller hendelsesverdier. |
| `AssemblySpec` | `mode`, `groupKeys[]`, `orderPolicy`, `missingPolicy`, `conflictPolicy`, `outputCardinality` | `mode=one-to-one\|split\|merge\|many-to-many`. Standard refusjon ved flertydighet. Dette beskriver krav; kjøring krever støttet adapter. |
| `MappingPlan` | `schemaVersion`, `id`, `mappingRevisionLock`, `routeId`, `direction`, `modelLocks[]`, `ruleLocks[]`, `implementationRef`, `contextContractRef`, `inputConstraints`, `outputContracts[]`, `lossPolicy`, `assessment` | Genereres og verifiseres av kjernen. En innsendt plan må reproduseres; klientens `ready`-påstand godtas ikke. |
| `ReviewEvidence` | `id`, `subjectLock`, `scope`, `direction`, `decisionDocumentRef`, `receiptRef` | Ekstern tillitsforankring følger dagens review-prosess. En medfølgende digest er bare byteidentitet. |
| `TestEvidence` | `id`, `planLock`, `direction`, `caseIds[]`, `checks[]`, `fixtureLocks[]`, `contextLocks[]` | Valideringsstatus er `passed\|failed\|unavailable\|not-run`. Ingen test er klinisk godkjenning. |
| `RunReceipt` | `id`, `planLock`, `direction`, `inputLocks[]`, `contextLock`, `status`, `outputs[]`, `trace`, `report` | `status=review\|blocked`. Native output og eksisterende underliggende kvitteringer bevares. Blokkering gir ingen eksporterbar målressurs. |

Felles `Lock` inneholder dokument-ID, dokumentversjon der den finnes, og SHA-256 av originalbyte. FHIR-release, SDC-pakkeversjon, Questionnaire-forretningsversjon, RM-versjon, template-revisjon, mappingversjon og schemaversjon er separate felt og kan ikke erstatte hverandre. `ClinicalSample` beholder i tillegg den eksisterende koblingen via `modelId`, `modelVersion` og `clinicalSha256`.

Alle dokumentreferanser som heter `documentRef`, `revisionRef` eller inngår i en låst modell-/regelreferanse, inneholder minst `{id, sha256}`. ID alene er ikke en lås. `derivation` er `imported-definition`, `generated-definition` eller `instance-observed`. Et utkast kan angi manglende opplysninger, men det må kompletteres før tilhørende rute kvalifiseres for kjøring.

Revisjonslåsen beregnes over de eksakte lagrede UTF-8-bytene i revisjonsdokumentet. Modellreferansene binder dokumentdigestene. Review, testkvitteringer og tilbaketrekking legges i en separat evidensindeks som peker på revisjonslåsen, rute og eventuell planlås. Nye testresultater endrer dermed ikke revisjonen de tester. Testbevis inneholder bare låser til separate fixtures og kontekstfiler; faktiske svar lastes opp på nytt for reproduksjon. Tilbaketrekking er et separat `RetirementEvidence {subjectLock, direction, scope, reason, evidenceRef}` og gir avledet tilstand, ikke mutasjon av den frosne mappingen.

`MappingPlan.assessment` inneholder `executionStatus`, `blockers[]`, `requiredContextKeys[]` og dekning per retning og dimensjon. Status og dekning beregnes av kjernen. En plan som er klar teknisk kan fortsatt kreve kontekst ved den konkrete kjøringen. Manglende adapter gir et blokkert kontrollresultat uten MappingPlan, siden en gyldig plan krever en implementasjonsreferanse.

`implementationRef` viser til navngitt implementasjon, versjon og policy i kjernens kapabilitetsregister. Den kan ikke være JavaScript, Python, vilkårlig FHIRPath eller en brukerlevert URL. Parametere valideres etter adapterens lukkede schema. Dagens precondition-tekst blir ikke automatisk kjørbar logikk.

Eksisterende `Binding` støtter allerede flere `sourceRefs` og `targetRefs` innen én ModelPackage og skal brukes der. `BindingUse` tilfører kvalifiserte modellalias og referanser når en rute omfatter flere pakker. `excluded` er en dekningsbeslutning, ikke en kjørbar Binding uten mål. Eksisterende `MappingRegistry.Rule` er kilden til klassifikasjoner, betingelser, tap og reversibilitet; disse skal ikke ha en konkurrerende kopi i UI-modellen.

Kjernen bruker `Bridge.selectRule(registry, new Bridge.Selector(direction, sourceType, targetType, property), verifiedPreconditions)` for eksisterende regelvalg. `Bridge.assess` beholder betydningen planlegging og blir ikke et synonym for datakonvertering. Review-only-referanser og UI-forslag blir ikke kjørbare ved registrering i Workspace.

**6. Invarianter og versjonering**

1. For `forward` er alle kildemodeller templates og alle målmodeller Questionnaires. For `reverse` er dette omvendt. Begge lister er ikke-tomme før revisjonen fryses. Bindinger arver rutens retning og må stemme med referert Binding og Rule. `pairedRouteId` må være gjensidig, med motsatt retning og ombyttede modellalias i samme revisjon.
2. Alle modellalias, rute-ID-er og binding-ID-er er unike i revisjonen. Interne dokumentreferanser må løses i pakken. Forgjengerlåser, adapterreferanser og låser til separat testevidens er eksterne avhengigheter; manglende grunnlag gir uverifisert/blokkert tilstand der det kreves. Ingen referanse utløser nettverkskall.
3. Endepunkter bindes til modellalias og lokale stabile ID-er. Lik `linkId` i to forskjellige Questionnaires er tillatt og må ikke gi kollisjon.
4. Maksimalt én aktiv skriver til samme målfelt i samme målforekomst og kontekst. Sammenslåing krever én eksplisitt merge-operasjon. «Siste regel vinner» er ikke tillatt.
5. Forekomster identifiseres innen foreldrekjeden. Samme klokkeslett er ikke tilstrekkelig hendelsesidentitet. Sammenkobling av uavhengige rapporter etter arrayindeks er ikke tillatt.
6. Enheter, koder, fraværstilstander og tidsverdier endres bare gjennom en implementert, testet policy. Første leveranse gjenbruker eksisterende begrensninger og åpner ingen generell enhetskonvertering.
7. Obligatoriske målkrav må dekkes av kildedata eller eksplisitt kjøringskontekst. Kliniske verdier kan ikke oppfinnes som defaults.
8. Endring av modellbyte, regel, retning, kontekstkontrakt, adapter eller scope lager en ny revisjon og ugyldiggjør berørte kjøreplaner og bevis. Historikken beholdes; gammel review arves ikke automatisk.
9. En `frozen` revisjon endres aldri på stedet. Endring oppretter et nytt utkast med `previousRevisionLock`. Metadata som gjelder tilbaketrekking, registreres som separat evidens.
10. Importerte påstander om godkjenning eller kjørbarhet må verifiseres på nytt. Lokal filimport kan ikke bevise at en ekstern godkjenning fortsatt gjelder; dette vises som uverifisert når tillitsgrunnlaget mangler.
11. Dersom scope er en delmengde, vises både dekning innen avtalt scope og udekket innhold i hele kilde-/målmodellen. Delmengder kan ikke brukes til å skjule tap.
12. Endring av schema skjer med ny eksplisitt versjon. Eksisterende 0.1.0-, 0.2.0- og 0.3.0-kontrakter beholdes. Ingen implicit migrering eller nedgradering.

**7. Retningsregistrering og tilstand i UI**

Ved opprettelse velger brukeren «TP → QR», «QR → TP» eller «Begge». Valget lagres som ønskede retninger. «Begge» oppretter to utkast; det inverterer ikke den første regelen.

For hver retning viser arbeidsflaten fire uavhengige forhold:

| Forhold | Tilstander | Beregning |
|---|---|---|
| Ønsket | Ja/nei | Brukerens registrering |
| Review | Utkast, foreslått, uverifisert, verifisert review, avvist | Eksisterende beslutninger og verifisering, med uttrykkelig scope |
| Teknisk kjøring | Mangler implementasjon, blokkert, klar for syntetisk prøve | Kjernens kontroll av adapter, modellåser, dekning og kontekstkrav |
| Returtest | Ikke kjørt, bestått for oppgitt scope, feilet, utilgjengelig | Test på faktiske målressurser og låst tilleggskontekst |

Registreringsmerket viser «Framover registrert», «Bakover registrert» eller «Begge registrert», også når kjøring er blokkert. Et separat kapabilitetsmerke viser «Enveis framover», «Enveis bakover», «Toveis innen valgt omfang», «Delvis toveis» eller «Ikke kjørbar». En feil sletter ikke registrert retning. Et bestått felt gir ikke et toveis-merke til hele mappingsettet; bare felles, verifisert scope for de to rutene kan vises som toveis. Review og returtest beholder egne statusfelt.

Et hypotetisk gjennomsnitt av tre målinger er et eksempel på framovertransformasjon med tap. Det registreres som enveis inntil en separat returregel finnes. En returregel som lager én måling fra gjennomsnittet er ikke tapsfri rekonstruering av de tre opprinnelige målingene. Denne typen aggregering er ikke en eksisterende generell kapabilitet i prosjektet.

**8. Brukerflyt i eksisterende workbench**

| Steg | Brukerhandling | Systemets handling og gjenbruk |
|---|---|---|
| 1. Start | Velg «Opprett mappingsett» i Workbench eller «Bruk i mapping» fra Model library. | Gjenbruk dagens shell og Import-dialog. Sett mappingtilstanden i den aktive Workspace. |
| 2. Velg modeller | Velg/importer templates og Questionnaires, eller «Opprett Questionnaire». | Inspiser eksakte byte og oppgitte releases. Vis kjent/ukjent revisjon, avhengigheter og leserstøtte. To kjente modeller utløser ikke generering av en ny motpart. |
| 3. Angi retning og scope | Velg retninger, aktuelle modeller og omfang. | Opprett ruter og vis nødvendige kontekstfelt. Manglende returstøtte blir synlig umiddelbart. |
| 4. Map felter | Velg felt i trærne, legg til kobling og inspiser datatype, scope, kardinalitet, kode og enhet. | Utvid Mapping og inspektøren. Søk og filtrering fungerer som i dag. Ekstra endepunkter vises i en liste i inspektøren. |
| 5. Vurder betydning | Åpne «Vurder kobling» i Semantic review med valgt par. | Overfør originalbyte og låser. Gjenbruk discovery og review der støttet; vis blokkering ved ikke-støttet kombinasjon. Generert R4-Q kan brukes som eksplisitt input når kvalifisert. |
| 6. Kontroller plan | Velg «Kontroller framover» eller «Kontroller bakover». | Kjerne lager en retningsbestemt plan, kontrollerer nødvendige strukturer og viser udekkede felter og implementasjoner. |
| 7. Prøvekjør | Last inn syntetisk rapport/QR og nødvendig kontekst, velg rute. | Kjør bare støttet adapter. Vis resultat, opprinnelse, forekomster og avvik i eksisterende Report og Source & target. |
| 8. Test retur | Velg retning i Round trip og kjør mot faktisk forrige mål. | Skille mellom definisjonstest og instanstest. Sammenlign avtalt innhold; rapporter ekstra kontekst og tap. |
| 9. Lagre | Eksporter mappingpakke, eventuelt bevis og separate testresultater. | Gjenbruk Files og nedlasting av originalstrenger. Svar er ikke inkludert i mappingpakken. |
| 10. Gjenåpne/revider | Importer mappingpakke eller lag ny revisjon. | Kontroller alle referanser og byte, gjenåpne redigerbare forslag og marker bevis som må verifiseres på nytt. |

Bytte mellom faner eller til Semantic review bevarer samme utkast og modellvalg. Bytte av aktiv rute eller retning ugyldiggjør de avhengige prøvekjøringene, svarene og eksportlenkene, men beholder øvrige registrerte ruter. Før et faktisk modellbytte tilbys lagring av endringer som bare finnes i minnet. Feilet import bevarer dagens økt. Etter vellykket modellbytte fjernes gamle svar, mål, planer og eksportlenker. Et sent svar må kontrolleres mot økt-ID, rute-ID, retning og revisjonslås før det vises.

Retning skal vises med tekst og pil, ikke bare farge. Alle valg skal kunne gjøres med tastatur; drag-and-drop kan være et tillegg. Kilde og mål kan bytte plass i visningen, men det endrer aldri lagret retning eller regelidentitet.

**9. Flere templates og Questionnaires**

Registreringsmodellen skal støtte flere ruter og flere modellalias fra første versjon. Én template kan være knyttet til flere Questionnaires uten at alle inngår i samme kjøring. Dette er forskjellig fra en rute som faktisk samler flere rapporter til ett svar.

N:M-kjøring krever `AssemblySpec` med eksplisitt gruppering etter person og klinisk hendelse, krav til tidskontekst, kildemultiplikitet, konfliktregler og målforekomster. Samme pasient er ikke alene tilstrekkelig join-nøkkel. Et svar kan inneholde opplysninger om flere nærstående når modellen uttrykkelig skiller deres scope og respondent.

Hver QuestionnaireResponse tilhører én eksakt Questionnaire-revisjon. Det kan opprettes flere svar på samme skjema for forskjellige hendelser. Hver utgående COMPOSITION bygges mot sin bestemte template. Ingen sammensatt «QR for alle Questionnaires» eller implisitt oppdatering av eksisterende COMPOSITION skal genereres.

Hele ruten valideres før mål tilbys for eksport. Hvis én nødvendig utgang feiler, returneres ingen eksporterbare mål for den ruten. Uavhengige ruter kan kjøres separat. N:M-registrering må vise «Mangler implementasjon» inntil en adapter med eksplisitt sammensetting er implementert og testet.

**10. Kjøremotor og interne operasjoner**

Implementeringen beholder `POST /api/v1/run`, dagens kø og `Reply { result, target, explanation }`. Følgende operasjoner er lagt til i den eksisterende workeren:

| Operasjon | Input i `source` | Resultat |
|---|---|---|
| `mapping-inspect` | Mappingpakke som eksakt JSON-streng | Struktur-, referanse- og modellkontroll; tilgjengelige ruter og kapabiliteter. Tomt `target`. |
| `mapping-observe` | Syntetisk COMPOSITION som eksakt JSON-streng | Midlertidig, verdifri forekomststruktur med `instance-observed` og uløst modell. Tomt `target`; ingen automatisk generering fra instansverdier. |
| `mapping-plan` | Pakke og valgt rute i et versjonert request-dokument | Reproduserbar MappingPlan eller blokkert kontrollresultat uten plan. Ingen native mål. |
| `mapping-run` | Pakke, plan, valgt rute, eksakte syntetiske instanser og kontekst i request-dokument | RunReceipt med utgangslåser i result. Verifiserte målbyte leveres i target. |
| `mapping-roundtrip` | Pakke, to planlåser, eksakte testinnganger og kontekst for begge retninger | Separate kjøringskvitteringer og sammenligning av oppgitt scope. |

Ytre kommando har bare `op` og `source`. Det indre request-dokumentet har egne lukkede schemas og størrelsesgrenser. Dette bevarer dagens flate kommandokontrakt; det gir ikke fri adgang til nestede operasjoner eller kode.

Request for planlegging og kjøring angir eksplisitt gyldig kalenderdato og modus. Planen låser releases og policyversjoner. Kjøring og returtest kontrollerer at disse valgene stemmer med planene og tar dem med i kvitteringen. Rapportdato fyller aldri inn klinisk hendelsestid eller authored-tid.

Tomt `target` betyr fortsatt at ingen målressurs kan eksporteres. Ved én utgang er `target` den eksakte native målstrengen. For en ny mapping-operasjon med flere utganger er `target` et versjonert `MappingTargetPackage`-dokument med `schemaVersion`, `kind`, `outputs[]` og én post per mål med `outputId`, `alias`, `format`, `content` og `sha256`. `outputId` er unik per utgang og bindes til riktig hendelses-/forekomstgruppe i sporet; modellalias og like målbyte alene identifiserer ikke en utgang. `result` inneholder `targetKind` (`native` eller `mapping-package`), digest for hele target-strengen og utgangslåser med de samme output-ID-ene. Files kontrollerer kvitteringen, hele pakken og alle mål før samlet eller enkeltvis eksport. En feil i én nødvendig utgang sperrer måluttak for hele ruten. Rapporten kan fortsatt lastes ned som evidens. Denne målkontrakten gjelder bare de nye mapping-operasjonene; dagens kommandoer og native formater endres ikke. HTTP 200 er fortsatt ikke en konverteringstillatelse.

Foreslåtte grenser: 1–8 templates, 1–8 Questionnaires, maksimalt 16 ruter og 512 bindinger per pakke, innen samlet 6 MiB request/reply. JSON-definisjoner beholder dagens 256 KiB-grense; native lesere beholder sine strengere egne grenser og valgfrie 1 MiB-innganger. Mapping- og request-dokumenter må avvises ved overskridelse, aldri trunkeres. Disse grensene må testes før de låses i schema og kan gi lavere faktisk kapasitet enn antallet modeller antyder.

Foreslåtte nye diagnostikkoder: `MODEL_REVISION_MISMATCH`, `DIRECTION_NOT_REGISTERED`, `MAPPING_IMPLEMENTATION_UNAVAILABLE`, `TARGET_WRITER_CONFLICT`, `CONTEXT_REQUIRED`, `ASSEMBLY_AMBIGUOUS`, `STALE_MAPPING_PLAN` og `ROUNDTRIP_SCOPE_MISMATCH`. Eksisterende diagnostikk fra underliggende kjerner beholdes i kvitteringen. Ingen feilmelding skal inneholde kliniske svarverdier.

Det eksisterende konverteringsvarselet fra `contracts/conversion-warning.json` skal følge alle nye resultater som forsøker konvertering på tvers av standardene, også blokkerte resultater. Det holdes adskilt fra native ressurs, tapstall og valideringsstatus.

**11. Validering og returtest**

Kontrollene skilles i rapporten:

| Nivå | Kontroll |
|---|---|
| Pakke | Schema, støttet versjon, unike ID-er, låser og referanser |
| Mapping | Riktig retning, entydige skrivere, datatyper, scope, kardinalitet, kode-/enhetsregler og adapterkapabilitet |
| FHIR | Valgt release, Questionnaire–QuestionnaireResponse-samsvar, betingelser, svarbegrensninger og eksplisitt valgte profiler |
| openEHR | RM-struktur, template-krav, nødvendige metadata, forekomster og kontekst |
| Innhold | Klinisk betydning, manglende data, presisjon, separate hendelser og dokumenterte tap |
| Retur | Faktiske data gjennom begge ruter, etter valgt sammenligningskontrakt |

En standardvalidator som ikke er tilgjengelig, gir `unavailable`, ikke `passed`. Hver adapter angir hvilke kontroller som er obligatoriske for målutlevering; en manglende obligatorisk kontroll blokkerer eksport. Valgfri, uavhengig validering kan stå som utilgjengelig på et tydelig merket review-utkast. Teknisk gjennomført konvertering og uavhengig validering vises separat. Eksisterende in-progress QR fra Form preview skal aldri automatisk få `completed` for å passe inn i en adapter som bare støtter fullførte testdata.

Returkontrakten angir startretning, inkluderte felt, kontekst som må beholdes separat, sammenligningsregler for desimaler, kodeidentitet, rekkefølge og tidspresisjon. `forward→reverse` og `reverse→forward` rapporteres hver for seg. Hvis begge hevdes, må begge testes. Et bestått resultat gjelder bare oppgitt scope og forutsetninger, ikke automatisk alle kildens data eller klinisk ekvivalens.

**12. Konkret registrering med eksisterende testavtale**

Bruk `examples/data/measurements/mapping.json` som første implementeringsreferanse. Den eksisterende avtalen heter `synthetic-measurements`, versjon `1.0.0`, og forblir `test-only` med `approval=unapproved`.

| Registrering | Verdi |
|---|---|
| Template | `bridge-draft-8bfaf4238cd722a5.v0`, OPT XML-v1, RM 1.1.0 |
| Questionnaire | `https://example.org/fhir/Questionnaire/measurement-notes\|1.0.0`, FHIR 4.0.1 |
| Framoverrute | Eksisterende låst COMPOSITION → QR-implementasjon |
| Bakoverrute | Eksisterende låst QR → COMPOSITION-implementasjon |
| Høyde | `linkId=height` ↔ eksisterende DV_QUANTITY-sti i avtalen; bare dens tillatte cm-domene |
| Grupper | Gjentatt `reading` og gjentatte `remark` bevarer rekkefølge innen riktig forelder |
| Kontekst | Eksisterende instance-context-kontrakt, inkludert separate authored- og hendelsestidspunkter |
| Visning | «Begge retninger, syntetisk testavtale; klinisk godkjenning mangler» |

Arbeidsflaten skal kunne registrere bare framoverruten for samme avtale, og da nekte bakoverkjøring selv om den underliggende adapteren teknisk kan begge deler. Å endre enheten eller et modellfelt oppretter en ny foreslått revisjon og mister den eksisterende kjøreberettigelsen. Det blir ikke en ny tillatt DataPlan-avtale gjennom UI-et.

**13. Akseptansekriterier**

| ID | Gitt/når | Forventet resultat |
|---|---|---|
| A01 | To kjente definisjoner velges. | Mapping åpnes uten å erstatte noen av dem med generert motpart. Originalbyte beholdes. |
| A02 | Bare `forward` er registrert, og reverse sendes direkte til API. | Kjernen avviser med retningsfeil. UI-kontroll alene er utilstrekkelig. |
| A03 | Brukeren velger «Begge». | To selvstendige utkast opprettes. Ingen invers transformasjon eller review arves. |
| A04 | Ett felt kan gå begge veier, et annet bare framover. | Sett vises som delvis toveis, med feltdekning per retning. |
| A05 | Et kjent template-ID får endrede byte. | Konflikt/ny revisjon vises; tidligere plan og evidens brukes ikke. |
| A06 | Bare en rapportinstans foreligger. | Instansavledet utkast merkes; ukjente kardinaliteter/defaults påstås ikke kjent. Ustøttet lesing blokkeres. |
| A07 | To Questionnaires har samme `linkId`. | Modellalias skiller endepunktene uten kollisjon. |
| A08 | To uavhengige rapporter har like tidspunkt eller forskjellig pasientkontekst. | Ingen automatisk join; manglende/konflikterende scope blokkerer. |
| A09 | Gjentatt gruppe inneholder flere svar og noen manglende felt. | Foreldre, rekkefølge, zero/false og eksplisitt fravær bevares etter valgt policy. |
| A10 | Returkonvertering mangler composer eller nødvendig hendelseskontekst. | Mål holdes tilbake og manglende krav navngis uten å finne på metadata. |
| A11 | Lokal review-referanse eller forslag lastes inn. | Den kan inspiseres, men kan ikke alene aktivere datakonvertering. |
| A12 | Mappingpakke eksporteres og gjenåpnes. | Modeller, forslag og retninger gjenopprettes; review og planer revalideres; ingen svar følger med. |
| A13 | Round-trip gjennomføres. | Testen bruker faktisk mål og deklarert kontekst. Endret målverdi oppdages selv om originalkilden finnes i bevispakken. |
| A14 | Adapter/validator mangler eller request overskrider grense. | Tydelig unavailable/refusal, ingen delvis eksporterbar ressurs eller falsk valideringssuksess. |
| A15 | Ny økt åpnes mens et gammelt svar er på vei. | Sent resultat avvises og gamle eksportlenker/svar forblir fjernet. |
| A16 | Framover går bra og bakover feiler. | Framoverstatus beholdes; settet får ikke et fullt toveis-merke. |
| A17 | Konvertering blokkeres. | Kvittering og eksisterende standardvarsel vises, men ingen målressurs tilbys. |
| A18 | Eksisterende workbench-eksempler åpnes etter utvidelsen. | Dagens output, varsler, refusjoner og språkvalg fungerer som før. |
| A19 | Et nytt Questionnaire mangler kanonisk URL eller nødvendig SDC-erklæring. | Utkast kan inspiseres; systemet finner ikke på autoritet eller hevder SDC-konformitet. |
| A20 | In-progress svar sendes til completed-only adapter. | Refusjon med forklaring; status endres ikke automatisk. |
| A21 | Brukeren går fra Mapping til Semantic review og videre til Report. | Samme modellalias, revisjonslås, rute og utkast følger med; ingen ny økt eller omimport. |
| A22 | Brukeren skifter aktiv rute eller retning. | Registreringene beholdes, avhengige prøvekjøringer og eksportlenker ugyldiggjøres, og sene svar fra forrige valg avvises. |
| A23 | Et felt innen én ModelPackage har flere endepunkter. | Eksisterende Binding representerer koblingen; ingen konkurrerende regelmodell opprettes i UI-et. |
| A24 | En N:M-rute leverer flere mål, eller target er tomt. | Alle mål krever verifisert MappingTargetPackage og kvittering. Ulike hendelser beholder egne output-ID-er selv ved like målbyte. Ombyttet eller manglende utgang oppdages. Tomt target gir aldri måluttak. |
| A25 | Nytt schema eller kontraktfelt legges til. | Prosjektets eksisterende kodegenerator, schema-/Java-kontroller og tester dekker det i samme bygge- og CI-løp. |

**14. Implementeringsrekkefølge og berørte områder**

| Leveranse | Innhold | Berørte eksisterende områder |
|---|---|---|
| 1. Registrering og integrasjon | Modellpar/settsesjon, retninger, bindingreferanser, import/eksport og gjenåpning. | `main.tsx`, `workspace.ts`, `Mapping.tsx`, `panels.tsx`, review-komponentene og nye orkestreringsschemas. |
| 2. Kontroll og eksisterende prøvekjøring | Nye worker-operasjoner, kapabilitetskontroll, ruteplan, adapter til de låste testavtalene og instansrapport. | `api.ts`, `Workbench.java`, `serve.py`, eksisterende ClinicalData/DataPlan og rapportvisning. |
| 3. Ukjente modeller og mål som opprettes | Veiledet import, deklarert kildemodell, eksisterende generatorer, identitetsfastsetting og nye modellpar. | Eksisterende readers, ModelDialog, canonical/scoped kontrakter og review. Generaliserte nye dataruter leveres som separate adaptere. |
| 4. Flere-til-flere og bredere retur | Implementerte assembly-adaptere, separate outputkontrakter og full instans-round-trip for valgte nye modeller. | Ny orkestrering over eksisterende kjerne og utvidede syntetiske testsett. |

Alle fire kombinasjoner av kjent/ukjent kilde og kjent/nytt mål skal være synlige i arbeidsflyten. Registrering av en kombinasjon er ikke et løfte om at alle formater og alle kliniske modeller kan kjøres. Kapabilitetstabellen skal vise konkret hva som er tilgjengelig, planlagt eller blokkert.

Nye schemas bruker Draft 2020-12, lokale `$defs` og lukkede objekter som de øvrige prosjektkontraktene. Dokumenttypene registreres i `scripts/check-schemas.py`, `scripts/generate-contracts.py`, `SchemaChecks.java` og `Bridge.validate`; Java-, TypeScript- og .NET-kontrakter genereres i eksisterende `contracts/`. Eventuell støtte som generatoren trenger, legges i samme generator. Nye adaptere får versjonerte policyer og positive/negative eksempler. Ikke fjern DataPlan-låser eller endre legacy-schemaenes begrensninger for å få en generell mapping til å passere.

Implementeringen bruker `python3 scripts/generate-contracts.py --check`, `python3 scripts/check-schemas.py -v`, `python3 scripts/core.py test`, kontrakttestene for de tre språkene, worker-testene gjennom `web/server/test_server.py`, web-bygget og de eksisterende nettlesertestene. Review-, round-trip- og nye mappingtilfeller inngår i prosjektets eksisterende workbench-workflow i `.github/workflows/workbench.yml`. Endringer i konverteringsveier følger også warning-testene og relevante native validatorprosedyrer i AGENTS.md. Utførte kontroller og avgrensninger dokumenteres i [implementasjonskontrollene](../research/workbench-mapping-validation.md).

**15. Prosjekttilhørighet og leveranse**

Denne spesifikasjonen inngår i prosjektets `docs/specifications/workbench-mapping.md`. [ADR 0035](../adr/0035-integrated-workbench-mapping.md) beskriver videreføringen av [ADR 0012](../adr/0012-local-workbench.md). Arbeidet spores som WBMAP-1 til WBMAP-4 i [roadmapen](../architecture/roadmap.md), og [PROJECT_STATUS](../../PROJECT_STATUS.md) skiller implementert funksjonalitet fra fortsatt utilgjengelige adaptere. Funksjonen følger samme repository, byggeprosess, versjonering, testkrav og leveranseløp som resten av Bridge.

Implementeringen bruker de eksisterende syntetiske Measurement notes- og Medicines-avtalene som ende-til-ende-prøver: registrer enveis, registrer begge retninger, gjenåpne pakken, prøvekjør og vis separat returtest. En eksplisitt batch av disse parene kontrollerer flere innganger og mål. Nye kliniske modeller og generelle split/merge-adaptere krever fortsatt egne implementasjoner og kontroller.
