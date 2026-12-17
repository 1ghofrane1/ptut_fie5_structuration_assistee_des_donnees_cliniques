# Fyrstain — POC de lettre de sortie en sénologie

Ce projet transforme une dictée fictive en propositions de lettre de sortie. Le parcours est : audio → transcription avec Whisper small (ou texte déjà transcrit) → structuration avec Qwen2.5:7b via Ollama → relecture médicale → Bundle FHIR `document` → contrôle HDR et dépôt sur HAPI local. Le médecin vérifie et corrige les propositions avant la génération du document.

**État au 17 décembre 2026.** Le parcours fonctionne de bout en bout sur des cas fictifs. Contrôle européen HDR 1.0.0 : 0 erreur, 3 ou 4 avertissements selon la lettre. Les limites mesurées sont dans [Fonctionnement et limites du modèle](docs/limites_modele.md).

## Documents

| Document | Contenu |
|---|---|
| [Note de cadrage v5](00_note_de_cadrage_v5.pdf) | Objectifs, périmètre, planning, risques, points à confirmer |
| [État de l’art v7](01_etat_de_l_art_v7.pdf) | Réglementation, FHIR, SDC, techniques |
| [Analyse de l’existant v7](02_analyse_de_l_existant_v7.pdf) | Outils comparés, choix, essais de la brique HAPI |
| [Document technique v7](03_document_technique_v7.pdf) | Architecture, `$populate`, `$extract`, contrôles, mesures, limites |
| [Poster A2](docs/poster_fyrstain_A2.pdf) | Présentation générale |
| [Recette](docs/recette.md) | Démonstration pas à pas |
| [Textes anglais](docs/briefings_EN.md) | Contenu des deux présentations demandées |

Les sources modifiables des PDF sont dans [`docs/sources`](docs/sources). Pour les régénérer : `python -X utf8 docs/sources/generer_pdf.py`. Les versions v4 et v6 sont conservées comme historique.

## Choix du modèle d’extraction

La [comparaison directe des six modèles](tests/qwen_direct/README.md) utilise douze comptes rendus entiers de sénologie, sans le worker. Les rapports permettent de vérifier chaque réponse brute en regard du texte original et des champs attendus. Les essais du parcours applicatif mesurent séparément l’effet des règles du worker.

L'[évaluation du worker](docs/evaluation_worker.md) compare Qwen seul, le worker initial et le worker optimisé. Sur 8 comptes rendus jamais vus pendant le développement, le F1 est de 70,7 %, 69,8 % et 97,4 %. Ces textes ont ensuite servi à une correction : le score actuel, 98,2 %, n’est plus une mesure indépendante.

## Démarrer sous Windows

Prérequis : Docker Desktop, l'environnement Python `.venv-audio` et Ollama. Node.js sert aux tests FHIR ci-dessous. Installer le modèle une fois avec `ollama pull qwen2.5:7b`. Ouvrir deux terminaux PowerShell à la racine du dépôt.

**Terminal 1 — HAPI et maquette :**

```powershell
docker compose -f infra/compose.yaml up -d
.\infra\lancer-maquette.ps1 -Projet "$PWD"
```

La première commande démarre HAPI (port 8090) et le relais terminologique. La base de HAPI est en mémoire : arrêter le conteneur ou redémarrer le poste efface les lettres déposées. Le port 8090 doit être libre : l'ancien conteneur `ptut-fhir` ne doit pas tourner en même temps.

Le lanceur vérifie HAPI et le préremplissage des prescriptions, puis sert la maquette sur `http://127.0.0.1:8000`.

**Terminal 2 — transcription et structuration :**

```powershell
.\.venv-audio\Scripts\python.exe .\worker\serveur_audio.py
```

Attendre `Running on http://127.0.0.1:8001`, puis ouvrir [la maquette](http://127.0.0.1:8000/web/Maquette_Fyrstain_V6.html). Après une modification du worker, redémarrer ce deuxième serveur et actualiser la page avec **Ctrl + F5**.

## Essayer le parcours

Pour la démonstration du 18 décembre, suivre la [recette pas à pas](docs/recette.md). Le bouton **Charger une dictée libre fictive** permet de tester le worker sans micro. Après validation, **Télécharger le rapport HDR** fournit les résultats de chaque profil et la référence du dépôt confirmé.

Le [document technique](03_document_technique_v7.pdf) détaille les appels et les contrôles. Le [protocole PARTAGES et Whisper](docs/partages.md) explique comment mesurer une lecture à voix haute.

1. Dans **Dictée**, importer un audio fictif, utiliser le micro ou saisir un texte. Relire et corriger la transcription avant **Préparer la relecture**. Un exemple de texte est disponible dans [`tests/dictee/dictee_martin_contextuelle.txt`](tests/dictee/dictee_martin_contextuelle.txt).
2. Dans **Relecture médicale**, vérifier chaque proposition et sa phrase source. Compléter une durée absente seulement après décision du praticien. Une allergie suspectée doit garder le statut incertain. Les passages libres détectés comme cliniques bloquent l'approbation jusqu'à leur traitement.
3. Dans **Lettre**, vérifier le document, l'approuver et télécharger le JSON. Contrôler `Bundle.type = document`, la `Composition` en première entrée, ainsi que les prescriptions et les statuts d'allergie. Cliquer sur **Contrôler et déposer dans HAPI**, puis **Rouvrir la lettre enregistrée** pour comparer le document stocké à celui approuvé.

Le patient, le séjour et les dates préremplis dans la maquette sont fictifs : les vérifier pour chaque essai. Un Bundle validé sans erreur structurelle ne garantit pas la justesse clinique de son contenu.

## Utilisation des opérations FHIR SDC `$populate` et `$extract`

**Oui, les deux opérations sont appelées par la maquette en mode « HAPI local · port 8090 » pour un cas contenant des prescriptions.** Elles concernent actuellement le questionnaire des **prescriptions de sortie**, pas l'ensemble des rubriques de la lettre. Le serveur cible est `http://localhost:8090/fhir`.

| Opération | Quand dans le parcours | Appel dans le code | Résultat utilisé |
| --- | --- | --- | --- |
| `Questionnaire/$populate` | Après **Préparer la relecture**, une fois les propositions issues de la dictée préparées | `peupler()` dans [`web/Maquette_Fyrstain_V6.html`](web/Maquette_Fyrstain_V6.html) | Un `QuestionnaireResponse` prérempli : produit et durée dictée pour chaque prescription ; une durée absente reste vide. |
| `QuestionnaireResponse/$extract` | Après la relecture et **Approuver la lettre** | `extraire()` dans le même fichier | Un Bundle FHIR de type `transaction` contenant les `MedicationRequest` extraites des réponses corrigées. La maquette vérifie ces prescriptions, puis assemble elle-même le Bundle final de type `document`, avec la `Composition` en première entrée. |

`$populate` reçoit le `Questionnaire`, le patient et un brouillon FHIR comme contexte. `$extract` reçoit le `QuestionnaireResponse` complété et le même `Questionnaire`. Les appels sont des requêtes HTTP `POST` envoyées à HAPI. En **Démonstration locale**, ces deux appels sont désactivés et les prescriptions sont construites dans le navigateur : ce mode ne démontre donc pas l'utilisation des opérations SDC.

Les scripts [`tests/populate/tester.ps1`](tests/populate/tester.ps1) et [`tests/extract/essayer-extract.ps1`](tests/extract/essayer-extract.ps1) permettent aussi de tester les deux opérations séparément contre HAPI. La transcription par Whisper et la proposition de faits par Qwen sont des étapes distinctes : elles ne correspondent pas aux opérations FHIR `$populate` et `$extract`.

## Tester le codage clinique et les durées

En mode HAPI, cliquer sur **Associer un code** sous la ligne concernée. Le nom du médicament est déjà rempli. Pour les autres lignes, saisir un terme court. Vérifier le concept avant de le choisir. La recherche SNOMED CT utilise [FHIRsmith](https://tx.fhir.org/R4) via `ValueSet/$expand`. Seul le terme de recherche est envoyé avec les paramètres terminologiques. Le jeu de valeurs facultatif sur HAPI local s'applique aux allergies.

| Rubrique | Exemple de recherche | Ressource obtenue après confirmation |
| --- | --- | --- |
| Intervention et séjour → Motif | breast cancer | `Condition` pour un diagnostic confirmé |
| Intervention et séjour → Actes et examens | lumpectomy | `Procedure` pour un acte réalisé |
| Allergies | pénicilline | `AllergyIntolerance` avec le degré de certitude relu |
| Prescriptions de sortie | paracetamol | `MedicationRequest` enrichie après `$extract` |

La maquette accepte un code par rubrique et par ligne de prescription. Les libellés peuvent être en anglais. Conserver le texte seul si le terme est ambigu, fictif ou si le serveur est indisponible. Pour les diagnostics et actes, la confirmation atteste aussi le statut. Ne pas confirmer un diagnostic seulement suspecté ou une intervention prévue.

Saisir une durée entière avec son unité, par exemple `3 jours`, `2 semaines` ou `1 mois`. Le questionnaire SDC 0.4.0 conserve le lien historique `duree-jours` et transmet une quantité UCUM (`d`, `wk`, `mo`).

Avec Node.js 24, HAPI local et Internet, exécuter `node .\tests\test_codage_sdc.mjs` depuis la racine du dépôt. Ce test utilise une saisie structurée fictive, simule les choix du relecteur, interroge FHIRsmith, appelle les deux opérations SDC puis valide la Composition et le Bundle HDR 1.0.0 sans dépôt. Il ne mesure ni Whisper ni Qwen.

## Fonctionnement de l'extraction

### Tester la dictée libre après une modification du worker

Redémarrer le serveur audio du terminal 2 avec **Ctrl + C**, puis relancer `.\.venv-audio\Scripts\python.exe .\worker\serveur_audio.py`. Dans Dictée, saisir le texte suivant sans ajouter de titres de rubriques.

> Une tumorectomie a été réalisée sans difficulté. Une biopsie est prévue demain. Les suites opératoires ont été simples. Produit A, 7 jours, produit B.

Vérifier que la tumorectomie apparaît dans **Actes et examens**, la biopsie dans **Planification des soins** et les suites simples dans la synthèse. Le produit A doit précéder le produit B. A reçoit sept jours et B garde une durée vide à compléter par le médecin. La virgule sans « pendant » est reconnue pour ce format de produits fictifs.

Pour tester la prudence de l'extraction, ajouter « Suspicion de cancer du sein gauche. Ne pas reprendre le produit C. » Ces phrases doivent rester dans **Passages à relire**. Vérifier les sources avant toute correction. Les règles couvrent certaines formulations de doute, de négation et de planification. Elles ne garantissent pas la compréhension de toutes les dictées. Les champs saisis sous des titres structurés dans la maquette suivent un autre parcours.

Le worker utilise un modèle **préentraîné**, sans entraînement sur les cas du dépôt. Qwen propose des faits et des prescriptions au format JSON ; le programme vérifie leurs citations dans la transcription. Une seconde passe peut relier une dose, un rythme ou une durée dictés dans une phrase voisine à une prescription unique. Si plusieurs produits sont possibles, le lien reste à relire. Une durée non dictée reste vide. La relecture médicale demeure obligatoire.

Le modèle peut être remplacé en définissant `FYRSTAIN_OLLAMA_MODEL` avant de lancer le serveur ou les tests. Par exemple :

```powershell
$env:FYRSTAIN_OLLAMA_MODEL = 'qwen2.5:3b'
```

La [note de cadrage, §4.2 et §4.4](00_note_de_cadrage_v5.pdf) exclut l'entraînement d'un modèle spécifique. Les cas du dépôt servent aux **tests**, pas à l'entraînement.

## Prescriptions

La dose, la quantité par prise et le rythme sont séparés, puis traduits en `MedicationRequest` (fréquence, période, moments, conditions, unités). Ce qui n'est pas compris reste en texte : voir [Prescriptions : de la dictée à la MedicationRequest](docs/prescriptions_fhir.md).

Si HAPI refuse une lettre contenant « matin » ou « soir », redémarrer le relais : `docker compose -f infra/compose.yaml restart terminologie`.

## Suivi après la sortie, côté et dates

Les examens en attente, les soins, les consultations, le côté opéré et les délais dictés deviennent des ressources FHIR séparées, relues par le médecin : voir [Suivi après la sortie, côté et dates](docs/suivi_fhir.md).

## Interface de relecture

La relecture affiche une ligne par information, un panneau des points à traiter et la phrase source surlignée dans la dictée. **Source**, **Modifier** et **Associer un code** figurent sur chaque ligne. Le temps de relecture est mesuré et chaque panne de service a son message. L'apparence reprend les couleurs, les polices et le logo du site de Fyrstain. Le détail et les limites sont dans [Interface de relecture](docs/interface_medecin.md).

## Avertissements du contrôle HDR

La configuration [`infra/compose.yaml`](infra/compose.yaml) fait vérifier les codes LOINC et SNOMED CT pendant le contrôle HDR. Les avertissements passent de 55 à 3 (4 si un diagnostic est codé), sans erreur. Les causes, la mise en route et les points restants sont décrits dans [Avertissements HDR](docs/avertissements_hdr.md).

## Contrôles reproductibles

Pour évaluer les médicaments en conditions plus réalistes, ouvrir le [rapport des 12 extraits PARHAF](tests/resultats_medicaments/rapport.html) et la [méthode de rapprochement avec la Base de données publique des médicaments](docs/medicaments_parhaf.md). Cet essai distinct conserve les unités, les abréviations et les mentions manquantes de comptes rendus fictifs. Il mesure la fidélité de l'extraction, sans validation médicale de la posologie.

Pour choisir le modèle d'extraction, consulter le [rapport interactif des trois configurations Qwen](tests/resultats_qwen/rapport.html) et le [protocole de comparaison](docs/comparaison_qwen.md). Les mesures portent sur des dictées fictives déjà transcrites. Pour refaire un essai sans modifier le modèle actif de la maquette, suivre les commandes du protocole.

Depuis la racine du dépôt, avec Ollama lancé :

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:FYRSTAIN_OLLAMA_MODEL = 'qwen2.5:7b'
python -m unittest discover -s tests -v
python .\tests\evaluer_structuration_ollama.py
python .\tests\evaluer_structuration_ollama.py .\tests\dictee\cas_generalisation.json
python .\tests\evaluer_structuration_ollama.py .\tests\dictee\cas_liens_contextuels.json
python -B .\tests\evaluer_structuration_ollama.py .\tests\dictee\cas_vigilance.json
node .\tests\test_fhir_allergies.mjs
```

Avec HAPI démarré, `node tests/test_dictee_sdc.mjs` appelle le module Python directement puis exécute les opérations SDC de la maquette. Il vérifie que A garde sept jours, que B est initialement sans durée puis reçoit trois jours après correction simulée. Ce test ne passe ni par Whisper ni par Flask et ne dépose aucune lettre.

Le test suivant demande aussi HAPI local. Il assemble et valide un Bundle à partir d'une transcription fictive ; il simule la correction d'une durée pour la recette et **ne dépose pas** le document :

```powershell
node .\tests\valider_bundle_audio_5.mjs
```

Les derniers essais avec `qwen2.5:7b` ont satisfait les attentes inscrites dans les 11 cas de structuration, les 6 reformulations et les 5 cas de liens contextuels. Ces jeux ont servi à corriger le pipeline : ce sont des régressions techniques, **pas** une mesure indépendante de précision clinique. Le protocole d'évaluation visé est décrit dans l'[état de l'art, §6.5](01_etat_de_l_art_v7.pdf).

## Limites et travaux restants

- Un nom de médicament ou une dose mal transcrits sont recopiés sans alerte. Le programme n'a pas de connaissance médicale : il ne relie pas l'amoxicilline à une allergie à la pénicilline et ne signale pas une dose anormale. Une dictée sans ponctuation peut perdre une information. Voir [les limites mesurées](docs/limites_modele.md).
- La qualité de Whisper et de l'extraction dépend de la dictée. Les relations entre phrases autres que les prescriptions peuvent encore être manquées ou mal classées. Un praticien doit relire les informations proposées et les absences.
- L'audio et la transcription relue ne sont pas encore enregistrés en `DocumentReference`. Le moteur SDC est utilisé pour les prescriptions. Les autres rubriques sont relues dans la maquette. La recherche de codes dépend des libellés disponibles sur le serveur.
- Cinq lettres fictives ont été déposées depuis la maquette les 16 et 17 décembre. La dernière, relue dans HAPI, est identique au fichier téléchargé (15 entrées). Les tests automatisés ne réalisent aucun dépôt. Le POC ne revendique pas une conformité complète FR Core, HDR ou EHDS.
- Il manque une évaluation indépendante sur des dictées nouvelles, idéalement relues par un médecin : erreurs de transcription, précision et rappel par champ, valeurs sans source, négations, corrections et temps de relecture. Le POC utilise des cas fictifs ou anonymisés et ne remplace pas une décision médicale.

Ces points correspondent au périmètre et aux critères de réussite de la [note de cadrage, §4 et §12](00_note_de_cadrage_v5.pdf) et à la liste du [document technique, §13](03_document_technique_v7.pdf).

## Dépannage

Si la maquette affiche `No profile found for definition: http://hl7.org/fhir/StructureDefinition/MedicationRequest`, laisser HAPI ouvert et relancer le contrôle dans un troisième terminal :

```powershell
.\infra\lancer-maquette.ps1 -Projet "$PWD" -VerifierSeulement
```

Si le contrôle échoue, consulter `docker compose -f infra/compose.yaml logs --tail 80 hapi`. Si le modèle est introuvable, lancer `ollama pull qwen2.5:7b`, puis redémarrer le serveur audio.
