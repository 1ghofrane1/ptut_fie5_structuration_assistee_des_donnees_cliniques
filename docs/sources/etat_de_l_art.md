Ce document présente l’état de la connaissance sur le sujet : le cadre réglementaire, les principes de FHIR et de SDC (avec des schémas), le compte rendu de sortie européen, les techniques par brique de la chaîne et les travaux de recherche proches. Ce qui existe concrètement et que l’on peut utiliser (outils, services, serveurs) est traité dans le document « Analyse de l’existant ». La conception retenue pour le prototype est décrite dans le « Document technique ».

Les points marqués *[à vérifier]* n’ont pas pu être confirmés. C’est le cas en particulier de certaines références récentes (Siepmann et al., PIGEON, Infherno, FHIR-GPT) et des chiffres qui en sont tirés. Les dates de l’EHDS, la structure du guide HL7 Europe HDR, le code d’absence d’allergie et l’essai de Takayama et al. ont été relus à la source le 3 décembre 2026 et ne portent plus cette mention. Chaque lien doit être ouvert et relu avant que la référence ne soit reprise dans le rapport final. La version 7 ajoute ce que le prototype a permis de vérifier au 17 décembre 2026 : terminologie, sections réellement utilisées, transcription, extraction et évaluation. Les sources de la version 6 n’ont pas été relues à cette occasion.

# 1 Objet et méthode

Le projet relie plusieurs étapes qui existent chacune séparément :

voix → transcription → brouillon de compte rendu FHIR → questionnaire SDC prérempli → validation du médecin → compte rendu FHIR final

L’état de l’art valide les paradigmes retenus. Il est organisé ainsi :

1. le cadre réglementaire, normatif et le contexte d’usage (publics visés) ;
2. les principes de FHIR et de SDC, avec des schémas ;
3. le compte rendu de sortie européen et le Bundle de type document ;
4. les techniques par brique de la chaîne et leurs limites pour notre POC, y compris l’évaluation ;
5. les travaux de recherche proches.

Le scénario principal est la lettre de liaison à la sortie, dictée, à partir des modèles du Centre Antoine Lacassagne (chirurgie ambulatoire et oncologie médicale) ; le résultat de laboratoire scanné reste une extension. La version 6 réunissait les travaux de l’équipe et les retours de la réunion du 3 décembre : le public visé, la place des terminologies et une démarche qui repose sur le standard FHIR à chaque étape.

# 2 Cadre réglementaire, normatif et contexte d’usage

## 2.1 Espace européen des données de santé (EHDS)

Le règlement (UE) 2025/327 sur l’espace européen des données de santé (EHDS) est entré en vigueur le 26 mars 2025 (publication au Journal officiel le 5 mars 2025). Pour l’usage primaire des données, il définit des catégories prioritaires à échanger dans un format européen commun : d’abord le résumé patient et les prescriptions et dispensations électroniques (2029), puis l’imagerie, les résultats de laboratoire et les comptes rendus de sortie d’hospitalisation (2031) (page de la Commission européenne consacrée à l’EHDS).

Les deux scénarios du sujet font partie de ce second groupe. C’est très probablement l’obligation de comptes rendus structurés évoquée par le commanditaire *[à confirmer]*. Le guide HL7 Europe Hospital Discharge Report fournit la cible technique de notre lettre.

## 2.2 Cadre français

La lettre de liaison à la sortie est obligatoire depuis 2016. L’ANS en publie le modèle dans le cadre d’interopérabilité CI-SIS (volet LDL-SES), aujourd’hui en CDA et non en FHIR. Ses rubriques (motif, synthèse du séjour, traitements, allergies, suites à donner) peuvent servir de base au questionnaire. Côté FHIR, la France dispose des profils FR Core (Interop’Santé) et des guides de l’ANS.

La Haute Autorité de santé (HAS) mesure en outre la qualité de la lettre de liaison à la sortie par un indicateur dédié, évalué sur douze critères *[à vérifier]* (source officielle de la HAS à citer). D’après les documents transmis par le Centre Antoine Lacassagne, deux critères sont indispensables (la lettre est retrouvée dans le dossier et datée du jour de la sortie), cinq sont médico-administratifs (remise au patient, identification et envoi au médecin traitant, identification du patient, dates d’entrée et de sortie, signataire) et cinq sont médicaux (motif, synthèse, actes et examens, traitements de sortie, planification des soins). Le référent du Centre indique que cet indicateur a un impact financier pour les établissements *[à vérifier]*. Ces douze critères servent de base aux rubriques du questionnaire du projet.

## 2.3 Dispositif médical et responsabilité

Le commanditaire explique que la validation humaine est nécessaire parce qu’une IA qui structurerait seule la donnée deviendrait un dispositif médical, avec la responsabilité portée par le fabricant. C’est un argument de conception pertinent, mais ce n’est pas un fait juridique établi : la qualification en dispositif médical au sens du règlement (UE) 2017/745 dépend de la destination déclarée du logiciel par son fabricant, pas seulement de la présence ou non d’un contrôle humain. Le règlement européen sur l’IA (AI Act) peut ajouter des obligations pour les systèmes à haut risque. Ces points seront présentés comme des hypothèses de travail dans le rapport, et non comme des conclusions juridiques.

La validation par le praticien est donc un choix de conception central du projet, et non un détail ergonomique. Elle a toutefois une faille connue : le biais d’automatisation, c’est-à-dire la tendance à accepter une proposition automatique sans la relire *[à vérifier]* (source à retrouver). Si le médecin valide sans lire, le contrôle humain n’existe que sur le papier. Cela justifie les choix d’interface du projet : extrait source affiché pour chaque valeur, champs incertains ou absents mis en évidence, et mesure du taux de correction (voir la section 6.5).

## 2.4 Publics visés et contraintes d’usage

Deux retours de la réunion du 3 décembre 2026 (témoignages du commanditaire et du référent du Centre, à confirmer par écrit *[à confirmer]*) modifient le cadrage du public visé.

- **Le temps du médecin.** Un médecin dispose de quelques minutes entre deux consultations. Il relit en général le texte produit pour lui, mais n’a pas le temps de valider une interface champ par champ. Une interface de validation doit donc se lire d’un coup d’œil : une carte résumé par section (allergies, prescriptions, etc.), avec le détail visible seulement si le praticien n’est pas d’accord.
- **Des utilisateurs qui ne sont pas seulement des médecins.** Le commanditaire souhaite que le dispositif s’adresse aussi aux professionnels qui assistent les médecins, et pas seulement aux médecins *[à confirmer]*. Deux profils sont cités : les assistants de recherche clinique (ARC), qui structurent déjà des données à la main pour la recherche, et les services qualité, qui contrôlent la présence des éléments exigés par la HAS dans les lettres de sortie. Les secrétaires médicales ne sont pas citées comme valideurs, car elles ne portent pas la responsabilité médicale.
- **Soin ou recherche.** Pour un usage de soin, la validation par un médecin reste indispensable. Pour un usage de recherche sur des données historiques, une validation par un autre professionnel est envisageable. Le choix du public détermine donc le niveau de validation exigé *[à confirmer]*.
- **L’intégration plutôt que l’outil isolé.** Le Centre dispose déjà d’outils de dictée, et de nombreux industriels proposent des solutions proches de ce que le projet démontre. L’intérêt du projet est une chaîne qui s’intègre de manière sécurisée à des outils existants, avec des interfaces standard réutilisables (voir l’analyse de l’existant).

# 3 Principes de FHIR

## 3.1 La ressource, brique de base

FHIR (*Fast Healthcare Interoperability Resources*) est le standard HL7 de représentation et d’échange des données de santé. Il représente l’information sous forme de **ressources** : des objets standardisés, chacun d’un type précis (`Patient`, `Observation`, `Condition`, `MedicationStatement`, etc.). La version R4 reste la plus déployée et sert de base à SDC, à FR Core et aux guides européens : c’est le choix par défaut pour le POC.

Une ressource est généralement échangée en JSON. Exemple pour la glycémie :

```json
{
  "resourceType": "Observation",
  "status": "final",
  "code": { "coding": [ { "system": "http://loinc.org",
                          "code": "1558-6", "display": "Fasting glucose" } ] },
  "subject": { "reference": "Patient/001" },
  "valueQuantity": { "value": 1.25, "unit": "g/L",
                     "system": "http://unitsofmeasure.org" }
}
```

Deux idées sont à retenir : la donnée est **codée** avec une terminologie reconnue (ici LOINC pour la glycémie, UCUM pour l’unité), et elle **pointe** vers d’autres ressources (ici le patient).

Les ressources utiles au projet :

- `Questionnaire` : définition d’un formulaire ;
- `QuestionnaireResponse` : réponses à ce formulaire, préremplies puis validées ;
- `Composition` : le compte rendu lui-même, avec ses sections ;
- `Observation` : mesure ou résultat clinique ;
- `Condition` : problème ou diagnostic ;
- `MedicationStatement` : traitement déclaré ;
- `AllergyIntolerance` : allergie ;
- `Provenance` : origine et auteur de la donnée, pour la traçabilité ;
- `Bundle` : ensemble de ressources.

Le `Questionnaire` est donc une ressource FHIR comme les autres : une donnée qui décrit un formulaire, et non un outil. Les logiciels qui l’affichent ou le traitent sont décrits dans l’analyse de l’existant.

## 3.2 Les références entre ressources

Une ressource en désigne une autre par une **référence** (`"reference": "Patient/001"`). C’est ce qui relie une observation à son patient, ou une section de compte rendu aux éléments qu’elle contient.

## 3.3 L’API REST

Un serveur FHIR expose les ressources par une API web (REST). Un client lit, crée, modifie et recherche des ressources avec des requêtes HTTP :

- lire : `GET [base]/Observation/123` ;
- créer : `POST [base]/Observation` avec la ressource en corps de requête ;
- rechercher : `GET [base]/Observation?patient=001&code=1558-6` ;
- opérations spécialisées, nommées avec un `$` : par exemple `$validate` pour vérifier une ressource, ou les opérations SDC `$populate` et `$extract`.

[figure api] Figure 1 : principe d’échange avec un serveur FHIR.

## 3.4 Profils et terminologies

Un **profil** précise les règles d’une ressource pour un usage donné : champs obligatoires, terminologies imposées. En France, les profils FR Core (Interop’Santé) et les guides de l’ANS jouent ce rôle ; au niveau européen, le guide HL7 Europe Hospital Discharge Report décrit le compte rendu de sortie (section 5). Les terminologies courantes sont LOINC (biologie), SNOMED CT, CIM-10 (diagnostics) et ATC (médicaments). Un serveur peut valider une ressource contre un profil (`$validate`).

Une donnée n’est réellement structurée que si les notions importantes sont codées. Une allergie « à la pénicilline » écrite en texte libre ne peut ni être comparée, ni filtrée, ni recoupée avec une prescription : il faut en représenter la substance par un code d’une terminologie (SNOMED CT pour les substances, par exemple). Pour proposer et vérifier des codes, l’application interroge un **serveur de terminologie**. FHIR définit pour cela des opérations standard : la recherche dans un ensemble de valeurs avec un filtre (`$expand`), la description d’un code (`$lookup`) et sa vérification (`$validate-code`). Le prototype utilise `$expand` pour chercher un code et `$validate-code` pendant le contrôle du document. Dans un questionnaire SDC, un champ peut être lié à un ensemble de valeurs (`answerValueSet`) ; l’application propose alors une liste de recherche au praticien plutôt qu’un champ libre.

Dans la phrase « Allergie possible à la pénicilline », deux informations doivent rester séparées : la substance et la certitude. Le praticien peut valider la fidélité de la phrase tout en laissant l’allergie au statut non confirmé.

| Information | Représentation et geste de relecture |
|---|---|
| Substance évoquée | Le praticien cherche « pénicilline » par libellé et choisit le concept parmi les résultats du serveur de terminologie. La réponse conserve le système, le code et son libellé. |
| Certitude clinique | « Possible » reste une information clinique explicite. Dans l’`AllergyIntolerance`, `verificationStatus` traduit cette incertitude (`unconfirmed`). |
| Aucune mention dans la dictée | L’information reste non renseignée. Une phrase comme « aucune allergie connue » apporte une information différente, qui se code (SNOMED CT 716186003, « No known allergy », code de l’exemple officiel FHIR R4) et dont on conserve la source. |

Le terme préféré et le code effectivement utilisés dépendent du jeu de valeurs et de la version terminologique retenus, et la recherche doit rester compréhensible pour le praticien.

Le commanditaire a rappelé le 3 décembre que sans serveur de terminologie, on ne peut pas corriger un code, sauf à le faire saisir à la main, ce qui retire l’intérêt de l’outil. Dans la maquette précédente, seul le statut de l’allergie était structuré ; la substance restait un texte. Au 17 décembre, la recherche SNOMED CT est disponible pour le motif, les actes, les allergies et les médicaments. Le praticien choisit et confirme chaque code. Le texte dicté est conservé à côté.

## 3.5 Le Bundle : regrouper des ressources

Un `Bundle` est une ressource qui contient d’autres ressources. Son champ `type` décide de son rôle :

- `document` : un ensemble figé qui forme un document cohérent, commençant par une ressource `Composition` ;
- `transaction` : un lot de ressources à enregistrer ensemble, que le serveur traite comme une opération unique ; c’est ce que produit en général l’extraction SDC ;
- `searchset` : le résultat d’une recherche ;
- `collection`, `message`, `batch` : autres usages, hors du périmètre du projet.

# 4 Principes de FHIR SDC

SDC (*Structured Data Capture*) est un guide d’implémentation FHIR qui décrit comment construire des formulaires intelligents et récupérer leurs réponses sous forme de données structurées. Le guide en est à la version 4.0.0, basée sur FHIR R4 (la version précédente est la 3.0.0).

## 4.1 Le questionnaire et sa réponse

Deux ressources forment le cœur de SDC.

Le `Questionnaire` définit le formulaire : une liste de questions (`item`), chacune avec un identifiant (`linkId`), un intitulé et un type (texte, nombre, choix, groupe... ). Il peut aussi contenir des règles : question obligatoire, question affichée seulement si une autre réponse le justifie (`enableWhen`), calculs.

```json
{
  "resourceType": "Questionnaire",
  "url": "http://exemple.org/Questionnaire/compte-rendu-sortie",
  "status": "draft",
  "item": [
    { "linkId": "glycemie", "text": "Glycemie a jeun (g/L)", "type": "decimal" },
    { "linkId": "allergie", "text": "Allergie a la penicilline", "type": "choice",
      "answerOption": [ { "valueString": "Presente" }, { "valueString": "Absente" } ] }
  ]
}
```

La `QuestionnaireResponse` contient les réponses données à ce formulaire. Son champ `status` suit le cycle de vie : `in-progress` tant que la réponse est en cours de remplissage, `completed` une fois validée.

```json
{
  "resourceType": "QuestionnaireResponse",
  "questionnaire": "http://exemple.org/Questionnaire/compte-rendu-sortie",
  "status": "in-progress",
  "item": [ { "linkId": "glycemie", "answer": [ { "valueDecimal": 1.25 } ] } ]
}
```

## 4.2 Préremplir : $populate

L’opération `$populate` prend un `Questionnaire` et des données de contexte (des ressources FHIR, éventuellement regroupées dans un Bundle), et renvoie une `QuestionnaireResponse` préremplie. SDC décrit plusieurs variantes : Observation-based (à partir d’observations existantes), Expression-based (avec des expressions FHIRPath dans le questionnaire) et StructureMap-based. La source du préremplissage est donc toujours de la donnée FHIR. Le prototype utilise la variante Expression-based, avec les extensions `launchContext`, `itemPopulationContext` et `initialExpression`.

## 4.3 Extraire : $extract

L’opération `$extract` fait le chemin inverse : à partir d’une `QuestionnaireResponse` validée, elle produit des ressources cliniques. Le résultat est en général un Bundle de type `transaction`. SDC décrit plusieurs variantes :

- **Observation-based** : chaque réponse marquée comme mesure devient une `Observation`. C’est la plus simple, adaptée aux mesures et résultats biologiques ;
- **Definition-based** : chaque question est reliée à un élément d’un profil de ressource ;
- **Template-based** : des modèles de ressources, inclus dans le questionnaire, sont remplis avec les réponses ;
- **StructureMap-based** : une transformation décrite avec le langage FHIR Mapping Language.

L’extraction Observation-based ne couvre pas l’essentiel d’un compte rendu de sortie (diagnostics, traitements, allergies) : pour ces éléments, une variante template-based ou definition-based est nécessaire. Le prototype utilise la variante Definition-based pour les prescriptions, avec l’extension `itemExtractionContext` et le champ `definition` de chaque question. HAPI renvoie alors un Bundle de type `transaction` contenant une `MedicationRequest` par prescription.

## 4.4 Le cycle complet

[figure cycle-sdc] Figure 2 : cycle SDC. Le questionnaire et les données de contexte donnent une réponse préremplie, vérifiée par l’utilisateur, dont on extrait des ressources FHIR.

Le statut `completed` indique que les réponses sont terminées. Dans ce POC, c’est l’action explicite du praticien qui matérialise l’approbation du contenu clinique ; la vérification technique du profil relève d’un contrôle distinct. Le résultat de `$extract` dépend de la méthode retenue : dans le prototype, il ne fournit que les prescriptions. Le navigateur assemble ensuite le Bundle documentaire et sa `Composition`.

# 5 Le compte rendu de sortie européen et le Bundle document

## 5.1 Le guide HL7 Europe Hospital Discharge Report

Le HL7 Europe Hospital Discharge Report (HDR) est le guide d’implémentation européen du compte rendu de sortie d’hospitalisation. D’après sa page de conception et la définition de sa `Composition` (lues le 3 décembre 2026 sur la version de développement, qui change régulièrement), il est en version 1.0.0, statut *trial-use*, fondé sur FHIR R4 (4.0.1). C’est la cible du projet, indiquée par le commanditaire.

- La `Composition` a pour type le code LOINC 34105-7 (« Hospital Discharge report »). Ce code désigne le document entier, et non une section.
- Chaque section est facultative (cardinalité 0..1), mais porte obligatoirement un titre et un code. La définition lue en liste plus de vingt, parmi lesquelles : résumé de sortie (18842-5), évolution hospitalière (8648-8), procédures significatives (10185-7), pharmacothérapie (87232-5), plan de soins (18776-5), médicaments de sortie (75311-1) et allergies et intolérances (48765-2).
- L’invariant `cmp-hdr-2` exige au moins une section « résumé de sortie » (18842-5) ou « évolution hospitalière » (8648-8) ; les deux sont possibles.
- L’invariant `cmp-hdr-1` exige qu’une section ait un texte, des sous-sections, ou les deux ; les règles génériques de `Composition` interdisent un motif d’absence sur une section non vide.

Le tableau donne les sections utilisées par le prototype. Elles passent le contrôle HDR 1.0.0 sans erreur. Leur accord avec les rubriques des modèles du Centre reste à valider avec son référent *[à confirmer]*.

| Rubrique de la lettre | Section (LOINC) | Ressource liée |
|---|---|---|
| Diagnostic codé | 11535-2 | `Condition` |
| Motif | 46239-0 | texte narratif |
| Synthèse du séjour | 8648-8 | texte narratif |
| Actes et examens | 10185-7 | `Procedure` |
| Allergies | 48765-2 | `AllergyIntolerance` |
| Traitement habituel | 10160-0 | texte narratif |
| Prescriptions de sortie | 75311-1 | `MedicationRequest`, une par prescription |
| Résultats d’examens en attente | 30954-2 | `DiagnosticReport` |
| Planification des soins | 18776-5 | `CarePlan`, qui pointe vers les `ServiceRequest` et les `Appointment` |

Les rubriques propres à la lettre de liaison (événement indésirable, portage BMR ou BHRe, produits sanguins, dispositif implantable) n’ont pas de section dédiée dans ce choix. Elles portent un code local, déclaré dans le projet.

## 5.2 Pourquoi un document

Un compte rendu de sortie est un tout : un ensemble cohérent, daté, rédigé par un auteur et validé. Si l’on enregistre séparément chaque diagnostic, chaque traitement et chaque résultat, on perd ce lien et le contexte du compte rendu. Un Bundle de type `document` garde l’ensemble réuni :

- un seul objet à enregistrer, à retrouver et à afficher ;
- un contenu figé, qui peut être versionné et, plus tard, signé ;
- la forme visée par le guide européen.

On ne construit donc pas un dossier patient structuré : la restitution est le document lui-même.

## 5.3 Structure du document

Le Bundle commence obligatoirement par une ressource `Composition`, qui est le compte rendu lui-même : titre, date, auteur, patient concerné et sections. Chaque section liste, par des références, les ressources qui la composent. Les autres ressources sont placées dans le Bundle, à la suite.

[figure document] Figure 3 : structure du document produit. La `Composition` vient en premier et ses sections pointent vers les ressources cliniques. La `Provenance` a pour cible la `Composition`, dont l’auteur est le `Practitioner`. Les rubriques à code local ne sont pas dessinées.

Règles à respecter :

- le Bundle porte un identifiant et une date (`timestamp`) ;
- la `Composition` est la première entrée ;
- chaque ressource référencée par la `Composition` se trouve dans le Bundle, avec un `fullUrl` qui permet de la désigner ;
- le serveur conserve le Bundle comme un seul objet : une recherche transversale (par exemple toutes les glycémies de tous les patients) est alors plus limitée que sur des ressources isolées, ce qui convient à la restitution d’un document à la fois.

# 6 Techniques par brique

## 6.1 Reconnaissance vocale médicale

La reconnaissance automatique de la parole (*speech-to-text*) transforme un fichier audio en transcription. En contexte médical, les difficultés principales sont le vocabulaire spécialisé, les noms de médicaments, les unités et les doses, les accents, les locuteurs multiples, les négations et la distinction entre antécédent et problème actuel.

La chaîne généralement utilisée est : audio, reconnaissance vocale, transcription, extraction ou résumé clinique, validation humaine.

Le corpus ACI-BENCH (*Scientific Data*, 2023) a été créé pour évaluer la génération de notes médicales à partir de consultations. Il permet de comparer une transcription automatique et une transcription corrigée. Une revue systématique portant sur 129 études *[à vérifier]* montre que l’IA est utilisée pour la transcription, la génération de notes, le résumé et l’extraction de données cliniques.

Les outils disponibles (Whisper, Voxtral, services cloud) sont décrits dans l’analyse de l’existant.

Limite pour le projet : une transcription correcte ne signifie pas que les données sont correctement structurées. Dans « Le patient ne présente pas d’allergie à la pénicilline », le système doit comprendre que l’allergie est absente, et non créer une allergie.

**Constat du projet.** Le prototype utilise Whisper `small`, en local. Sur huit phrases lues par une voix de synthèse et contenant douze noms de médicaments, cinq noms sont mal écrits avec un son clair et neuf avec du bruit. « 1 gramme trois fois par jour » a été transcrit « 1,3g par jour ». Ces erreurs ont toutes les apparences d’un texte juste. La relecture de la transcription est donc une étape à part entière. Aucune voix humaine n’a encore été mesurée.

## 6.2 OCR et documents médicaux (extension)

Le scénario du laboratoire est une extension, la voix restant prioritaire. Pour un document scanné, il faut distinguer deux étapes : image, OCR, texte ou tableau, puis extraction des informations médicales (nom de l’analyse, valeur, unité, date, normes de référence). L’OCR répond à « quels caractères sont sur l’image ? », l’extraction clinique à « que signifient-ils ? ». Une étude parue dans *BMC Medical Informatics and Decision Making* (2023) sur des résultats de laboratoire papier enchaîne précisément ces deux modules.

Les outils disponibles sont décrits dans l’analyse de l’existant.

La principale limite est la variabilité des mises en page : colonnes, unités et valeurs peuvent être mal reconnues.

## 6.3 Extraction d’informations cliniques

L’extraction d’informations consiste à identifier des concepts médicaux et leurs relations dans un texte. Pour « La glycémie du patient est de 1,25 g/L depuis ce matin », le système doit identifier l’examen (glycémie), la valeur (1,25), l’unité (g/L), la temporalité (ce matin) et le sujet (le patient). Les fonctions nécessaires sont la reconnaissance d’entités, l’extraction de relations, la détection de la négation, de la temporalité et de la certitude, et la normalisation vers des codes médicaux.

Les approches possibles :

- Règles et expressions régulières (regex, dictionnaires) : transparent et déterministe, mais fragile face à la variabilité de la dictée.
- NLP clinique français : EDS-NLP (AP-HP, open source, avec négation, hypothèse, dates et médicaments), EDS-CamemBERT, DrBERT. Conçu pour le français clinique, mais ne produit pas directement un formulaire.
- Services cloud (Azure Text Analytics for Health, Comprehend Medical) : prêts à l’emploi, sortie FHIR possible, mais couverture du français limitée et coût.
- LLM avec sortie structurée (Mistral, Llama, Qwen en local ou par API, sortie contrainte par un schéma JSON) : très flexible, peu de développement, peut citer l’extrait source. Risques : hallucinations, résultats variables, besoin de matériel.
- Approche hybride (LLM, validation de schéma, règles ou EDS-NLP pour la négation) : bon compromis, au prix de plus de composants.

Les travaux récents sur l’extraction par LLM depuis des lettres de sortie vers des structures compatibles FHIR (FHIR-GPT, PIGEON, Siepmann et al. 2025 sur des lettres allemandes *[à vérifier]*) indiquent que les performances varient selon le type d’information : les médicaments et diagnostics explicites sont bien extraits, les informations implicites ou temporelles beaucoup moins.

Conséquence pour le POC : il ne faut pas chercher à tout extraire. Mieux vaut un petit nombre de champs ciblés (identité du patient, diagnostic, médicament, résultat biologique, date, commentaire clinique), et exiger pour chaque valeur l’extrait source qui la justifie.

**Choix du projet.** L’approche hybride a été retenue : Qwen2.5 7B, préentraîné et exécuté en local, avec une sortie contrainte par un schéma JSON, des règles pour la dose, le rythme et la durée, et le refus de toute valeur absente du texte. Les modèles PARTAGES Qwen3 0,6B et 1,7B, adaptés au français médical, ont été essayés avec les mêmes consignes. Ils sont plus rapides mais font plus d’erreurs : 2 et 5 cas exacts sur 11, contre 11 sur 11. Les consignes avaient été mises au point avec Qwen2.5, ce qui l’avantage.

## 6.4 Validation humaine

La validation humaine est au cœur du projet. L’IA produit une suggestion ; le praticien vérifie, corrige, complète, supprime et valide explicitement.

Un essai randomisé contrôlé pilote (Takayama et al., *PLOS Digital Health*, 2026 ; prépublication sur medRxiv en 2025), mené à l’hôpital universitaire de Kyoto en ophtalmologie, a comparé la rédaction manuelle de documents cliniques à une rédaction assistée par un LLM suivie de la relecture du clinicien. Il porte sur des dossiers simulés (six cas), des lettres de sortie et des lettres d’adressage, et sur un petit échantillon (17 médecins analysés). La qualité des documents était meilleure dans le groupe assisté sur presque tous les domaines évalués, alors que les brouillons du LLM non relus obtenaient les scores les plus faibles. Le résultat sur le temps est nuancé : réduction de l’ordre d’une minute pour les lettres de sortie (différence à la limite de la significativité, p = 0,047), mais allongement de l’ordre d’une minute et demie pour les lettres d’adressage. Cette étude va dans le sens d’un workflow où l’IA prépare et où le professionnel garde le contrôle final, sans démontrer un gain de temps général ; le temps de relecture reste à mesurer dans notre scénario.

L’interface de validation devrait afficher pour chaque champ : la valeur proposée, l’extrait source, un niveau de confiance et les actions accepter, modifier ou supprimer. Chaque correction doit être tracée (valeur proposée, valeur finale, auteur, date), par exemple avec la ressource `Provenance`. Le temps disponible limite aussi ce que l’on peut demander : l’écran doit résumer chaque section et ne déplier le détail qu’en cas de désaccord (section 2.4). Pour limiter le biais d’automatisation (section 2.3), les champs incertains ou absents doivent attirer l’œil, et le taux de correction doit être suivi : un taux de correction proche de zéro peut signaler une validation sans relecture autant qu’une excellente extraction.

## 6.5 Évaluation du pipeline

Le sujet demande d’évaluer le pipeline sur un jeu de cas de test et de comparer le résultat automatisé au résultat validé par l’utilisateur. La méthode proposée : l’équipe rédige des cas fictifs avec une vérité terrain (valeurs attendues et extraits sources), idéalement relue par un médecin, puis mesure :

- pour la transcription : le taux d’erreur de mots (WER) et les erreurs sur les termes médicaux, les unités et les doses ;
- pour l’extraction et le préremplissage : la précision, le rappel et le F1 par champ, ainsi que le taux de champs absents ou incertains correctement signalés ;
- pour la fiabilité : le taux de valeurs sans support dans le texte source (hallucinations) et les négations correctement traitées ;
- pour la validation : le taux de correction (champs modifiés, supprimés, ajoutés) et le temps de validation comparé à une saisie manuelle, qui reflètent la charge réelle pour le praticien et le risque de validation sans relecture ;
- pour la sortie FHIR : les ressources valides au regard du profil, retrouvées dans l’entrepôt, avec leur `Provenance`.

Cas de vérification retenu pour la recette : la durée de la prescription A est dictée, celle de B est absente. Le préremplissage doit laisser B à compléter. Après l’ajout de « 3 jours » par le praticien, seule la prescription B porte cette durée, dans la lettre comme dans le Bundle relu depuis le serveur, et la durée de A est inchangée. Si une allergie n’est que possible, son incertitude doit être préservée.

Le corpus ACI-BENCH, qui compare transcription automatique et transcription corrigée, et les travaux sur la documentation assistée par LLM (section précédente) fournissent des repères méthodologiques. Les résultats de notre POC, obtenus sur des cas fictifs en petit nombre, sont indicatifs.

| Mesure | Résultat au 17 décembre 2026 |
|---|---|
| Extraction, 8 comptes rendus PARHAF jamais vus (16 décembre) | F1 de 97,4 %, contre 70,7 % pour Qwen seul |
| Même jeu après correction (il n’est plus indépendant) | F1 de 98,2 %, allergies 8 sur 8 |
| 60 dictées pièges, 111 points vérifiés | 92 corrects, 2 signalés, 17 erreurs sans avertissement |
| Médicaments inventés sur ces 60 dictées | aucun |
| Contrôle HDR 1.0.0 | 0 erreur, 3 ou 4 avertissements selon la lettre |
| Taux d’erreur de mots sur une voix humaine | non mesuré |
| Temps de relecture d’un médecin | non mesuré, l’outil de mesure est prêt |

Les dictées pièges ont été écrites pour mettre le modèle en difficulté : elles ne donnent pas un taux d’erreur habituel. Les réponses attendues n’ont pas été relues par un médecin.

# 7 Travaux de recherche proches

Ces travaux ne sont pas des outils réutilisables tels quels, mais ils situent le projet par rapport à la recherche.

- LLMonFHIR / Spezi (Schmiedmayer et al., *JACC: Advances*, 2025) : application mobile qui permet d’interroger en langage naturel les données d’un dossier FHIR. La source est déjà structurée ; l’article éclaire l’accès aux ressources FHIR et ne démontre pas de préremplissage SDC à partir d’une dictée.
- FHIR-GPT (Li et al., 2023) : représentation en FHIR (`MedicationStatement`) d’informations médicamenteuses extraites de textes cliniques par LLM, avec une forte correspondance annoncée *[à vérifier]*. Pas de validation humaine ni de questionnaire.
- Infherno (Frei et al., EACL 2026) *[à vérifier]* : agent LLM qui génère des ressources FHIR à partir de notes libres, avec recherche terminologique et validation du schéma. Pas de validation humaine ni de questionnaire.
- PIGEON (JMIR, 2026) *[à vérifier]* : extraction d’informations issues de lettres de sortie, avec des données de référence vérifiées par des experts. Elle illustre la différence entre extraire un libellé et retrouver le code qui lui correspond. Une évaluation a posteriori et une validation par le praticien avant finalisation répondent à deux questions différentes.

# 8 Conséquences pour le projet

| Principe retenu | État au 17 décembre 2026 |
|---|---|
| Un compte rendu sous forme de Bundle FHIR de type `document`, aligné sur le guide HL7 Europe HDR | Fait. `Composition` de type LOINC 34105-7, 0 erreur au contrôle |
| Le préremplissage SDC part de données FHIR | Fait pour les prescriptions. Les autres rubriques sont relues dans l’interface, sans `$populate` |
| Validation du praticien, avec la phrase source de chaque valeur | Fait. Les rubriques sans alerte peuvent être validées ensemble, jamais les prescriptions ni les allergies |
| Des opérations FHIR standard, pour que l’IA ou le moteur SDC soient remplaçables | Fait pour SDC, la terminologie, le contrôle et le stockage. L’appel à l’IA est un service web simple |
| Document source en `DocumentReference` | Non fait. L’audio et la transcription ne sont pas enregistrés |
| Notions importantes codées, texte libre conservé | Fait en SNOMED CT, avec confirmation du praticien |
| Écran compact, lisible d’un coup d’œil | Fait. Non testé avec des médecins ni avec des assistants de recherche clinique *[à confirmer]* |
| Voix branchée dès l’itération 0 | Fait avec Whisper `small` |
| Sortie contrainte par un schéma, petit nombre de champs | Fait |
| Évaluation sur des cas fictifs avec réponses attendues | Faite par l’équipe. Reste la relecture médicale des réponses attendues |

# Sources

Les liens sont à ouvrir et à vérifier avant reprise dans le rapport final.

## Standards et réglementation

- HL7 FHIR R4, Questionnaire : https://hl7.org/fhir/R4/questionnaire.html 
- FHIR SDC, extraction : https://hl7.org/fhir/uv/sdc/en/extraction.html ; opération `$extract` : https://hl7.org/fhir/uv/sdc/en/OperationDefinition-QuestionnaireResponse-extract.html 
- HL7 Europe Hospital Discharge Report : https://hl7.eu/fhir/hdr/ ; Laboratory Report : https://build.fhir.org/ig/hl7-eu/laboratory/ 
- FR Core : https://build.fhir.org/ig/Interop-Sante/hl7.fhir.fr.core/ ; guides ANS : https://interop.esante.gouv.fr/ig/documentation/ 
- Règlement (UE) 2025/327 (EHDS), texte officiel : https://eur-lex.europa.eu/eli/reg/2025/327/oj ; calendrier d’application (Commission européenne) : https://health.ec.europa.eu/ehealth-digital-health-and-care/european-health-data-space-regulation-ehds_en 
- HL7 FHIR R4, Bundle : https://hl7.org/fhir/R4/bundle.html ; documents : https://hl7.org/fhir/R4/documents.html 
- HL7 FHIR R4, Composition : https://hl7.org/fhir/R4/composition.html ; Provenance : https://hl7.org/fhir/R4/provenance.html 
- HL7 FHIR R4, QuestionnaireResponse : https://hl7.org/fhir/R4/questionnaireresponse.html 
- FHIR SDC, préremplissage : https://hl7.org/fhir/uv/sdc/en/populate.html 
- HL7 Europe Hospital Discharge Report, conception : https://build.fhir.org/ig/hl7-eu/hdr/design.html ; définition de la `Composition` : https://build.fhir.org/ig/hl7-eu/hdr/StructureDefinition-composition-eu-hdr.html 
- HL7 FHIR R4, exemple d’absence d’allergie (`AllergyIntolerance`, SNOMED CT 716186003) : https://www.hl7.org/fhir/R4/allergyintolerance-nka.json.html 
- HL7 FHIR R4, service de terminologie *[à vérifier]* : https://hl7.org/fhir/R4/terminology-service.html ; opération `$expand` : https://hl7.org/fhir/R4/valueset-operation-expand.html 
- Lettre de liaison à la sortie : modèles et critères de l’indicateur HAS transmis par le Centre Antoine Lacassagne (R. Schiappa), novembre 2026 ; réunion du 3 décembre 2026 avec le commanditaire (retours sur l’architecture, la terminologie et le public visé)
- Terminologie utilisée par le prototype : serveur public de test https://tx.fhir.org/R4
- PARHAF, comptes rendus fictifs (Health Data Hub, CC BY 4.0) : https://huggingface.co/datasets/HealthDataHub/PARHAF-conclusion-annotated ; modèles PARTAGES : https://huggingface.co/HealthDataHub

## Articles scientifiques

- Yim et al., ACI-BENCH, *Scientific Data*, 2023 : https://www.nature.com/articles/s41597-023-02487-3 
- Revue systématique sur l’IA et la documentation clinique (129 études) *[à vérifier]* : https://pmc.ncbi.nlm.nih.gov/articles/PMC11605373/ 
- Extraction de résultats de laboratoire papier (OCR et extraction), *BMC Medical Infor-* *matics and Decision Making*, 2023 : https://bmcmedinformdecismak.biomedcentral.com/articles/10.1186/s12911-023-02346-6 
- Étude LLM et FHIR sur des lettres de sortie (Siepmann et al., 2025) *[à vérifier]* : https://pubmed.ncbi.nlm.nih.gov/42390385/ 
- Takayama et al., essai randomisé pilote sur la documentation assistée par LLM, *PLOS* *Digital Health*, 2026 : https://journals.plos.org/digitalhealth/article?id=10.1371/journal.pdig.0001799 ; prépublication : https://www.medrxiv.org/content/10.1101/2025.10.06.25337211.full.pdf 
- PIGEON, extraction de lettres de sortie vers FHIR, JMIR, 2026 *[à vérifier]* : https://www.jmir.org/2026/1/e92413/PDF 
- Li et al., FHIR-GPT, medRxiv, 2023 : https://medrxiv.org/content/10.1101/2023.10.17.23297028v3.full 
- Frei et al., Infherno, EACL 2026 *[à vérifier]* : https://arxiv.org/abs/2507.12261 
- Schmiedmayer et al., LLMonFHIR, *JACC: Advances*, 2025 *[à vérifier]* : https://www.ncbi.nlm.nih.gov/pmc/articles/PMC12144420/
