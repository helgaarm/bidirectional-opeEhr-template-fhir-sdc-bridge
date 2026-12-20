# Vis mapping i arbeidsbenken

**[Se demoen med norsk tale og tekst (MP4, 6:22)](../media/workbench-demo-nb.mp4?raw=true)** · [Kapitler og undertekster](../media/README.md)

Gå til 00:58 i videoen for å følge steg 1. Ved 02:21 ser du hvor det registrerte nulltallet står i skjemasvaret.

**Kan mottakeren skille null skritt fra et manglende svar?** Følg to målinger fra en openEHR-rapport (`COMPOSITION`) til et utfylt FHIR-skjema (`QuestionnaireResponse`) og tilbake. Demoen bruker engelske knappenavn og innebygde, syntetiske data.

[Start arbeidsbenken lokalt](../../web/server/README.md#build-and-start) og åpne adressen serveren viser. Grunnoppsettet er tilstrekkelig. Bruk bare syntetiske data. Ingen opplysninger sendes til et journalsystem.

## 1. Vis koblingen mellom mal og skjema

Lagre eventuelt pågående arbeid. Velg **Help → Start mapping demo → Measurement notes**. Du kan også gå via **Mapping set → Measurement notes**.

Velg **TP → QR** under **Active route** og `forward-q-height` under **Inspect binding**. Pilen viser at vi går fra en rapport som følger malen (TP), til et skjemasvar (QR). Vis hvordan `DV_QUANTITY` i malen er koblet til **Height in centimetres** i skjemaet. Selve verdiene kommer fra rapporten.

![Koblingen mellom høydefeltet i openEHR-malen og spørsmålet i FHIR-skjemaet](images/workbench-mapping.png)

## 2. Fra rapport til utfylt skjema

Åpne **Report**. På smale skjermer kan du bla sidelengs i faneraden for å finne **Report** og **Round trip**. Velg gjerne 18. desember 2026 som **Report date** for å følge skjermbildet. Datoen gjelder kjøringsrapporten.

Velg **Check plan** og vent på **Plan ready**. Velg **Load test inputs**. Se etter **Synthetic input · loaded** og **Execution context · loaded**. Feltene for egne filer er fortsatt tomme. Velg **Run trial** og vent på **Trial completed**.

![Prøvekjøringen i Report med fire valgte felt, fullført prøve og status Unapproved](images/workbench-mapping-report.png)

Åpne **Source & target** og velg **Trial output · response** i menyen til høyre. Finn de to `reading`-gruppene i `QuestionnaireResponse`.

| Måling | Høyde i JSON | Skritt | Merknader |
|---|---|---|---|
| Første | `171.20` cm | `"valueInteger": 0` | To, i opprinnelig rekkefølge |
| Andre | `172.5` cm | Feltet `steps` mangler | Én |

Spør deltakerne hvilken måling som har et registrert null. Finn [svaret i JSON-filen](../../examples/data/measurements/returned.json) og vis at den andre målingen mangler hele feltet.

## 3. Lagre og test returen

Åpne **Export**. Velg filene du trenger, og lukk dialogen.

| Valg | Hva får du? |
|---|---|
| **Mapping package** | `mapping-package.json` med definisjoner, koblinger og registrerte retninger. Bruk denne for å åpne arbeidet igjen. |
| **Trial output · response** | `trial-output.json` med det utfylte svaret fra denne kjøringen. |
| **Trial receipt** | `mapping-receipt.json` med spor, kontroller, advarsel og kontrollsummer. |

Velg **Round trip → Run instance round trip**. Eksempelet har fylt inn **Return context**. Vent på **Round trip passed**. Åpne begge kvitteringene. Returruten leste det nye skjemasvaret og laget en `COMPOSITION` med samme målinger. **Clinical approval** står fortsatt som **Unapproved**.

## 4. Åpne pakken igjen og start med et skjemasvar

Velg **Mapping set → Open a saved package** og åpne `mapping-package.json`. Begge rutene er tilbake. Svar, kjøringskontekst og prøveresultater følger ikke med. Behold [kildedata](../../examples/data/measurements/composition.json) og [kontekst](../../examples/data/measurements/context.json) separat hvis du vil gjenta testen.

Velg **QR → TP** under **Active route**, deretter **Report → Check plan → Load test inputs → Run trial**. Nå starter du med et [ferdig utfylt svar](../../examples/data/measurements/response.json). I **Source & target** viser **Trial output · composition** en ny rapport som følger malen. Finn `Synthetic recorder` og hendelsesstart kl. 10.00. Konteksten oppgir disse verdiene separat fra svartidspunktet kl. 10.30.

## Tre korte utvidelser

- **Bare én retning.** Åpne **Mapping** og velg **New revision**. Velg **QR → TP** under **Active route**, deretter **Remove route → Freeze revision**. Nå står bare **TP → QR** igjen. Vis meldingen om manglende returrute i **Round trip**. Eksporter den nye pakken separat.
- **Flere mål.** Velg **Mapping set → Batch**. Med **TP → QR** som aktiv rute velger du **Report → Check plan → Load test inputs → Run trial**. **Export → Trial output package** gir to svar med hver sin `outputId`. Vis målingene og `follow-up` med verdien `false` i legemiddelsvaret. Pakken med svar gjelder denne kjøringen. Bruk **Mapping package** til å gjenåpne oppsettet.
- **Ukjent rapport eller nytt skjema.** Velg **Mapping set → Start empty → Only have a report?**. Last opp [eksempelrapporten](../../examples/data/measurements/composition.json) under **Inspect report**. `instance-observed` viser struktur uten svarverdier. For å lage et nytt skjema velger du en egen mal, for eksempel **Vital signs** i **Library model**, og deretter **Add from library → Generate Questionnaire**. Har du allerede begge definisjonene, kan du i stedet bruke **Add model** for hver av dem.

For det nye paret velger du **Both · Two separate routes** under **Registration** og deretter **Register routes**. **Report → Check plan** viser **Plan blocked**. De to rutene kan lagres og [redigeres](workbench-mapping.md#register-directions-and-fields). De mangler en implementasjon for å konvertere svar.

**Står du fast i Measurement notes?** Kontroller aktiv rute, kjør **Check plan** og velg **Load test inputs** på nytt. **Form preview** lager et uferdig svar. Eksempelet krever `completed`. Se [feilsøking](workbench-mapping.md#troubleshooting).
