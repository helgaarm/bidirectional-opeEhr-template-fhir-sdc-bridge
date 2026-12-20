# Mellommodellen 0.3.0 – fra openEHR til FHIR SDC og tilbake

En pasient svarer **nei** på spørsmål om et tidligere symptom hos seg selv. Pasienten holder tilbake svaret om én slektning. En annen slektning er registrert uten detaljer. Hvordan kan mottakeren skille de tre opplysningene etter at de har gått fra journal til skjema og tilbake?

Broen bruker en felles klinisk beskrivelse for å holde rede på **hvem opplysningen gjelder, hvem som svarer, tidspunktet og hva svaret betyr**. I denne veiledningen kan du følge ett svar gjennom begge formatene og se hva som skjer når en opplysning mangler.

> [!IMPORTANT]
> Alle eksemplene er syntetiske. De viser avgrensede forsøk med openEHR og HL7 FHIR R4. Broen er ikke beregnet som medisinsk utstyr. Konvertering kan endre eller utelate informasjon. Kontroller alltid resultatet mot kilden før bruk.

**Les etter behov** · [To nivåer](#to-nivåer) · [Slik leser du modellen](#slik-leser-du-modellen) · [Familiehistorikk](#familiehistorikk) · [Kroppsvekt](#kroppsvekt) · [Skjemadefinisjoner](#skjemadefinisjoner) · [Prøv selv](#prøv-selv)

## To nivåer

Tenk på forskjellen mellom å lage et skjema og å fylle det ut. Modellen beskriver hva det skal være mulig å registrere. En forekomst er én konkret registrering, for eksempel svaret om en bestemt slektning.

| Spørsmål | openEHR | Mellommodellen | FHIR SDC |
|---|---|---|---|
| Hva kan registreres? | En operasjonell mal (`OPT`) beskriver hvordan kliniske byggesteiner, kalt arketyper, er satt sammen og avgrenset. | `ClinicalModel` definerer kliniske felt, regler og eventuell skjemavisning. | `Questionnaire` beskriver spørsmål, grupper og skjemaregler. |
| Hva ble registrert? | En `COMPOSITION` samler journalopplysninger med kontekst. | `ClinicalSample` inneholder konkrete forekomster knyttet til en bestemt modellversjon. | `QuestionnaireResponse` inneholder svarene på et bestemt skjema. |

**Følg samme rad i tabellen.** Fra en mal kan broen lage et utkast til et spørreskjema. For å lage et utfylt svar trenger den også registrerte data. Et obligatorisk ja/nei-spørsmål gir ingen grunn til å fylle inn «nei».

**Når en konvertering starter**, leser broen kildens struktur og bruker avtalte koblinger til å finne de kliniske feltene. Den kontrollerer sammenhengene i midten før den skriver et utkast i målformatet. Det gir et eget sted å oppdage at et svar gjelder feil person, at en enhet er ugyldig eller at et tidspunkt mangler. Hvilke feil som kan oppdages, avhenger av reglene for akkurat dette skjemaet.

SDC står for *Structured Data Capture*. Det er HL7s veiledning for strukturert datainnsamling med FHIR. `ClinicalModel` og `ClinicalSample` er prosjektets egne, standarduavhengige formater. **0.3.0 er versjonen av disse formatene.** Familiehistorikken har i tillegg sin egen modellversjon `1.0.0`, mens måleserien har `2.0.0`.

## Slik leser du modellen

Et klinisk felt defineres én gang. Når feltet brukes for flere personer eller ved flere målinger, får hver registrering en egen identitet. Slik kan broen skille «kroppsvekt» som begrep fra «vekten som ble registrert under måling nummer to».

### UML-klassediagram

Diagrammet viser et utvalg av klassene. En fylt rombe betyr «består av». `0..1` betyr null eller én, og `1..64` betyr fra én til 64. Grensene i diagrammet er tekniske grenser for formatet. Hver klinisk modell kan ha strengere regler.

```mermaid
classDiagram
    direction LR
    class ClinicalModel {
        id
        version
    }
    class ClinicalSample {
        modelId
        modelVersion
        clinicalSha256
    }
    class CareNode {
        id
        kind
        scopeId
        occurs
    }
    class CareOccurrence {
        id
        clinicalId
        parentId
    }
    class CareScope {
        requires
        effective
        recorded
    }
    class CareContext {
        eventId
        subjectId
        effective
        recorded
    }
    ClinicalSample ..> ClinicalModel : viser til en versjon
    ClinicalModel *-- CareNode : 1..64
    ClinicalSample *-- CareOccurrence : 0..1024
    CareOccurrence ..> CareNode : clinicalId
    CareNode *-- CareScope : 0..1
    CareOccurrence *-- CareContext : 0..1
```

| Begrep | Slik leser du det i en registrering |
|---|---|
| `CareNode` og `clinicalId` | Hvilken definisjon gjelder? Både første og andre vektverdi peker på samme felt, `mass`. |
| `CareOccurrence` og `parentId` | Hvilken konkret gruppe hører verdien til? `weight-b` peker på `reading-b`. I selve definisjonen peker `parentId` i stedet på gruppens definisjon, `reading`. |
| `CareScope` og `CareContext` | En gruppe kan bestemme hvilke opplysninger som må følge med. Hver måling har en egen hendelse med tidspunkt og en henvisning til pasienten. Vektfeltet arver denne konteksten gjennom gruppen. |
| `clinicalSha256` | Et digitalt fingeravtrykk av den kliniske definisjonen. Det hjelper broen å oppdage at reglene er endret. Det kan ikke bekrefte pasientens identitet eller at reglene er faglig godkjent. |

**Spørsmålstekst og klinisk betydning kan endres hver for seg.** Den nynorske [målemodellen](../../examples/clinical-models/paired-measurements.json) har et klinisk felt `mass` og et skjemafelt `weight` med teksten «Kva vekt vart målt?». Listen `bindings` kobler dem sammen. Det kliniske fingeravtrykket kan være uendret selv om ordlyden endres. Derfor må også den faktisk brukte skjemaversjonen kontrolleres.

### Hva må følge med?

En del av betydningen ligger utenfor selve svarfilen. I familieeksemplet bruker broen tre typer tilleggsinformasjon.

| Følger med | Hva den avklarer | Eksempel fra prosjektet |
|---|---|---|
| **Koblingsfil** (manifest) | Hvilket felt i hvilket skjema eller hvilken mal svarer til hvilket klinisk felt? Hva betyr en lokal markør? | [FHIR](../../examples/absence-manifests/sdc.json) og [openEHR](../../examples/absence-manifests/opt.json) |
| **Kontekst for hver forekomst** | Hvilken person, hendelse og dato hører hvert svar til? Filen gir ingen fasit på selve svaret. | [Skjemasvar](../../examples/absence-contexts/sdc.json) og [journaloppføring](../../examples/absence-contexts/composition.json) |
| **Opplysninger for journalføringen** | Hvem er indekspasienten, hvem står som ansvarlig for oppføringen, og hva er starttid, språk og øvrige journalopplysninger? | [Felles kjøringsfil](../../examples/absence-execution/family-history.json) |

Broen kontrollerer at filene hører sammen. En feil kobling kan likevel passere de tekniske kontrollene. I [en egen test](../research/independent-family-review.md) kunne samme svarfil knyttes til ulike slektninger ved å endre konteksten.

## Familiehistorikk

**Hvem svarer, og hvem gjelder det?** Pasienten, med testidentifikatoren `index`, svarer på alle spørsmålene. Det første gjelder pasienten selv. De andre gjelder slektning A og B. Spørsmålene har samme engelske tekst, «Prior symptom». Det er koblingen til riktig person og hendelse som skiller dem.

[Se den kliniske definisjonen](../../examples/clinical-models/family-history.json) · [Se det registrerte intervjuet](../../examples/clinical-samples/family-history.json)

### Fra openEHR til FHIR

I dette forsøket ligger familiehistorikken i en `EVALUATION`, en struktur for vurderinger i journaloppføringen `COMPOSITION`. Les tabellen fra venstre mot høyre. `at0003` og de andre `at`-kodene er lokale identifikatorer i denne malen. FHIR-kolonnen viser spørsmålets `linkId` og verdien i `answer.valueBoolean`.

| openEHR i denne malen | Betydning i `ClinicalSample` | FHIR `QuestionnaireResponse` |
|---|---|---|
| `at0003` har `DV_BOOLEAN` med verdien `false`. | Pasienten har svart **nei** om seg selv. Feltet `personal` har `booleanValue: false`. | `history → personal` har `false`. |
| Første `at0004` har markøren `at0007` satt til `true`. | Slektning A, 1. mai 2024. Detaljene finnes, og svaret om symptomet er **tilbakeholdt**. | Første `family → bridge-reason-1` har `true`. |
| Andre `at0004` har markøren `at0006` satt til `true`. | Slektning B, 1. juni 2023. Personen og hendelsen finnes, men **detaljsamlingen mangler**. | Andre `family → bridge-absent` har `true`. |

Det er lett å lese de to siste `true`-verdiene som «ja, har hatt symptomet». Begge markerer en **tilstand ved svaret**. Et faktisk ja eller nei om en slektning ville stått i `related` i FHIR og `at0005` i openEHR.

### Fra FHIR tilbake til openEHR

Følg slektning A baklengs gjennom tabellen.

1. Broen finner `bridge-reason-1 = true` i den første `family`-gruppen. Den kontrollerer at bare ett svaralternativ er valgt.
2. Koblingsfilen angir at markøren betyr `withheld`. Konteksten knytter gruppen til slektning A og datoen 1. mai 2024. Pasienten står fortsatt som den som svarte.
3. Broen oppretter en forekomst av feltet `related` under `family-a`.
4. Broen skriver markøren `at0007` i den første gruppen `at0004` i journalutkastet. Den bruker de kontrollerte opplysningene for journalføringen til å bygge resten av `COMPOSITION`.

Slik ser raden fra trinn 3 ut i den nøytrale registreringen.

```json
{
  "id": "statement",
  "clinicalId": "related",
  "parentId": "family-a",
  "absentReason": {
    "system": "urn:example:synthetic-absence",
    "version": "1",
    "code": "withheld"
  }
}
```

Slektning B har derimot `collectionPresent: false`. Da skal gruppen stå igjen uten en underliggende `related`-rad i mellommodellen. Å opprette en slik rad med `false` ville innført et negativt svar som pasienten aldri ga.

### UML-sekvensdiagram for begge retninger

Diagrammet viser hvordan de to overføringene kontrolleres. Pilene beskriver dataflyten i forsøket. Begge retninger krever tilhørende definisjon og kontrollerte tilleggsfiler.

```mermaid
sequenceDiagram
    participant O as openEHR
    participant B as Broen
    participant M as Mellommodellen
    participant F as FHIR R4
    Note over O,F: Fra journal til skjema
    O->>B: OPT og COMPOSITION
    B->>M: Les definisjon, verdier og kontekst
    M-->>B: Kontrollert modell og registrering
    B->>F: Questionnaire og QuestionnaireResponse
    Note over O,F: Fra skjema til journal
    F->>B: Questionnaire og QuestionnaireResponse
    B->>M: Tolk svar i riktig gruppe og kontekst
    M-->>B: Kontrollert modell og registrering
    B->>O: OPT og COMPOSITION
```

I dette forsøket brukes regelen `absence-record/1.0.0` og FHIR-status `in-progress`. Markørene gjelder denne koblingen. De har ingen godkjent oversettelse til en standardisert fraværskode i FHIR eller en `null_flavour` i openEHR. Broen stopper blant annet dersom én slektning har både et klinisk svar og en fraværsmarkør.

[Full fremgangsmåte og kontroller i begge retninger](../mappings/family-composition.md#reproduce-both-transfers)

## Kroppsvekt

**Er to målinger klokken 02.30 en dobbeltregistrering?** Den 27. oktober 2024 har de to første målingene samme lokale klokkeslett. Forskyvningene fra UTC viser at det gikk én time mellom dem. Samler vi målingene etter klokkeslett alene, mister vi en hendelse.

| Hendelse | Målt, `effective.at` | Tilsvarer i UTC | Registrert, `recorded.at` | Klinisk innhold |
|---|---|---|---|---|
| `measure-a` | `02:30+02:00` | 00.30 | `03:00:00+01:00` | `72.500 kg` |
| `measure-b` | `02:30+01:00` | 01.30 | `03:00:01+01:00` | `72540 g` |
| `measure-c` | `02:35+01:00` | 01.35 | `03:00:02+01:00` | Lokal årsak `unknown` |

[Målemodellen](../../examples/clinical-models/paired-measurements.json) tillater to til fire målehendelser. Hver hendelse må ha én registrering for kroppsvekt. Den kan inneholde en mengde eller en tillatt fraværsgrunn. I [dette datasettet](../../examples/clinical-samples/paired-measurements.json) gir tre hendelser derfor seks rader, én gruppe og ett felt per hendelse.

### Følg den første målingen begge veier

| Sted | Hvor finnes verdien? | Hva knytter den til riktig hendelse? |
|---|---|---|
| FHIR R4 | `weight` har et svar av typen `valueQuantity` med verdien `72.500` og enheten `kg`. | Gruppen `occasion` har `item.id = measure-a`. Måletiden følger med i separat kontekst. |
| Mellommodellen | Forekomsten `weight-a` peker på den kliniske definisjonen `mass`. Mengden har `magnitude: "72.500"` og `code: "kg"`. | `parentId: "reading-a"` knytter feltet til gruppen med hendelses-ID `measure-a`, måletid og registreringstid. |
| openEHR | Pilotmalen lagrer målingen i en `OBSERVATION`. En enkelthendelse (`POINT_EVENT`) inneholder verdien som `DV_QUANTITY` med `units = kg` og `precision = 3`. | `POINT_EVENT.time` inneholder måletiden. Konteksten beholder den opprinnelige hendelses-ID-en og registreringstiden. |

**Fra FHIR til openEHR** finner broen hendelsen via ID-en, henter måletiden fra kontrollert kontekst og sjekker mengden mot reglene for kilogram. Deretter skriver den målehendelsen i journalutkastet.

**Fra openEHR til FHIR** leser broen måleverdi, enhet og tidspunkt fra den returnerte journaloppføringen. EHRbase ga tilbake `72.5` med `precision = 3`. Det gjør det mulig å skrive `72.500` i skjemaet igjen, etter kontroll av at tallverdien er uendret. Uten den dokumenterte presisjonen ville `72.5` alene blitt avvist av modellens krav om nøyaktig tre desimaler. Den andre målingen beholdes i gram. Det skjer ingen avrunding eller omregning mellom enheter.

Den tredje hendelsen har ukjent verdi. Her betyr `bridge-reason-1 = true` at den lokale årsaken er `unknown`. I familieeksemplet betydde samme feltnavn `withheld`. **En markør må alltid tolkes sammen med riktig modell og koblingsfil.**

Forsøket laget også to forhåndsvisninger av FHIR `Observation`. Den tredje hendelsen mangler en godkjent kobling til en standardisert fraværsgrunn. Den blir derfor med i skjemasvaret uten å få en egen `Observation`. For å gjenskape alle tre hendelsene trenger vi skjemasvaret og den tilhørende konteksten.

[Se kildeverdiene og kontrollen av målehendelsene](../../validation/pilot/measurement_review.py) · [Les om pilotens egen openEHR-mal](../adr/0034-connected-clinical-models.md)

## Skjemadefinisjoner

Hvordan blir selve spørsmålene utformet før noen har svart? De to eksemplene nedenfor har hvert sitt utgangspunkt. Begge gjelder aktivitet utendørs. De er skrevet uavhengig av hverandre og har forskjellig innhold.

### Fra FHIR Questionnaire til openEHR-mal

I [aktivitetsskjemaet](../../examples/scoped-inputs/independent.json) står det, oversatt til norsk, «Gikk du utendørs?» og «Hvor gikk du?». Det andre spørsmålet blir aktivert når det første er besvart med ja.

| FHIR `linkId` | Klinisk felt | I det genererte OPT-utkastet |
|---|---|---|
| `walking` | `outdoors` | `at0003` med `DV_BOOLEAN` |
| `where` | `location` | `at0004` med `DV_TEXT` |

Broen bruker [koblingen for aktivitet](../../examples/scoped-manifests/independent-sdc.json) og leser `enableWhen` som en regel om når et spørsmål skal være aktivt. Den legger regelen i koblingsfilen som følger OPT-utkastet. Ved retur kan broen gjenskape betingelsen. En applikasjon som bare tar imot OPT-filen, får ikke denne regelen. En egen kontroll må også sjekke om skjemaet håndterer svar på deaktiverte spørsmål riktig.

### Fra openEHR-mal til FHIR Questionnaire

I den [uavhengige malen](../../examples/scoped-inputs/independent.opt) ligger ett obligatorisk ja/nei-felt med identifikatoren `at0042`. [Koblingsfilen](../../examples/scoped-manifests/independent-opt.json) knytter hele feltstien til `outside` og beskriver at opplysningen gjelder pasienten på den oppgitte dagen.

Når man ber om et forslag i klinisk rekkefølge, lager broen et obligatorisk spørsmål med `linkId = outside` og `type = boolean`. Forslaget har ett spørsmål. Å legge til oppfølgingsspørsmålet fra det andre eksemplet ville endret innholdet i modellen.

Den avgrensede regelen `scoped-review/1.0.0` gir utkast til gjennomgang i utvidet modus. Streng modus stopper begge overføringene. Det [uavhengige aktivitetsskjemaet](../mappings/sdc-publication.md) mangler fortsatt utgivers kanoniske URL og regel for versjonssammenligning. De to avvikene gjelder publisering etter SDC-profilen.

[Se overføringskommandoene, kravene og tapsrapportene](../mappings/scoped-review.md#try-a-complete-transfer)

## Prøv selv

### Tre kontrollspørsmål

<details>
<summary>1. Kan vi sette «nei» hvis slektning B er registrert uten detaljer?</summary>

Nei. Personen og hendelsen er registrert, men det finnes ingen forekomst av symptomfeltet. Et negativt svar krever en egen forekomst med verdien `false`.

</details>

<details>
<summary>2. Kan vi slå sammen målingene klokken 02.30?</summary>

Nei. De har ulike hendelses-ID-er og ulike UTC-forskyvninger. Det har gått én time mellom dem. Tidspunktene for registrering er også egne opplysninger.

</details>

<details>
<summary>3. Kan vi stole på at et gyldig skjemasvar gjelder riktig person?</summary>

En formatkontroll kan godta et korrekt oppbygd svar selv om det er koblet til feil slektning. Kontroller både riktig modellversjon, den enkelte forekomsten og hvem som svarte.

</details>

### Kjør kontrollene lokalt

Bruk Python 3.12 og JDK 21 på Linux. Kjør kommandoene fra prosjektets rotmappe. Følg [oppsettet for de låste avhengighetene](milestone5-data.md#prepare-the-local-tools) i den første kodeblokken. Deretter kan du kjøre disse kontrollene uten kontakt med en ekstern tjeneste.

```bash
python3 -IB scripts/core.py build
python3 -IB scripts/core.py check-clinical examples/clinical-models/family-history.json examples/clinical-samples/family-history.json
python3 -IB scripts/core.py check-clinical examples/clinical-models/paired-measurements.json examples/clinical-samples/paired-measurements.json
```

Se etter `"valid":true` og `"diagnosticCount":0` for hvert eksempel. Det betyr at registreringen oppfyller reglene i den valgte modellen. `"clinicalApproval":false` og `"semanticEquivalence":"not-assessed"` viser hva kontrollen ikke avgjør.

For å gjenta konverteringene av familiehistorikken og skjemadefinisjonene kan du kjøre disse to testene. De sammenligner med kjente resultater og prøver også inndata som broen skal avvise.

```bash
python3 -IB validation/authoring/verify_composition.py
python3 -IB validation/authoring/verify_scoped.py
```

### Hva har vi faktisk testet?

Den [isolerte piloten med Blaze og EHRbase](independent-pilot.md) omfattet to familieintervjuer og én måleserie. Begge retninger ble kontrollert mot de syntetiske eksemplene. Skjemasvarene hadde status `in-progress`. Resultatene gjelder disse avtalte koblingene.

- **openEHR** · Validatoren fant ingen brudd på referansemodellen eller malen for de tre journaloppføringene. Ved lesing fra serveren måtte broen blant annet kontrollere de to endrede tallrepresentasjonene.
- **FHIR** · Sju ressurser ga null feil og 16 advarsler ved frakoblet validering. Advarslene gjaldt koder, språk, lesbar tekst og manglende måletid i de to `Observation`-utkastene. Broen la ikke til sekunder som kilden manglet.
- **Antall målinger** · I en egen kontroll ga minimumskravet på to grupper tre valideringsfeil og fem advarsler. Det tilpassede skjemaet i piloten uttrykker ikke hele minimumskravet. Mellommodellen, broen og OPT-malen håndhever grensen på to til fire.

[Se de registrerte testresultatene](../../validation/pilot/independent-evidence.json) og [hvordan testen kan gjentas](independent-pilot.md#reproduce-locally).

**Hvilken versjon bruker min integrasjon?** Sjekk hver konverteringsvei. Det separate [Measurement notes-eksemplet](../mappings/clinical-data.md) for ferdig utfylte svar bruker datakontrakten `0.1.0`. En vellykket test der sier ikke at dataene har gått gjennom `ClinicalSample 0.3.0`.

### Teknisk fordypning

- [Spesifikasjonen for ClinicalModel og ClinicalSample](../specifications/clinical-model.md) forklarer alle reglene for tid, fravær og måleverdier.
- [JSON Schema for definisjonen](../../schemas/clinical-model.schema.json) og [JSON Schema for registreringen](../../schemas/clinical-sample.schema.json) beskriver feltene maskinlesbart.
- [Arkitekturbeslutningen](../adr/0019-scoped-clinical-model.md) forklarer hvorfor en modell kan vurderes før det finnes en openEHR-mal eller et FHIR-skjema.
