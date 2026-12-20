# Videoguide til openEHR–FHIR SDC Bridge

**[Se eller last ned videoen (MP4, 6:22)](workbench-demo-nb.mp4?raw=true)** · [Last ned undertekster på bokmål (SRT)](workbench-demo-nb.srt?raw=true)

Følg to målinger fra en openEHR-rapport til et utfylt FHIR-skjema og tilbake. Se hva som skjer med et registrert null, et manglende svar og et uttrykkelig nei. Opptaket viser arbeidsbenken med syntetiske data.

Videoen har norsk, syntetisk fortellerstemme og fast tekst på bokmål i bildet (1920 × 1080). Du trenger bare MP4-filen for å se og høre demoen. SRT-filen inneholder teksten som vises i bildet; fortellerteksten er tilpasset opplesning. Har du lastet ned kildekoden, kan du åpne [videofilen](workbench-demo-nb.mp4) lokalt.

## Kapitler

| Start | Det du ser |
|---|---|
| 00:00 | Lag et skjemautkast fra **Vital signs** og prøv forhåndsvisningen |
| 00:21 | Registrer to retninger og se hvorfor **Check plan** stopper forsøket |
| 00:58 | Åpne **Measurement notes** og følg koblingen mellom høydefeltene |
| 01:29 | Kjør **TP → QR** og sammenlign null skritt med et manglende svar |
| 02:41 | Lagre mappingpakken, test returen og les de to kvitteringene |
| 03:20 | Åpne pakken igjen og kjør **QR → TP** med egen kontekst |
| 04:20 | Behold én retning i en ny revisjon |
| 04:47 | Kjør **Batch** med to rapporter og finn `false` i legemiddelsvaret |
| 05:50 | Undersøk en rapport uten mal og finn demoen i **Help** |

## Prøv selv

Følg [den norske steg-for-steg-guiden](../tutorials/workbench-demo.md) eller [brukerveiledningen på engelsk](../tutorials/using-the-bridge.md). Videoen viser [koden etter PR 19](https://github.com/helgaarm/bidirectional-opeEhr-template-fhir-sdc-bridge/commit/693325c326bdbe3ce59417948b2fb66ccbebba28). Den eldre versjonen `v0.1.0-preview.1` mangler denne flyten.

Prøvene bruker de to avgrensede eksemplene **Measurement notes** og **Medicines**. Hver retning har sin egen rute og krever kontekst. Du kan lagre andre koblinger selv om **Plan blocked** hindrer konvertering. **Mapping package** lagrer definisjoner, koblinger og ruter. Ta vare på svar, kontekst og kvitteringer separat.

**Round trip passed** gjelder bare det som ble kontrollert i prøven. **Clinical approval** står fortsatt som **Unapproved**. Les advarselen og kontroller resultatet mot kilden.

## Fortellerstemme

Talen er generert lokalt med [Piper 1.9.2](https://pypi.org/project/piper-tts/1.9.2/) og den norske modellen [no_NO-talesyntese-medium](https://huggingface.co/rhasspy/piper-voices/tree/main/no/no_NO/talesyntese/medium). [Modellkortet](https://huggingface.co/rhasspy/piper-voices/blob/496a42ec36e99a5b544de784a102fbbb35b9967d/no/no_NO/talesyntese/medium/MODEL_CARD) oppgir CC0 for treningsdataene og grunnmodellen; modellrepoet oppgir MIT. Piper-motoren er GPL-3.0-or-later. Videofilen inneholder den genererte talen, ikke motoren eller modellen.
