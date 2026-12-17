Ce document analyse ce qui existe concrètement et que l’on peut utiliser pour le projet : solutions commerciales, services cloud, outils open source et serveurs, ainsi que la brique transmise par le commanditaire. L’état de la connaissance (cadre réglementaire, principes de FHIR et de SDC, techniques, travaux de recherche) est traité dans le document « État de l’art ». La conception retenue pour le prototype est décrite dans le « Document technique ».

Les points marqués *[à vérifier]* n’ont pas pu être confirmés. La version 6 réunissait les travaux de l’équipe. Cette version 7 indique quels outils ont été retenus et ce que les essais ont donné, au 17 décembre 2026. Les fiches des solutions commerciales sont celles de la version 6. Nous distinguons les fonctions décrites par les éditeurs, les observations de l’équipe et les essais qui restent à réaliser. Les offres commerciales évoluent vite : elles seront revérifiées au moment de la spécification technique. Chaque lien doit être ouvert et relu avant que la référence ne soit reprise dans le rapport final.

# 1 Objet et méthode

L’analyse de l’existant répond à la question : que peut-on réellement utiliser pour construire le prototype, et où se situe notre projet ? Elle distingue :

1. les solutions commerciales et services cloud, et ce qui est déjà utilisé sur le terrain ;
2. les outils open source et serveurs, par étape de la chaîne, y compris la brique fournie par le commanditaire ;
3. une synthèse qui positionne le projet.

Un questionnaire SDC est une ressource FHIR et non un outil : seuls les logiciels qui le traitent sont analysés ici.

# 2 Solutions commerciales et services cloud

## 2.1 Solutions commerciales complètes

### 2.1.1 Nabla

Nabla propose une API de santé (Nabla Core API) capable de transcrire des consultations, de traiter la dictée médicale, de générer des notes cliniques, d’extraire des conditions médicales et de produire des données normalisées compatibles avec FHIR. Nabla est une entreprise française, et ses produits fonctionnent en français.

Rapport avec le projet : Nabla couvre la partie voix, transcription, informations cliniques structurées. Notre projet ajoute une étape spécifique : données extraites, questionnaire FHIR prérempli, validation du praticien. Il ne s’agit donc pas de concurrencer Nabla, mais d’étudier un workflow de structuration contrôlé par questionnaire.

### 2.1.2 Microsoft Dragon Copilot

Dragon Copilot (qui réunit Dragon Medical One et DAX) transforme des conversations ou des dictées médicales en brouillons de documentation clinique. Microsoft mentionne aussi la production de données cliniques discrètes (problèmes, diagnostics, autres éléments du dossier).

Rapport avec le projet : Dragon Copilot confirme l’intérêt de la saisie vocale, de la génération d’un brouillon, de la relecture par le médecin et de l’intégration dans le dossier. Notre POC s’intéresse en plus, explicitement, à la conversion en ressources FHIR après validation.

### 2.1.3 Abridge

Abridge transforme les conversations entre médecin et patient en documentation clinique structurée. Son approche insiste sur la vérification humaine et sur la possibilité de relier chaque information produite au passage de la conversation dont elle provient (« linked evidence »).

Idée à reprendre : afficher pour chaque champ la valeur proposée, l’extrait source et les actions possibles. Par exemple, pour la valeur « hypertension », l’extrait source serait « Le patient est suivi pour une hypertension connue », avec les actions accepter, modifier ou supprimer. Cette traçabilité est plus utile qu’une note générée sans indication de l’origine des informations.

### 2.1.4 Lifen (France)

Lifen est une entreprise française qui traite plusieurs millions de documents médicaux par mois pour les hôpitaux. Son module d’intégration utilise l’IA pour extraire des informations clés des documents (type de document, date d’intervention, séjour, identité du patient) et les classer dans le dossier. Son infrastructure repose sur FHIR, et un programme de R&D (Lifen DataLab) vise la structuration des comptes rendus pour la recherche. Ces éléments proviennent surtout d’articles de presse et de blog *[à vérifier]* : ils sont à recouper avec le site de l’entreprise.

Rapport avec le projet : Lifen montre que la structuration de documents médicaux français par IA est un besoin réel du marché. Elle porte surtout sur les métadonnées et le classement des documents, pas sur un formulaire clinique validé par le médecin.

## 2.2 Services cloud réutilisables

### 2.2.1 Amazon Textract

Service d’OCR et d’analyse documentaire capable d’extraire le texte, les tableaux, les paires champ et valeur et certaines relations dans un document.

Usage possible : résultat de laboratoire scanné, puis texte et tableau, puis analyse médicale, puis questionnaire FHIR. Textract ne réalise pas seul la compréhension clinique ni la génération des ressources FHIR.

### 2.2.2 Azure Text Analytics for Health

Service d’analyse de textes cliniques qui identifie les diagnostics, symptômes, médicaments, examens, les relations entre ces concepts, ainsi que la négation, la temporalité et le niveau de certitude. Il peut renvoyer ses résultats sous forme de Bundle FHIR ; un tel export ne démontre ni l’alignement HDR ni la validation du document de sortie. L’anglais est la langue principale ; le français fait partie des langues ajoutées ensuite, d’abord en préversion et en conteneur *[à vérifier]* (disponibilité actuelle en cloud).

Rapport avec le projet : c’est la brique texte médical, concepts cliniques, relations, données structurées. Il reste à ajouter le questionnaire, l’interface de validation, la correction par le praticien et l’enregistrement après validation.

### 2.2.3 AWS HealthLake

Entrepôt FHIR managé qui propose une analyse en langage naturel des documents `DocumentReference`. AWS indique que cette analyse peut produire ou relier des ressources `Observation`, `Condition` et des liens entre ressources. Le traitement s’appuie sur Amazon Comprehend Medical, conçu pour l’anglais *[à vérifier]* (support du français).

Rapport avec le projet : HealthLake couvre document clinique, extraction, ressources FHIR, mais sans contrôle humain intermédiaire. Notre projet ajoute ce contrôle par l’intermédiaire du questionnaire SDC.

## 2.3 Prototype industriel

- Formulaires SDC pilotés par la voix (Health Samurai, 2025) : chaque phrase dictée déclenche un LLM et une recherche terminologique pour remplir un formulaire SDC. C’est très proche de notre sujet ; la latence est le principal problème signalé et le code n’est pas public *[à vérifier]*.

## 2.4 Solutions déjà utilisées sur le terrain

Lors de la réunion du 3 décembre 2026, le commanditaire et le référent du Centre Antoine Lacassagne ont donné trois précisions qui situent le projet.

- Le Centre dispose déjà d’outils de dictée. Un outil qui s’ajouterait à côté serait peu utilisé ; il doit s’intégrer de façon sécurisée à ces outils.
- De nombreux industriels proposent des solutions qui font à peu près ce que la maquette montre. Le projet ne cherche donc pas à concurrencer un produit, mais à démontrer une chaîne standardisée et réutilisable.
- Le référent du Centre a déjà construit, avant l’arrivée des LLM, un outil interne de contrôle : un programme qui détecte, pour chaque type de lettre de sortie, la présence des éléments exigés par la HAS, et un tableau (type Excel) qui indique pour chaque document si l’élément est présent ou non. Cet outil a servi à relancer les unités qui respectaient peu l’obligation. Il doit être transmis à l’équipe ; son contenu n’a pas encore été analysé *[à confirmer]*.

Ce troisième point est précieux : il confirme un besoin réel (détecter automatiquement les éléments exigés) et ouvre un second public, le service qualité, en plus des praticiens.

# 3 Outils et briques réutilisables par étape

## 3.1 Transcription de la voix

- Whisper (OpenAI) et ses dérivés (faster-whisper, whisper.cpp, sherpa-onnx), open source et utilisables en local. Très bon en français, gratuit, fonctionne sur CPU. Limites : lent sans GPU sur les gros modèles, hallucinations possibles sur les silences, pas de vocabulaire médical dédié.
- Voxtral (Mistral), open source (Apache 2.0) et disponible par API. Français natif, versions légères, compréhension audio intégrée. Limite : pas de benchmark médical français publié trouvé.
- Les API cloud (Azure Speech, Google, AWS), payantes. Fiables, avec séparation des locuteurs et vocabulaire personnalisé. Limites : le coût et l’hébergement des données.
- Les solutions médicales commerciales (Nabla, Dragon), qui offrent un vocabulaire médical mais sont fermées et peu intégrables dans un POC étudiant.

Retour d’expérience de l’équipe : la réunion de cadrage (28 minutes) a été transcrite avec Whisper turbo sur CPU en une dizaine de minutes, avec une qualité correcte mais des erreurs sur les noms propres. Ce résultat justifie de brancher la voix dès l’itération 0, la qualité étant améliorée ensuite.

**Choix retenu.** faster-whisper, modèle `small`, sur processeur. Le modèle « base » a été remplacé avant la démonstration du 10 décembre. Une phrase courte prend environ 4 secondes. Avec une voix de synthèse claire, 5 noms de médicaments sur 12 sont mal écrits, et 9 sur 12 avec du bruit. Le médecin relit et corrige donc le texte avant l’extraction. Voxtral et les services cloud n’ont pas été essayés.

## 3.2 OCR (extension)

- PDF natifs : extraction directe du texte (pdfplumber, PyMuPDF), sans OCR ;
- OCR open source : Tesseract (faible sur les tableaux), docTR, PaddleOCR (meilleure gestion de la mise en page) ;
- API payantes : Amazon Textract, Azure Document Intelligence, Mistral OCR ;
- modèles vision-langage (Qwen-VL, olmOCR, etc.) : lisent et structurent en une passe, mais peuvent omettre ou réécrire des passages.

À choisir seulement si l’extension est lancée.

## 3.3 Extraction d’informations cliniques

- EDS-NLP (AP-HP, open source) : négation, hypothèse, dates et médicaments en français clinique. Ne produit pas directement un formulaire. Variantes de modèles : EDS-CamemBERT, DrBERT.
- LLM utilisables en local ou par API (Mistral, Llama, Qwen), avec une sortie contrainte par un schéma JSON. Le commanditaire cite Mistral comme exemple et attend « un petit LLM » qui tourne chez l’équipe.
- Services cloud : Azure Text Analytics for Health et Amazon Comprehend Medical (section 2.2).

**Choix retenu.** Qwen2.5 7B, exécuté en local avec Ollama, complété par des règles écrites en Python. Il a été comparé à deux modèles PARTAGES (Health Data Hub) sur 12 dictées fictives, dont 11 ont fait appel au modèle :

| Modèle | Cas exacts | Temps médian par texte |
|---|---|---|
| Qwen2.5 7B | 11 sur 11 | 5,9 s |
| PARTAGES Qwen3 1,7B | 5 sur 11 | 0,95 s |
| PARTAGES Qwen3 0,6B | 2 sur 11 | 1,9 s |

Les consignes avaient été mises au point avec Qwen2.5, ce qui l’avantage. Aucun modèle n’a été entraîné, comme convenu le 10 décembre. EDS-NLP et les services cloud n’ont pas été essayés.

## 3.4 Questionnaires SDC : outils de rendu et de traitement

Un questionnaire SDC est une ressource FHIR (voir l’état de l’art) ; les outils ci-dessous sont les logiciels qui l’affichent ou le traitent.

| Outil | Apport documenté | Décision au 17 décembre |
|---|---|---|
| Smart Forms (CSIRO, open source, React) | Rendu web, préremplissage, extraction et liaison à un `ValueSet` avec recherche sur un serveur de terminologie | Non utilisé. Piste si le rendu doit être généré depuis le questionnaire |
| LHC-Forms (NLM, open source) | Rendu web et éditeur de questionnaires | Non utilisé |
| Android FHIR SDK, Data Capture (Google, open source) | Rendu, préremplissage et extraction sur Android | Non utilisé, le POC fonctionne dans un navigateur |
| Formbox, ex-Aidbox Forms (Health Samurai, commercial) | Éditeur et moteur de formulaires fondés sur `Questionnaire` | Point de comparaison |
| Maquette de l’équipe | Une ligne par information, phrase source surlignée, points à traiter regroupés | **Retenue** |

Le critère de choix était concret : le praticien doit voir « deux prescriptions, une durée manquante », ouvrir la ligne, corriger B et valider la section. La maquette le permet et transmet la correction à HAPI dans la `QuestionnaireResponse`.

À notre connaissance, aucun de ces outils n’affiche en standard l’état « proposé / incertain / absent » demandé par le sujet *[à vérifier]*. C’est la raison d’une interface propre au projet. En contrepartie, elle n’est pas générée automatiquement à partir du questionnaire.

## 3.5 Serveurs FHIR

- HAPI FHIR JPA Server (open source, Java) : le plus répandu, image Docker prête, validation de profils ;
- Medplum (open source, TypeScript) : serveur et composants React ;
- AWS HealthLake et Azure Health Data Services (cloud, payants) : entrepôts managés.

**Choix retenu.** HAPI FHIR, en Docker, avec le profil `qe` (section 3.7).

## 3.6 Serveurs de terminologie

Un serveur de terminologie répond à des opérations FHIR standard (recherche dans un ensemble de valeurs, vérification d’un code). Il est nécessaire pour proposer au praticien une liste de substances ou de médicaments codés, et pour corriger un code (voir l’état de l’art, section 3.4). Trois options ont été relevées :

- le serveur public de HL7 (tx.fhir.org), pratique pour tester, retenu pour le POC ;
- le serveur multi-terminologies de l’ANS, qui publie les terminologies de santé de référence en France ; ses conditions d’accès sont à vérifier *[à vérifier]* ;
- des terminologies chargées dans le HAPI du commanditaire ; SNOMED CT demande une licence, dont les conditions pour un projet étudiant sont à vérifier *[à vérifier]*. Snowstorm, serveur open source dédié à SNOMED CT, est une autre piste *[à vérifier]*.

**Choix retenu pour le POC.** Le serveur public de HL7. La maquette y cherche les concepts SNOMED CT avec `$expand` : pour « pénicilline », le praticien choisit par exemple le concept 764146007 et conserve « possible » comme certitude clinique. Un petit relais local vérifie aussi les codes LOINC et SNOMED CT pendant le contrôle du document. Il garde les réponses sur disque et ne transmet que des codes et leurs libellés, jamais de données du patient.

Ce serveur est un service de test, sans garantie de disponibilité. Pour une mise en production, le choix du serveur et la licence SNOMED CT restent à décider avec le commanditaire *[à confirmer]*.

## 3.7 Brique fournie par le commanditaire : HAPI FHIR avec moteur de questionnaires

Le commanditaire a transmis le dépôt `hl7-eu/hapi-fhir-jpaserver-starter`, branche `questionnaire-processor`. Après lecture de son contenu :

- c’est le serveur HAPI FHIR JPA standard (version 8.0.0), accompagné d’un profil de configuration `qe` (*Questionnaire Engine*) ;
- d’après le README du dépôt, ce profil fournit la configuration minimale pour utiliser les opérations de questionnaire comme `$populate` et `$extract` : il active le module Clinical Reasoning de HAPI et autorise les ressources `Questionnaire`, `QuestionnaireResponse`, `StructureDefinition`, `ValueSet`, `Library`, etc. ;
- il se lance en Docker, avec les variables `SPRING_PROFILES_ACTIVE=qe` et `SPRING_CONFIG_ADDITIONAL_LOCATION=/profiles/` ; un exemple avec PostgreSQL est donné dans le README.

L’équipe a repris cette configuration `qe` avec l’image publique `hapiproject/hapi`, version 9.0.0. La branche `questionnaire-processor` elle-même n’a pas été exécutée.

| Question posée le 3 décembre | Réponse obtenue |
|---|---|
| La configuration permet-elle de reprendre deux prescriptions du brouillon avec `$populate` ? | Oui. Le brouillon est transmis comme contexte, sans être enregistré. Chaque prescription garde sa durée, une durée non dictée reste vide |
| Quel mode d’extraction fonctionne ? | L’extraction par définition (`itemExtractionContext` et `definition`) |
| Que renvoie `$extract` ? | Un Bundle de type `transaction`, avec une `MedicationRequest` par prescription. Le document final est assemblé par le navigateur |
| Le moteur et l’entrepôt peuvent-ils partager une installation ? | Oui, un seul serveur HAPI suffit |

Ce que le dépôt ne contient pas : une interface de validation, l’extraction de texte par un LLM, un questionnaire ou un modèle de compte rendu de sortie, ni la production d’un Bundle de type `document`. L’équipe a écrit ces éléments. Les autres variantes de `$populate` et de `$extract` n’ont pas été testées.

Le 3 décembre, le commanditaire a précisé le montage attendu : le navigateur, un worker pour l’IA, le moteur de questionnaires open source de HL7 Europe et le serveur HAPI, sans brique intermédiaire ni base de données applicative. Le HAPI sert d’entrepôt unique, y compris pour les fichiers audio, qui doivent s’y ranger comme des documents de référence avec une pièce jointe. Ce dernier point n’est pas encore réalisé.

## 3.8 Essai de la brique : résultats

Le protocole de la version 6 a été exécuté sur des cas fictifs, d’abord avec un brouillon préparé à la main, puis à partir d’une dictée.

| Étape | Résultat observé |
|---|---|
| 1. Identifier le serveur | HAPI FHIR Server 9.0.0, FHIR R4 (4.0.1) |
| 2. Préremplir | Deux prescriptions distinctes. A garde sa durée, celle de B reste vide |
| 3. Corriger et coder | « 3 jours » ajouté à B seulement. Code de la pénicilline choisi, allergie toujours `unconfirmed` |
| 4. Extraire | Une `MedicationRequest` par prescription, chacune avec sa durée. Un écart de produit, de durée ou de patient bloque la suite |
| 5. Restituer | `Composition` en première entrée. 0 erreur HDR, 3 ou 4 avertissements selon la lettre. Cinq lettres fictives déposées depuis la maquette les 16 et 17 décembre. La dernière, relue dans HAPI, est identique au fichier approuvé (15 entrées) |

Les avertissements restants concernent la classe de séjour `AMB`, absente de la liste HDR, et des listes de valeurs européennes (eHDSI) non publiées sur le serveur utilisé.

## 3.9 Du premier dépôt au prototype actuel

Le premier dépôt du 3 décembre rejouait la chaîne sans serveur : l’extraction, `$populate` et les décisions du praticien étaient simulées. Au 17 décembre :

- **Réel et testé :** transcription, extraction par Qwen, `$populate`, `$extract`, recherche de codes, contrôle HDR, dépôt et réouverture dans HAPI. 80 tests Python et 10 tests Node passent.
- **Simulé :** le patient, le séjour, le médecin et l’envoi au médecin traitant. Dans les tests automatiques, les décisions du relecteur sont aussi simulées.
- **Absent :** l’enregistrement de l’audio et de la transcription dans HAPI, la mesure avec des voix humaines, l’essai avec des médecins et la comparaison aux douze critères de l’indicateur HAS.

# 4 Synthèse et positionnement

Les briques existent déjà séparément :

- transcription médicale : Nabla, Dragon Copilot, Abridge, Whisper, Voxtral ;
- OCR : Amazon Textract, docTR, PaddleOCR ;
- extraction clinique : Azure Text Analytics for Health, EDS-NLP, LLM ;
- questionnaires SDC : Smart Forms, LHC-Forms ;
- serveur FHIR avec opérations de questionnaire : HAPI FHIR, profil `qe` fourni par le commanditaire.

Les solutions commerciales produisent surtout du texte relu par le médecin, ou des ressources FHIR sans étape de validation formelle. Les travaux de recherche (voir l’état de l’art) génèrent directement des ressources FHIR. Aucun projet public trouvé ne réalise la chaîne complète voix, brouillon de compte rendu, questionnaire SDC prérempli, validation champ par champ, document FHIR (recherche non exhaustive).

Le commanditaire indique en outre que beaucoup d’industriels proposent déjà des solutions proches. Le positionnement du projet n’est donc pas un produit de plus, mais un démonstrateur de la chaîne complète dont les interfaces, entièrement en FHIR, sont réutilisables : on peut partir d’un texte venu d’un autre outil, ou changer l’IA ou le moteur de questionnaires, sans refaire le reste.

| Besoin du POC | Choix retenu | Ce que l’équipe a construit |
|---|---|---|
| Dictée en français | faster-whisper `small` en local, micro, fichier audio ou texte | Service de transcription et texte corrigeable |
| Brouillon de lettre | Qwen2.5 7B et règles Python | Lien entre chaque donnée et sa phrase, absences et doutes conservés, évaluation |
| Préremplissage et relecture | HAPI (profil `qe`) et maquette web | Questionnaire des prescriptions et écran de relecture |
| Terminologie | tx.fhir.org | Recherche par ligne, confirmation par le praticien, relais de vérification |
| Document final | HAPI et profil HL7 Europe HDR 1.0.0 | Assemblage du document, contrôle bloquant, relecture de la copie |

**Ce que l’on peut montrer.** A conserve sa durée, B reçoit « 3 jours » et l’allergie reste possible, dans la lettre comme dans la copie relue depuis HAPI. Le même parcours fonctionne à partir d’un texte ou d’un audio.

Ce qui reste à faire :

1. enregistrer l’audio et la transcription en `DocumentReference` ;
2. mesurer la transcription avec de vraies voix et le temps de relecture avec des médecins ;
3. comparer la lettre aux douze critères de l’indicateur HAS ;
4. étendre le questionnaire SDC au-delà des prescriptions, si le commanditaire le souhaite ;
5. choisir le serveur de terminologie d’un futur déploiement.

Problématique : comment intégrer la transcription vocale, l’extraction d’informations cliniques et les standards FHIR SDC afin de produire un compte rendu structuré, vérifiable et validé par un praticien ?

# Sources

Les liens sont à ouvrir et à vérifier avant reprise dans le rapport final. Les articles de presse et de blog (Lifen) ne sont donnés qu’à titre indicatif.

## Solutions commerciales et services

- Nabla Core API : https://docs.nabla.com/2024-04-22/guides/intro 
- Microsoft Dragon Copilot : https://learn.microsoft.com/en-us/industry/healthcare/dragon-copilot/about/ 
- Abridge, évaluation scientifique : https://www.abridge.com/ai/science-ai-evaluation 
- Lifen (indicatif) : https://www.frenchweb.fr/lifen-la-startup-qui-digitalise-lhopital-sans-jamais-apparaitre-a-lecran/454591 ; https://www.frenchweb.fr/lifen-investit-15-millions-deuros-pour-structurer-les-donnees-avec-lia/449136 ; https://medium.com/lifen-engineering/building-scalable-healthcare-integrations-with-fhir-and-serverless-functions-fbbe4a24aaf1 
- Amazon Textract : https://aws.amazon.com/textract/faqs/ 
- Azure Text Analytics for Health : https://learn.microsoft.com/en-us/azure/ai-services/language-service/text-analytics-for-health/overview 
- AWS HealthLake, NLP intégré : https://docs.aws.amazon.com/healthlake/latest/devguide/integrating-nlp.html 
- Health Samurai, formulaires SDC pilotés par la voix : https://www.health-samurai.io/events/sdc-in-production-webinar/03-voice-native-smart-forms-and-gp-ccmp 
## Outils

- Smart Forms (CSIRO) : https://smartforms.csiro.au/docs/ 
- LHC-Forms (NLM) : https://lhcforms.nlm.nih.gov/ 
- Android FHIR SDK, Data Capture : https://developers.google.com/open-health-stack/android-fhir/data-capture 
- EDS-NLP (AP-HP) : https://github.com/aphp/edsnlp 
- HAPI FHIR : https://hapifhir.io/ ; Medplum : https://www.medplum.com/ 
- Réunion du 3 décembre 2026 avec le commanditaire et le référent du Centre Antoine Lacassagne (outils déjà en place, solutions industrielles, outil interne de contrôle) ; documents du Centre transmis en novembre 2026
- HL7 FHIR R4, service de terminologie *[à vérifier]* : https://hl7.org/fhir/R4/terminology-service.html ; serveur public de HL7 : https://tx.fhir.org 
- Guide HL7 Europe HDR (profil de la `Composition`) : https://build.fhir.org/ig/hl7-eu/hdr/StructureDefinition-composition-eu-hdr.html 
- Dépôt transmis par le commanditaire (HAPI FHIR, profil `qe`) : https://github.com/hl7-eu/hapi-fhir-jpaserver-starter/tree/questionnaire-processor (contenu lu à partir de l’archive fournie)
