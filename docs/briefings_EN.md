# Fyrstain | Two short talks for hospital teams

Yasmine Belarbi, Ghofrane Bouallegue and Antonio Fauci · FIE5 · 16 December 2026

## Talk 1. How AI helps draft a discharge letter

### A clinician dictates a discharge note

In our fictional breast surgery case, the clinician mentions a possible penicillin allergy, a pending pathology result and a three-day prescription. The challenge is to keep each fact in the right place and preserve uncertainty.

### The doctor can check what the software heard

Whisper turns speech into editable French text. A local language model suggests sections and points to the words that support them. The doctor checks the transcript and reviews anything the software could not classify.

### A missing duration stays visible

Show the prescription in the review screen. Remove the unit and try to approve it. The form asks for a unit. The doctor restores the duration after checking the source. A suspected allergy remains unconfirmed.

### What we learned from five reports

We compared proposed hospital courses with annotated conclusions from five fictional oncology excerpts. Average word overlap, measured by F1, was 0.326 on a scale from zero to one. The two sections serve different purposes. One proposal was empty. The screen now shows an explicitly labelled conclusion alongside the draft when available.

The next evaluation needs unseen reports, independent recordings and clinical reviewers. We have yet to measure time saved or clinical accuracy.

Sources include [PARTAGES evaluation](partages.md) and [technical tests](recette.md).

## Talk 2. How a reviewed form becomes a FHIR document

### A shared structure helps the receiving team

The receiving team needs the approved letter and data that software can read. FHIR provides a shared format for the document, prescriptions, diagnoses and procedures. The European Hospital Discharge Report guide defines the profile we test.

### A questionnaire carries the prescription through review

Structured Data Capture, or SDC, uses two operations. The first, $populate, fills the prescription form from a draft. The second, $extract, returns prescription resources after review. The browser checks the patient, product and duration before building the letter.

### The letter carries a record of the review

The document starts with a Composition that organises the sections. The review record keeps the proposed and reviewed values. The author and creation time are recorded. The clinician confirms each terminology choice.

### The system checks the document before storage

In the simulated free-text review, the local validator reported zero errors. It also reported 17 warnings on the Composition and 38 on the document. Some terminology checks remain unresolved. These results cover a prototype and do not establish full European Health Data Space compliance.

Show the validation report. After storage, reopen the copy from HAPI and compare it with the approved document. A material difference prevents confirmation.

Sources include [HL7 Europe HDR](https://hl7.eu/fhir/hdr/StructureDefinition-bundle-eu-hdr.html) and [SDC technical appendix](document_technique_v6_annexe_SDC.pdf).
