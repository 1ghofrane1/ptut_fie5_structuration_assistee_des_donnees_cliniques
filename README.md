# Fyrstain — POC de lettre de sortie en sénologie

Ce projet transforme une dictée fictive en propositions de lettre de sortie. Le parcours est : audio → transcription avec Whisper small (ou texte déjà transcrit) → structuration avec Qwen2.5:7b via Ollama → relecture médicale → Bundle FHIR `document` → contrôle HDR et dépôt sur HAPI local. Le médecin vérifie et corrige les propositions avant la génération du document.

## Démarrer sous Windows

Prérequis : Docker Desktop, le conteneur `ptut-fhir`, l'environnement Python `.venv-audio` et Ollama. Node.js sert aux tests FHIR ci-dessous. Installer le modèle une fois avec `ollama pull qwen2.5:7b`. Ouvrir deux terminaux PowerShell à la racine du dépôt.

**Terminal 1 — HAPI et maquette :**

```powershell
docker start ptut-fhir
.\infra\lancer-maquette.ps1 -Projet "$PWD"
```

Le lanceur vérifie HAPI et le préremplissage des prescriptions, puis sert la maquette sur `http://127.0.0.1:8000`.

**Terminal 2 — transcription et structuration :**

```powershell
.\.venv-audio\Scripts\python.exe .\worker\serveur_audio.py
```

Attendre `Running on http://127.0.0.1:8001`, puis ouvrir [la maquette](http://127.0.0.1:8000/web/Maquette_Fyrstain_V6.html). Après une modification du worker, redémarrer ce deuxième serveur et actualiser la page.

## Essayer le parcours

1. Dans **Dictée**, importer un audio fictif, utiliser le micro ou saisir un texte. Relire et corriger la transcription avant **Préparer la relecture**. Un exemple de texte est disponible dans [`tests/dictee/dictee_martin_contextuelle.txt`](tests/dictee/dictee_martin_contextuelle.txt).
2. Dans **Relecture médicale**, vérifier chaque proposition et sa phrase source. Compléter une durée absente seulement après décision du praticien. Une allergie suspectée doit garder le statut incertain. Les passages libres détectés comme cliniques bloquent l'approbation jusqu'à leur traitement.
3. Dans **Lettre**, vérifier le document, l'approuver et télécharger le JSON. Contrôler `Bundle.type = document`, la `Composition` en première entrée, ainsi que les prescriptions et les statuts d'allergie. Cliquer sur **Contrôler et déposer dans HAPI**, puis **Rouvrir la lettre enregistrée** pour comparer le document stocké à celui approuvé.

Le patient, le séjour et les dates préremplis dans la maquette sont fictifs : les vérifier pour chaque essai. Un Bundle validé sans erreur structurelle ne garantit pas la justesse clinique de son contenu.

## Fonctionnement de l'extraction

Le worker utilise un modèle **préentraîné**, sans entraînement sur les cas du dépôt. Qwen propose des faits et des prescriptions au format JSON ; le programme vérifie leurs citations dans la transcription. Une seconde passe peut relier une dose, un rythme ou une durée dictés dans une phrase voisine à une prescription unique. Si plusieurs produits sont possibles, le lien reste à relire. Une durée non dictée reste vide. La relecture médicale demeure obligatoire.

Le modèle peut être remplacé en définissant `FYRSTAIN_OLLAMA_MODEL` avant de lancer le serveur ou les tests. Par exemple :

```powershell
$env:FYRSTAIN_OLLAMA_MODEL = 'qwen2.5:3b'
```

La [note de cadrage, §4.2 et §4.4](00_note_de_cadrage_v4.pdf) exclut l'entraînement d'un modèle spécifique et laisse le choix de la brique d'extraction à l'équipe. Les cas du dépôt servent aux **tests**, pas à l'entraînement.

## Contrôles reproductibles

Depuis la racine du dépôt, avec Ollama lancé :

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:FYRSTAIN_OLLAMA_MODEL = 'qwen2.5:7b'
python -m unittest discover -s tests -p 'test_structuration.py' -v
python .\tests\evaluer_structuration_ollama.py
python .\tests\evaluer_structuration_ollama.py .\tests\dictee\cas_generalisation.json
python .\tests\evaluer_structuration_ollama.py .\tests\dictee\cas_liens_contextuels.json
node .\tests\test_fhir_allergies.mjs
```

Le test suivant demande aussi HAPI local. Il assemble et valide un Bundle à partir d'une transcription fictive ; il simule la correction d'une durée pour la recette et **ne dépose pas** le document :

```powershell
node .\tests\valider_bundle_audio_5.mjs
```

Les derniers essais avec `qwen2.5:7b` ont satisfait les attentes inscrites dans les 11 cas de structuration, les 6 reformulations et les 5 cas de liens contextuels. Ces jeux ont servi à corriger le pipeline : ce sont des régressions techniques, **pas** une mesure indépendante de précision clinique. Le protocole d'évaluation visé est décrit dans l'[état de l'art, §6.5](01_etat_de_l_art_v6.pdf).

## Limites et travaux restants

- La qualité de Whisper et de l'extraction dépend de la dictée. Les relations entre phrases autres que les prescriptions peuvent encore être manquées ou mal classées. Un praticien doit relire les informations proposées et les absences.
- L'audio et la transcription relue ne sont pas encore enregistrés en `DocumentReference`. Le moteur SDC est utilisé pour les prescriptions ; les autres rubriques sont relues dans la maquette. Le codage d'une substance réelle avec un serveur de terminologie reste à tester.
- Des Bundles de démonstration ont été validés, déposés et retrouvés sur HAPI local avec **0 erreur** et des avertissements HDR. Le Bundle issu de la dernière dictée contextuelle n'a pas encore été contrôlé et déposé après relecture dans le navigateur. Le POC ne revendique pas une conformité complète FR Core ou HDR.
- Il manque une évaluation indépendante sur des dictées nouvelles, idéalement relues par un médecin : erreurs de transcription, précision et rappel par champ, valeurs sans source, négations, corrections et temps de relecture. Le POC utilise des cas fictifs ou anonymisés et ne remplace pas une décision médicale.

Ces points correspondent au périmètre et aux critères de réussite de la [note de cadrage, §4 et §12](00_note_de_cadrage_v4.pdf) et au parcours cible du [document technique, §5 à §9](03_document_technique_v6.pdf).

## Dépannage

Si la maquette affiche `No profile found for definition: http://hl7.org/fhir/StructureDefinition/MedicationRequest`, laisser HAPI ouvert et relancer le contrôle dans un troisième terminal :

```powershell
.\infra\lancer-maquette.ps1 -Projet "$PWD" -VerifierSeulement
```

Si le contrôle échoue, consulter `docker logs --tail 80 ptut-fhir`. Si le modèle est introuvable, lancer `ollama pull qwen2.5:7b`, puis redémarrer le serveur audio.
