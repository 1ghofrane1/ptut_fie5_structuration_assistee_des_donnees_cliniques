# Fyrstain | Two short talks for hospital teams

Yasmine Belarbi, Ghofrane Bouallegue and Antonio Fauci · FIE5, ISIS · updated 17 December 2026

Each heading below is one slide. Photos and contact details of the team are still to be added.

## Talk 1. How AI helps draft a discharge letter

### A clinician dictates a discharge letter

In our fictional breast surgery case, the clinician mentions a possible penicillin allergy, a pathology result that is still pending and a three-day prescription. Each fact must reach the right section, and doubt must stay visible.

### The software proposes and shows its source

Whisper turns speech into French text that the doctor can edit. A language model, Qwen2.5 7B, sorts the sentences and names the medicines. Simple rules read the dose, rhythm and duration word for word. Every proposal links to the sentence it came from. Everything runs on one laptop.

### The doctor decides

Show the review screen. Click "Source" to highlight the original sentence. Remove the unit from a duration and try to approve: the form blocks the section. A possible allergy stays unconfirmed. Nothing is stored before the doctor approves the letter.

### What we measured

We tested eight fictional hospital reports that the team had not used during development.

| | Model alone | Model with our rules |
|---|---:|---:|
| Overall score (F1) | 70.7% | 97.4% |
| Medicines correct / missed / added by mistake | 11 / 0 / 5 | 11 / 0 / 0 |
| Allergies correct | 4 of 8 | 8 of 8 |

F1 combines what was found and what was right. Eight reports are a small sample, and no clinician has checked our expected answers.

### Where it still fails

We wrote 60 difficult dictations to find weak points. No medicine was invented, but 17 of 111 checked facts were wrong or missing with no warning. With a clear synthetic voice, 5 of 12 medicine names were misspelled. The software does not know that amoxicillin is a penicillin. The doctor's review is therefore part of the design.

### What comes next

We need human voices, clinical reviewers and a timed review. We have yet to show that the tool saves time.

Sources: [worker evaluation](evaluation_worker.md), [limits](limites_modele.md). Reports: PARHAF, Health Data Hub, CC BY 4.0.

## Talk 2. How a reviewed form becomes a European document

### A letter that software can read

The next care team needs the approved letter and data that software can read. FHIR is a shared format for documents, prescriptions, diagnoses and procedures. The European Hospital Discharge Report guide (HDR) says how to apply it to a discharge letter.

### A questionnaire carries the prescriptions through review

Structured Data Capture (SDC) is a FHIR standard for forms. Its $populate operation fills the prescription form from the draft. After review, $extract turns the answers into prescription resources. Our prototype uses SDC for prescriptions. The other sections are reviewed on the same screen without it.

### A code next to the doctor's words

The doctor can search SNOMED CT for a diagnosis, a procedure, an allergy or a medicine, then choose the matching concept. The dictated words stay next to the code. Only search terms and codes leave the laptop.

### The document is checked before storage

The server checks the letter against the European HDR 1.0.0 profiles. An error blocks storage.

| | Errors | Warnings |
|---|---:|---:|
| First check, 16 December | 0 | 55 |
| Latest stored letter, 17 December | 0 | 3 |

The remaining warnings concern the code for day surgery and European value lists that our server cannot find. This is a technical check. It does not certify compliance with the European Health Data Space.

### The stored copy is compared with the approved letter

Show the validation report, then reopen the letter from the server. The prototype compares it with the approved version. The letter also keeps the proposed value, the reviewed value and the doctor's decision.

### A simple design with parts that can be replaced

A browser page, a small Python service, a FHIR server and a public terminology service. Another hospital tool could supply the text. Another model could make the proposals.

Sources: [HL7 Europe HDR](https://hl7.eu/fhir/hdr/StructureDefinition-bundle-eu-hdr.html), [technical document, in French](../03_document_technique_v7.pdf), [HDR warnings](avertissements_hdr.md).
