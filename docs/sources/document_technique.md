Destinataires : Luc Chatty (Fyrstain, commanditaire), Mme Imen Meghdiche (ISIS, tutrice académique) et Renaud Schiappa (Centre Antoine Lacassagne, référent métier).

Ce document décrit le prototype tel qu’il fonctionne au 17 décembre 2026 : ses briques, les objets FHIR à chaque étape, les opérations `$populate` et `$extract`, les contrôles, les mesures et les limites. Il remplace la version 6, qui décrivait une cible, et son annexe SDC du 16 décembre. L’état de la connaissance est dans l’« État de l’art », les outils dans l’« Analyse de l’existant ». Les points marqués *[à confirmer]* sont à valider avec le commanditaire.

# 1 En bref

Le médecin dicte sa lettre de sortie. Le prototype propose les informations, montre la phrase qui justifie chacune, et attend la décision du médecin. La lettre approuvée devient un document FHIR au format européen, contrôlé puis enregistré.

| Demande du commanditaire | État au 17 décembre 2026 |
|---|---|
| Parcours complet, de la voix au document FHIR | Fait |
| Relecture humaine obligatoire | Fait. Aucun document n’est créé sans approbation |
| Opérations standard `$populate` et `$extract` | Fait pour les prescriptions |
| Codage avec un serveur de terminologie | Fait : diagnostic, acte, allergie, médicament |
| Contrôle du format européen (HDR 1.0.0) | 0 erreur, 3 ou 4 avertissements selon la lettre |
| Évaluation sur des textes réalistes (PARTAGES) | Fait sur des textes écrits. Pas encore avec une voix humaine |
| Audio et transcription dans HAPI | Non fait |

Le cas de démonstration est une patiente fictive opérée du sein en ambulatoire. Le POC ne traite aucune donnée réelle et ne remplace pas une décision médicale.

# 2 Architecture

[figure composants] Figure 1 : les composants. Le navigateur enchaîne les appels. Il n’y a ni serveur d’application, ni base de données, ni authentification, conformément à la décision du 3 décembre.

| Composant | Rôle |
|---|---|
| Navigateur | Un seul fichier HTML : écrans, relecture, appels FHIR, assemblage du document |
| Worker Python, port 8001 | `POST /transcrire` (faster-whisper `small`), `POST /structurer` (Qwen2.5 7B et règles), `POST /suivi` (examens, soins, rendez-vous, côté, dates) |
| HAPI FHIR 9.0.0, port 8090 | Moteur de questionnaires et entrepôt. Configuration `qe` de la brique du commanditaire, image publique `hapiproject/hapi` |
| Relais terminologique | Transmet les codes à vérifier à tx.fhir.org et garde les réponses sur disque |
| tx.fhir.org | Serveur public de test de HL7, pour chercher et vérifier les codes SNOMED CT et LOINC |

**Ce qui sort du poste.** La transcription et l’extraction sont locales. Seuls des termes de recherche, des codes et leurs libellés partent vers tx.fhir.org. Le relais refuse toute autre demande. Le médecin ne doit jamais saisir de nom dans la recherche de code.

**Ce qui est remplaçable.** Le modèle se change par la variable `FYRSTAIN_OLLAMA_MODEL`. Un texte venu d’un autre outil entre au même point qu’une transcription. L’appel à l’IA est un service web simple, pas une opération FHIR.

# 3 Le parcours, appel par appel

[figure sequence] Figure 2 : parcours nominal. Les flèches pointillées sont des réponses. L’appel `POST /suivi`, qui complète l’extraction, n’est pas dessiné. Les vérifications de codes passent par le relais.

Si HAPI ne répond pas, la dictée et les corrections sont conservées et le médecin peut continuer. Les prescriptions sont alors préparées par la maquette, sans les opérations SDC, et l’écran l’indique. Le contrôle HDR et le dépôt attendent le retour de HAPI.

# 4 Les objets FHIR

[figure objets] Figure 3 : de la transcription au document enregistré.

| Information | Ressource | Règle |
|---|---|---|
| Patiente, séjour, médecins, centre | `Patient`, `Encounter`, `Practitioner`, `Organization` | Données fictives saisies au premier écran |
| Diagnostic codé | `Condition` | Créé seulement si le médecin confirme un code |
| Acte réalisé | `Procedure` | Même règle. Un acte prévu n’est pas une `Procedure` |
| Allergie | `AllergyIntolerance` | Une allergie possible reste `unconfirmed` |
| Prescription | `MedicationRequest` | Dose, quantité, rythme, voie, durée et condition. Statut `draft` jusqu’à la décision du client |
| Résultat en attente | `DiagnosticReport` | Séparé de l’acte |
| Examen, soin, consultation | `ServiceRequest`, rattaché à un `CarePlan` | `Appointment` seulement si l’heure de début et de fin est connue |
| Trace de la relecture | `QuestionnaireResponse` | Valeur proposée, valeur relue, décision et code |
| Origine du document | `Provenance` | Auteur et heure de création |

Le Bundle est de type `document`. La `Composition` vient en premier, au statut `final`, avec le type LOINC 34105-7. Chaque section porte un code : motif 46239-0, synthèse 8648-8, actes 10185-7, allergies 48765-2, traitement habituel 10160-0, prescriptions 75311-1, résultats en attente 30954-2, planification 18776-5. Les rubriques propres à la lettre française portent un code local déclaré.

# 5 `$populate` et `$extract`

Les deux opérations concernent le questionnaire des prescriptions, version 0.4.0. Elles sont appelées quand le mode « HAPI local » est choisi et que la dictée contient une prescription.

## 5.1 Préremplir : `Questionnaire/$populate`

1. Le worker propose les prescriptions. Le navigateur en fait un brouillon FHIR.
2. `peupler()` envoie à HAPI le `Questionnaire`, la référence de la patiente et le brouillon. Rien n’est enregistré à cette étape.
3. HAPI lit le brouillon avec les expressions FHIRPath du questionnaire et renvoie une `QuestionnaireResponse` : un groupe par prescription, avec le produit et la durée.
4. Le navigateur compare la réponse au brouillon. Une durée non dictée reste vide.

```json
{ "linkId": "duree-jours", "type": "quantity",
  "extension": [ { "url": ".../sdc-questionnaire-initialExpression",
    "valueExpression": { "language": "text/fhirpath",
      "expression": "%rx.dosageInstruction.timing.repeat.bounds.ofType(Duration)..." } } ],
  "definition": ".../MedicationRequest#MedicationRequest
                 .dosageInstruction.timing.repeat.boundsDuration" }
```

Dans cet exemple abrégé, `initialExpression` sert à remplir le champ et `definition` sert à l’extraire.

## 5.2 Extraire : `QuestionnaireResponse/$extract`

1. Après l’approbation, `extraire()` envoie le formulaire corrigé et son questionnaire.
2. HAPI renvoie un Bundle de type `transaction`, avec une `MedicationRequest` par prescription.
3. Le navigateur vérifie le produit, la durée et la patiente. Un écart bloque la suite.
4. `makeBundle()` ajoute la posologie relue et le code, puis assemble le document.

## 5.3 Ce que SDC ne fait pas encore

Le motif, la synthèse, les actes, les allergies et le suivi sont relus dans la maquette, sans passer par `$populate`. Étendre le questionnaire à ces rubriques est possible. Ce choix est à faire avec le commanditaire *[à confirmer]*.

# 6 Comment une information est proposée

1. **Transcription.** Whisper `small` écrit le texte. Le médecin le corrige.
2. **Découpage.** Le code lit les titres du compte rendu, ou sépare les phrases d’une dictée libre.
3. **Classement.** Les phrases évidentes sont traitées par des règles. Qwen classe les autres et nomme les médicaments, dans un format JSON imposé.
4. **Posologie.** La dose, le rythme et la durée sont relus mot pour mot par le code. Non dictés, ils restent vides.
5. **Contrôle.** Une proposition absente de la dictée est refusée.
6. **Passages à relire.** Une phrase non classée ou douteuse est montrée au médecin et bloque l’approbation.

Le contrôle de l’étape 5 vérifie que les mots ont été dictés, pas qu’ils sont médicalement justes. Qwen ne donne pas de score de confiance.

# 7 La relecture

| Écran | Ce que fait le médecin |
|---|---|
| Séjour | Vérifie l’identité et les dates, puis confirme |
| Dictée | Dicte, importe un audio ou colle un texte, puis corrige |
| Relecture | Traite les points signalés, voit la phrase source, modifie, associe un code, valide chaque section |
| Lettre | Relit la version finale, l’approuve, la dépose et rouvre la copie enregistrée |

- Une information par ligne, avec trois gestes : **Source**, **Modifier**, **Associer un code**.
- Une durée manquante bloque la validation. Une durée exige une unité : jours, semaines ou mois.
- Les prescriptions, les allergies et les points ouverts ne sont jamais validés en groupe.
- Le parcours d’exemple demande 4 clics de relecture quand rien n’est à corriger (6 auparavant), et 6 avec une durée et une allergie à préciser (10 auparavant). Ce comptage est simulé.
- Après l’approbation, l’écran des décisions affiche le temps de relecture et les valeurs acceptées, corrigées ou ajoutées.

L’interface reprend les couleurs, les polices et le logo du site de Fyrstain, en attendant la charte annoncée. Recharger la page efface la relecture en cours.

# 8 Terminologie

Le médecin cherche un terme court, par exemple « pénicilline ». La maquette interroge `ValueSet/$expand`. Le médecin choisit le concept et le confirme. Le système, la version, le code et le libellé sont conservés à côté du texte dicté.

| Champ | Recherche | Code SNOMED CT |
|---|---|---|
| Motif | breast cancer | 254837009 |
| Acte | lumpectomy | 735085002 |
| Allergie | pénicilline | 764146007 |
| Médicament | paracetamol | 777067000 |

Les libellés sont souvent en anglais. Le texte seul est conservé si aucun concept ne convient ou si le serveur est indisponible. Le serveur public convient au POC, pas à une mise en production *[à confirmer]*.

# 9 Contrôle européen et dépôt

Avant tout dépôt, HAPI contrôle la `Composition` puis le Bundle avec les profils HL7 Europe HDR 1.0.0. Une erreur bloque l’enregistrement.

| | Erreurs | Avertissements |
|---|---|---|
| Contrôle d’origine (16 décembre) | 0 | 55 |
| Avec la vérification des codes et la langue du texte | 0 | 3 |
| Dernière lettre déposée (17 décembre) | 0 | 3 |

Une lettre avec un diagnostic codé donne un avertissement de plus. Aucune information médicale n’a été modifiée pour obtenir ce résultat. Les avertissements restants :

- **Classe de séjour `AMB`.** Elle ne figure pas dans la liste européenne, qui contient `SS` (séjour court). Question posée au commanditaire : faut-il utiliser `SS` pour une chirurgie ambulatoire *[à confirmer]* ?
- **Listes eHDSI.** Deux listes de valeurs européennes ne sont pas publiées sur le serveur utilisé.

Le dépôt utilise l’identifiant de la lettre pour éviter les doublons. La copie est ensuite relue et comparée au document approuvé. Le 17 décembre, la dernière lettre relue dans HAPI contient les mêmes 15 entrées que le fichier approuvé.

Ce contrôle montre que le document respecte les règles techniques testées. Il ne constitue pas une certification EHDS et ne dit rien de la justesse médicale.

# 10 Mesures

## 10.1 Extraction sur des comptes rendus écrits

Huit comptes rendus fictifs PARHAF, jamais vus pendant le développement, mesurés le 16 décembre :

| | Qwen seul | Premier worker | Worker actuel |
|---|---|---|---|
| F1 (motif, allergies, conclusion, prescriptions) | 70,7 % | 69,8 % | **97,4 %** |
| Médicaments corrects / oubliés / ajoutés à tort | 11 / 0 / 5 | 9 / 2 / 5 | 11 / 0 / 0 |
| Allergies correctes | 4 sur 8 | 7 sur 8 | 8 sur 8 |
| Temps médian par texte | 21,6 s | 117,8 s | 9,4 s |

Ces textes ont ensuite servi à corriger le worker. Le score actuel, 98,2 %, n’est donc plus une mesure indépendante.

## 10.2 Dictées pièges

Soixante dictées écrites pour mettre le modèle en difficulté, 111 points vérifiés : 92 corrects, 2 signalés au médecin, 17 faux ou oubliés sans avertissement. Aucun médicament inventé. Ce résultat n’est pas un taux d’erreur habituel.

## 10.3 Transcription

Huit phrases lues par une voix de synthèse, avec 12 noms de médicaments : 5 noms mal écrits avec un son clair, 9 avec du bruit. « 1 gramme trois fois par jour » est devenu « 1,3g par jour ».

## 10.4 Choix du modèle

Sur 11 dictées fictives, Qwen2.5 7B traite 11 cas sans erreur, PARTAGES Qwen3 1,7B en traite 5 et PARTAGES Qwen3 0,6B en traite 2. Les consignes avaient été réglées avec Qwen2.5, ce qui l’avantage.

# 11 Limites

- **Transcription.** Un nom de médicament ou une dose mal transcrits sont recopiés sans alerte. Relire le texte avant l’extraction est indispensable.
- **Pas de connaissance médicale.** L’alerte fonctionne pour un produit identique ou un synonyme connu. Elle ne relie pas l’amoxicilline à une allergie à la pénicilline et ne signale pas une dose anormale.
- **Phrases mal comprises.** « L’allergie a été écartée » devient une allergie confirmée. « Elle rentre avec de l’énoxaparine » devient un traitement habituel.
- **Dictée sans ponctuation.** Une information peut disparaître sans être signalée. Une allergie au latex a été perdue dans un essai.
- **Spécialités.** Les règles sont écrites pour la sénologie. Ailleurs, le traitement prend 34 à 90 secondes au lieu de 8, et les antécédents n’ont pas de rubrique.
- **Évaluation.** Aucune voix humaine, aucun médecin chronométré, aucune réponse attendue relue par un médecin.

# 12 Vérifier le prototype

80 tests Python et 10 tests Node couvrent l’extraction, les prescriptions, le suivi, l’interface, les deux opérations SDC et le contrôle HDR. Les principaux :

```powershell
python -B -X utf8 -m unittest discover -s tests
node tests/test_dictee_sdc.mjs          # $populate, correction, $extract
node tests/test_codage_sdc.mjs --libre  # codes et contrôle HDR
```

Le cas de recette : la durée de A est dictée, celle de B ne l’est pas. B reste vide, le médecin saisit « 3 jours », et seule la prescription B reçoit cette durée. L’allergie possible reste non confirmée. La démonstration pas à pas est dans `docs/recette.md`.

# 13 Reste à faire et points à confirmer

**Travaux de l’équipe, avant le 17 janvier 2027 :**

- enregistrer l’audio et la transcription relue en `DocumentReference` ;
- signaler tout passage dicté qui n’apparaît ni dans la lettre ni dans les passages à relire ;
- mesurer la transcription avec des voix humaines ;
- mesurer le temps de relecture avec des médecins ou des assistants de recherche clinique ;
- comparer la lettre aux douze critères de l’indicateur HAS.

**Questions au commanditaire :**

- `SS` ou `AMB` pour une chirurgie ambulatoire ;
- statut des prescriptions : `draft` ou `active` dans une lettre approuvée ;
- questionnaire SDC limité aux prescriptions ou étendu à toutes les rubriques ;
- public visé en premier : médecin, assistant de recherche clinique ou service qualité ;
- serveur de terminologie et licence SNOMED CT pour un futur déploiement.

**Documents de référence.** Comptes rendus des cinq réunions, du 14 octobre au 10 décembre 2026. Guide HL7 Europe HDR : https://hl7.eu/fhir/hdr/ ; FHIR SDC, préremplissage : https://hl7.org/fhir/uv/sdc/en/populate.html ; extraction : https://hl7.org/fhir/uv/sdc/en/extraction.html ; corpus PARHAF (Health Data Hub, CC BY 4.0) : https://huggingface.co/HealthDataHub
