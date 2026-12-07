# Projet tutoré FIE5 — De la dictée à la lettre de sortie FHIR
## Lancer le POC Fyrstain sous Windows

Cette procédure permet de relancer le projet après un redémarrage du PC. Le conteneur Docker `ptut-fhir`, l’environnement Python `.venv-audio` et Ollama doivent déjà être installés. Le worker utilise maintenant `qwen2.5:7b` ; installer ce modèle une fois avec `ollama pull qwen2.5:7b`.

Ouvrir **Docker Desktop** et attendre que le moteur soit prêt. Ouvrir ensuite le dépôt dans **VS Code**. Exécuter les commandes ci-dessous dans deux terminaux **PowerShell**, depuis la racine du dépôt.

### 1. Démarrer HAPI FHIR et la maquette (terminal 1)

Depuis la racine du dépôt, exécuter les deux commandes dans cet ordre.

```powershell
docker start ptut-fhir
.\infra\lancer-maquette.ps1 -Projet "$PWD"
```

Le lanceur attend que HAPI réponde sur le port 8090, vérifie la définition FHIR R4 de `MedicationRequest` et la télécharge si nécessaire. Il teste ensuite le préremplissage avec le jeu de données du projet. Le résultat attendu est **Produit A pendant 2 jours** et **Produit B sans durée**. Après ce test, le lanceur démarre lui-même le serveur web sur le port 8000. Garder ce terminal ouvert.

### 2. Démarrer la transcription Whisper — terminal 2

Ouvrir un deuxième terminal PowerShell à la racine du dépôt. Lancer le serveur audio avec le Python de l’environnement `.venv-audio`.

```powershell
.\.venv-audio\Scripts\python.exe .\worker\serveur_audio.py
```

Attendre le message `Running on http://127.0.0.1:8001`. Garder les deux terminaux ouverts pendant la démonstration.

### 3. Tester la dictée et télécharger la lettre FHIR

1. Ouvrir [la maquette Fyrstain](http://127.0.0.1:8000/web/Maquette_Fyrstain_V6.html).
2. À l’étape **Dictée**, cliquer sur **Importer un audio** ou **Dicter au micro**. Pour reproduire le scénario de démonstration, utiliser la phrase « Produit A pendant sept jours, produit B ».
3. Relire la transcription, puis cliquer sur **Préparer la relecture**. Le formulaire doit afficher **7 jours** pour le produit A et laisser vide la durée du produit B.
4. Pour simuler la correction du médecin, saisir **3** dans le champ de durée du produit B. Cliquer sur **Valider**, puis sur **Relire la lettre**.
5. Vérifier les deux durées, cliquer sur **Approuver la lettre**, puis sur **Télécharger la lettre FHIR**. Le fichier JSON téléchargé contient un `Bundle` de type `document`.
6. Pour tester aussi le dépôt sur le serveur, cliquer sur **Contrôler et déposer dans HAPI**. Vérifier que la maquette confirme le dépôt et affiche l’identifiant du Bundle enregistré.

### 4. Recette manuelle du modèle 7B avec une dictée naturelle

Cette recette vérifie **l'interface et le parcours audio**, au-delà des tests automatisés. Elle utilise des données fictives et le fichier local `test 5.m4a` si celui-ci est disponible. Suivre les étapes dans l'ordre et relever le résultat de chacune avant de poursuivre, comme prévu pour les écrans E2 à E4 du [document technique, §5](03_document_technique_v6.pdf).

1. **Charger le worker courant.** Dans le terminal du serveur audio, faire `Ctrl+C`, puis lancer :

   ```powershell
   $env:FYRSTAIN_OLLAMA_MODEL = 'qwen2.5:7b'
   .\.venv-audio\Scripts\python.exe .\worker\serveur_audio.py
   ```

   Résultat attendu : `Running on http://127.0.0.1:8001`. Actualiser ensuite la maquette. Si Ollama répond « model not found », lancer `ollama pull qwen2.5:7b`, puis redémarrer le serveur audio. Le serveur déjà ouvert ne recharge pas le code modifié.

2. **Importer l'audio et relire Whisper.** À l'étape **Dictée**, cliquer sur **Importer un audio** et choisir `test 5.m4a`. Écouter l'audio et corriger le texte affiché avant **Préparer la relecture**. Vérifier en particulier « tumorectomie », « pansement », les noms des produits D/F/H et la phrase « une allergie est possible, cela reste à confirmer ». Ces mots sont ceux proposés lors de l'essai local ; seule l'écoute permet d'établir ce qui a réellement été dicté. Conserver une copie de la transcription brute et de la version corrigée pour l'évaluation prévue dans l'[état de l'art, §6.5](01_etat_de_l_art_v6.pdf).

3. **Contrôler les propositions.** Après **Préparer la relecture**, attendre la fin de la structuration. Résultat attendu pour cet audio : une tumorectomie et un résultat d'analyse en attente dans **Actes et examens** ; le pansement et la consultation dans **Planification des soins** ; une allergie au produit H interprétée comme **incertaine** ; deux prescriptions distinctes, **D = 5 jours** et **F = durée vide**. La durée vide de F doit empêcher la validation de la section Prescriptions. Si une information clinique se trouve dans **Passage libre**, la classer ou la corriger avant approbation ; noter l'écart pour améliorer le corpus de test.

4. **Effectuer la relecture médicale.** Vérifier les informations fictives du séjour, notamment les dates préremplies, qui ne proviennent pas de cet audio. Pour une simulation uniquement, un praticien peut décider et saisir **3 jours pour F** : noter explicitement que c'est une correction ajoutée, et non une durée dictée. Sans décision sur F, laisser la lettre non approuvée. Valider chaque section, ouvrir **Relire la lettre**, puis contrôler le texte avant **Approuver la lettre**.

5. **Vérifier l'export et HAPI.** Cliquer sur **Télécharger la lettre FHIR** et ouvrir le *nouveau* JSON dans VS Code. Chercher `AllergyIntolerance` : `clinicalStatus.coding[0].code` doit être `active` et `verificationStatus.coding[0].code` doit être `unconfirmed`. Chercher les deux `MedicationRequest` : la durée de D doit être `5` jours et celle de F la valeur décidée à l'étape 4. Vérifier que `Bundle.type` vaut `document` et que la première entrée est une `Composition`. Cliquer ensuite sur **Contrôler et déposer dans HAPI** : le contrôle HDR doit afficher **0 erreur** avant le dépôt ; noter les avertissements et l'identifiant reçu. Cliquer sur **Rouvrir la lettre enregistrée** et comparer les mêmes trois ressources au JSON téléchargé. Les avertissements ne doivent pas être présentés comme une conformité complète au profil HDR.

6. **Tester une autre formulation.** Repartir d'une nouvelle session dans la maquette. Dans la zone **Transcription**, saisir ou coller le texte fictif suivant, puis cliquer sur **Préparer la relecture** :

   > Avant l'intervention, elle prenait déjà le produit X chaque matin. Au départ, elle devra prendre le produit Y chaque soir durant quatre jours.

   Résultat attendu : **Traitement habituel = produit X** et **prescription de sortie = produit Y, 4 jours**. Le produit X ne doit pas devenir une prescription. Pour tester une allergie formulée autrement, reprendre une nouvelle session avec « La patiente rapporte une éruption après le produit Z, sans certitude sur le lien. » : elle doit être proposée dans **Allergies** avec une interprétation **incertaine**. Ces phrases figurent dans `tests/dictee/cas_generalisation.json` ; elles sont des régressions connues, pas une mesure de généralisation sur des dictées inédites.

Si une étape échoue, noter le texte exact de l'entrée, la transcription affichée, les propositions, les corrections du praticien et le message d'erreur. Distinguer une erreur de transcription, de structuration, de relecture ou de validation FHIR avant de modifier le modèle. Aucun succès sur ce seul audio ne prouve la généralisation clinique ; le protocole de mesures est dans l'[état de l'art, §6.5](01_etat_de_l_art_v6.pdf).

### État vérifié du POC (7 décembre 2026)

Les PDF du dossier décrivent le périmètre et le protocole de recette : [note de cadrage, §4 et §12](00_note_de_cadrage_v4.pdf), [état de l’art, §3.4, §5 et §6.5](01_etat_de_l_art_v6.pdf), [analyse de l’existant, §3.8](02_analyse_de_l_existant_v6.pdf) et [document technique, §6 à §9](03_document_technique_v6.pdf). Leur état d’avancement est celui de leur rédaction ; les résultats ci-dessous ont été obtenus ensuite. La note de cadrage exclut explicitement la conformité complète aux guides FR Core et HL7 Europe : HDR est une cible de comparaison, pas une conformité revendiquée.

Un essai du parcours audio, relecture et dépôt a été effectué avec une patiente et des produits fictifs. Whisper a transcrit une allergie **possible au produit C, à confirmer**. La structuration l’a proposée dans la rubrique Allergies. La durée de A, dictée à **7 jours**, est restée à 7 jours ; la durée de B, absente de la dictée, a été **ajoutée à 6 jours lors de la relecture**. Le scénario de recette écrit dans les PDF utilise 3 jours pour B ; 6 jours est la valeur choisie pour cet essai et ne provient pas de la dictée.

Le fichier téléchargé `lettre-sortie-senologie-demo (13).json` est un `Bundle` FHIR R4 de type `document` avec une `Composition` en première entrée. Il contient une `AllergyIntolerance` dont le texte conserve le doute, avec `clinicalStatus = active` et `verificationStatus = unconfirmed`. Ses 24 références internes pointent vers des `fullUrl` présents dans le Bundle. La validation sur HAPI local contre les profils HDR 1.0.0 a retourné **0 erreur** pour la Composition et le Bundle, avec respectivement **16 et 32 avertissements**. Le document a été retrouvé par son identifiant métier et relu sur HAPI comme `Bundle/1140`, avec les mêmes statuts d’allergie et les mêmes durées. Cet identifiant est propre à l’instance locale utilisée pour l’essai.

Les avertissements ne sont pas un échec du dépôt, mais doivent rester visibles dans l’évaluation : 11 ressources sans récit `text` (`dom-6`), des terminologies non chargées sur HAPI (dont LOINC et les codes locaux), des jeux de valeurs absents, une activité `Provenance` sans code et `Encounter.class = AMB` hors du jeu de valeurs du profil HDR pour les séjours hospitaliers. Le cas est ambulatoire : ne pas le recoder en hospitalisation pour supprimer cet avertissement. L’audio et la transcription ne sont pas encore déposés en `DocumentReference`, contrairement à la cible du [document technique, §2 et §5](03_document_technique_v6.pdf). La substance fictive C reste en texte libre ; le codage terminologique d’une substance réelle et le choix d’un serveur de terminologie restent à tester, comme prévu dans le [document technique, §7](03_document_technique_v6.pdf).

**Essai négatif :** conformément au [document technique, §9](03_document_technique_v6.pdf), une copie en mémoire du Bundle a été soumise à `Bundle/$validate` avec la référence de la section Allergies remplacée par une UUID absente. HAPI a retourné une erreur : `Can't find 'urn:uuid:00000000-0000-0000-0000-000000000000' in the bundle (Section Entry)`. Le document approuvé et le Bundle enregistré n’ont pas été modifiés. Il reste à vérifier dans la maquette que ce diagnostic bloque effectivement le dépôt avant l’envoi de la transaction.

### Dictée naturelle : correction après le fichier `(14)`

Le fichier téléchargé `lettre-sortie-senologie-demo (14).json` montrait une limite de l’extraction précédente : des phrases dictées pour le motif, les actes, le traitement habituel, les soins et les risques restaient dans la synthèse ou dans « Passage libre », tandis que les sections correspondantes étaient « Non renseigné ». Le worker classe désormais ces passages dans les rubriques de relecture, sans reformuler la phrase source. Une phrase qui touche plusieurs rubriques reste à relire. La maquette transfère les propositions dans les lignes correspondantes et exige une relecture médicale avant la lettre finale, conformément aux écrans E2 à E4 du [document technique, §5](03_document_technique_v6.pdf).

Après une modification de `worker/structuration.py`, **redémarrer le serveur audio** dans son terminal avec `Ctrl+C`, puis :

```powershell
.\.venv-audio\Scripts\python.exe .\worker\serveur_audio.py
```

Actualiser ensuite la page et recommencer le cas. Le serveur Flask déjà lancé ne recharge pas automatiquement le worker. Sur la dictée complète de démonstration, les onze rubriques cliniques sont maintenant renseignées, l’allergie reste incertaine et les durées A/B restent 7/6 jours. La phrase d’introduction « Je dicte la lettre de sortie… » reste dans « Passages à relire » car elle ne décrit pas une rubrique clinique ; le praticien peut la retirer après lecture. Sur la dictée incomplète, aucune allergie n’est proposée et la durée de B reste vide. Ces deux cas ont été vérifiés avec le worker et l’assemblage du Bundle ; la validation HAPI du nouveau Bundle donne **0 erreur** pour la Composition et le Bundle.

Le nouvel essai dans le navigateur est documenté par `lettre-sortie-senologie-demo (15).json` : les onze rubriques sont renseignées, l'allergie possible conserve `verificationStatus = unconfirmed`, et les prescriptions A/B portent 7/6 jours. Le Bundle a été retrouvé sur HAPI local comme `Bundle/1141`. Le contrôle HDR 1.0.0 donne **0 erreur**, avec 17 avertissements pour la Composition et 35 pour le Bundle. La phrase d'introduction a été **acceptée** dans « Passage libre » ; pour la recette, il faut la retirer ou expliciter son rôle avant approbation. Ces identifiants et nombres d'avertissements décrivent cette instance locale, pas une garantie de conformité sur un autre serveur.

Pour finaliser le périmètre défini dans la [note de cadrage, §4 et §12](00_note_de_cadrage_v4.pdf) et le [document technique, §2, §5, §7 à §11](03_document_technique_v6.pdf), les principaux travaux restants sont : enregistrer l'audio et la transcription relue en `DocumentReference` ; préciser avec le commanditaire les rubriques à faire passer par SDC (actuellement les prescriptions utilisent `$populate` et `$extract`, les autres rubriques sont relues localement) ; tester le codage d'une vraie substance avec un serveur de terminologie ; évaluer plusieurs cas fictifs avec les métriques prévues dans l'[état de l'art, §6.5](01_etat_de_l_art_v6.pdf) ; et documenter les avertissements HDR sans changer artificiellement la classe ambulatoire du séjour. Le traitement habituel reste une section narrative, comme dans le tableau du [document technique, §6](03_document_technique_v6.pdf) : produire un `MedicationStatement` demanderait de faire relire séparément le produit et sa posologie.

### Limites observées au regard des objectifs

La [note de cadrage, §12](00_note_de_cadrage_v4.pdf) attend une structuration lisible, une correction rapide par le praticien, un Bundle FHIR validé et retrouvé sur HAPI, ainsi que des résultats mesurés. Le tableau distingue ce qui a été démontré sur des cas fictifs de ce qui reste à établir. Un contrôle FHIR sans erreur vérifie la structure du document soumis ; il ne prouve pas que toutes les informations dictées ont été correctement comprises.

| Objectif | État du POC | Limite ou écart constaté |
| --- | --- | --- |
| Passer de la dictée à des propositions relisibles | Chaîne audio → Whisper → Qwen local → relecture fonctionnelle sur des cas de démonstration. Une seconde passe rapproche maintenant des prises dictées dans une phrase voisine de leur prescription. | La transcription peut altérer un terme médical. Le cas « Pour la sortie, je lui prescris le produit A. Un comprimé le soir pendant trois jours. » révélait un lien perdu ; il passe désormais en régression. Cela ne démontre pas que toute reformulation sera comprise. Le motif reste non renseigné si la raison clinique de l'intervention n'est pas explicitement dictée. Les propositions nécessitent une correction humaine. |
| Permettre une validation médicale rapide et traçable | Les propositions et les décisions sont visibles dans l'interface et reprises dans le `QuestionnaireResponse`. Une durée de prescription manquante bloque la validation de cette prescription. Un passage libre qui mentionne une dose ou une posologie doit être classé avant approbation. | Le temps de relecture et le taux de corrections n'ont pas été mesurés avec des praticiens. Ce contrôle par indices ne garantit pas que toute information clinique importante est détectée ou réaffectée. L'audio et la transcription relue ne sont pas encore enregistrés en `DocumentReference`, contrairement à la cible E2 du [document technique, §5](03_document_technique_v6.pdf). |
| Produire et retrouver un document FHIR | Des Bundles `document` ont été validés sans erreur, déposés et relus sur HAPI local pour les scénarios décrits plus haut. | Ces résultats portent sur des cas précis, avec des avertissements HDR. Une validation structurelle ne détecte pas, à elle seule, une durée oubliée ou une rubrique mal renseignée. Les substances fictives restent en texte libre ; le choix et la correction d'un code de substance avec un serveur de terminologie, attendus par le [document technique, §7](03_document_technique_v6.pdf), ne sont pas démontrés. Le parcours SDC est encore limité aux prescriptions. |
| Mesurer la qualité du pipeline | Onze cas de structuration, six reformulations et quatre cas de relations entre phrases servent de régressions techniques ; des contrôles FHIR et HAPI ont été exécutés. | Ces cas ont servi aux corrections et ne constituent pas une validation indépendante. Il manque un corpus représentatif relu par un clinicien et les mesures prévues dans l'[état de l'art, §6.5](01_etat_de_l_art_v6.pdf) : WER et erreurs de termes/doses, précision et rappel par champ, valeurs sans source, négations, temps et taux de correction, récupération des ressources. Aucun niveau de performance clinique générale ne peut encore être revendiqué. |

Le [hors périmètre de la note de cadrage, §4.2](00_note_de_cadrage_v4.pdf) doit être présenté séparément de ces travaux restants : le POC n'entraîne pas de modèle spécifique, ne remplace pas le médecin, n'utilise pas de vraies données patient, ne s'intègre pas au système d'information hospitalier et ne revendique ni conformité complète FR Core/HDR ni statut de dispositif médical. L'identité et les dates préremplies dans la maquette restent fictives. Pour poursuivre vers les objectifs annoncés, il faut faire relire des dictées variées et leurs sorties attendues par le référent clinique, mesurer les erreurs par étape, puis reprendre les cas où une posologie, une incertitude ou un résultat change de rubrique ou reste sans lien avec sa source.

### Extraction de dictées moins scénarisées

Le worker utilise `qwen2.5:7b` dans Ollama (modèle préentraîné, **sans nouvel entraînement**). La [note de cadrage, §4.2 et §4.4](00_note_de_cadrage_v4.pdf) exclut l'entraînement d'un modèle spécifique et laisse le choix de la brique d'extraction à l'équipe ; la préférence du commanditaire est à confirmer. Les passages cliniques évidents gardent un aiguillage direct ; pour les formulations inconnues ou mêlant plusieurs idées, Qwen renvoie une liste de faits `{rubrique, citation}` au format JSON. Une phrase peut donc alimenter plusieurs rubriques. Le worker n'accepte qu'une citation copiée exactement de la transcription ; si le modèle ne trouve rien de fiable, le passage reste à relire. Une question ciblée recherche les réactions à une substance même sans le mot « allergie ». La prescription fait l'objet d'une extraction séparée : produit, dose, rythme, voie, durée et condition. Le produit doit figurer dans la source ; une durée non démontrée reste vide. Si une citation d'allergie omet un doute ou une négation présents dans la phrase, la phrase complète est signalée à relire. Le praticien confirme toujours les propositions, conformément au [document technique, §5 et §9](03_document_technique_v6.pdf).

Une seconde passe examine les passages voisins lorsqu'une prescription est suivie d'une information de prise non classée. Qwen indique si elle se rapporte à cette prescription, à plusieurs prescriptions possibles ou à aucune. Les valeurs ajoutées sont vérifiées dans la transcription ; une durée doit être explicitement dictée. En présence de plusieurs produits proches, l'association reste à relire. Si une posologie reste en « Passage libre », la maquette bloque la validation de ce passage jusqu'à son classement ou sa suppression par le praticien. La source présentée au médecin comprend les phrases reliées. Cette passe améliore les relations entre phrases pour les **prescriptions** ; elle ne garantit pas encore la compréhension de toutes les relations cliniques ou la détection de chaque omission. Les cas de `tests/dictee/cas_liens_contextuels.json` servent de régressions, pas d'évaluation indépendante. Pour les rejouer :

```powershell
python .\tests\evaluer_structuration_ollama.py .\tests\dictee\cas_liens_contextuels.json
```

Avec `qwen2.5:7b`, les contrôles exécutés après cette modification donnent **5/5** cas de liens contextuels, **11/11** cas de structuration et **6/6** reformulations. La dictée complète de `tests/dictee/dictee_martin_contextuelle.txt` propose le produit A avec « Un comprimé », « le soir » et **3 jours**, en conservant les deux passages exprimant la réaction au produit B et le doute sur sa confirmation. Ces vérifications portent sur des cas connus, sans audio nouveau, sans relecture par un praticien et sans nouvelle validation HAPI du Bundle issu de cette dictée.

Le [jeu de cas fictifs demandé par la note de cadrage, §4.1 et §12](00_note_de_cadrage_v4.pdf) sert à **évaluer** le POC, pas à entraîner Qwen. La prochaine mesure crédible exige des dictées nouvelles avec valeurs et extraits sources attendus, idéalement relus par un médecin, séparées des cas ayant servi au développement. Les métriques à produire figurent dans l'[état de l'art, §6.5](01_etat_de_l_art_v6.pdf). Le modèle reste remplaçable, comme le prévoit l'[analyse de l'existant, §4](02_analyse_de_l_existant_v6.pdf).

Le modèle peut être remplacé pour une comparaison sans changer le code : définir `FYRSTAIN_OLLAMA_MODEL` avant de lancer le serveur ou les tests. Exemple : `$env:FYRSTAIN_OLLAMA_MODEL = 'qwen2.5:3b'`. Sur les six reformulations de `tests/dictee/cas_generalisation.json`, la version actuelle a satisfait **6/6** attentes avec `qwen2.5:7b` et **5/6** avec `qwen2.5:3b`. Ces cas ont servi à corriger le pipeline : ce sont désormais des régressions, **pas** un jeu de validation indépendant. Ils justifient un essai du modèle plus grand dans ce POC, pas une mesure de précision clinique. Le modèle 7B consomme davantage de mémoire et prend plus de temps. Pour reproduire la comparaison :

```powershell
python .\tests\evaluer_structuration_ollama.py .\tests\dictee\cas_generalisation.json
```

Un essai varié a extrait « paracétamol », « 1 g », « trois fois par jour », « par voie orale » et « cinq jours » d'une prescription dictée ; une allergie dite « probable » est restée `unconfirmed` dans le Bundle. Une phrase mêlant biopsie, soin infirmier et consigne d'appel a été répartie entre actes, planification et surveillance. La Composition et le Bundle ainsi assemblés ont passé `$validate` sur HAPI local sans erreur. Les régressions déterministes se lancent avec :

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
python -m unittest discover -s tests -p 'test_structuration.py' -v
```

Ces contrôles ne prouvent pas la précision générale de Qwen sur des dictées médicales variées. Un jeu de cas plus large et les mesures de précision, rappel, valeurs inventées et temps de correction restent à produire selon l'[état de l'art, §6.5](01_etat_de_l_art_v6.pdf). Redémarrer le serveur audio après toute modification du worker, puis refaire une relecture dans le navigateur avant de déposer une nouvelle lettre.

Un corpus de onze entrées fictives est disponible dans `tests/dictee/cas_structuration.json` : cas complet, durée manquante, médicament libre, allergie probable ou niée, traitement habituel, phrase mêlant plusieurs rubriques, deux médicaments partageant une durée ambiguë, absence de mention d'allergie et transcription de `test 5.m4a`. Pour le rejouer avec le vrai Qwen local :

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
python .\tests\evaluer_structuration_ollama.py
node .\tests\test_fhir_allergies.mjs
node .\tests\valider_bundle_audio_5.mjs
```

Sur l'instance locale, les **11 cas sur 11** ont satisfait les attentes inscrites dans le corpus, et les **6 cas FHIR et de relecture** du test Node sont passés. Le contrôle de la maquette confirme qu'une durée manquante ou ambiguë bloque l'approbation ; une allergie probable ou sans certitude devient `unconfirmed`. La phrase explicite « Aucune allergie connue » produit, après relecture, une `AllergyIntolerance` codée SNOMED CT `716186003` avec `verificationStatus = confirmed`, suivant l'[exemple FHIR R4 « No Known Allergy »](https://www.hl7.org/fhir/R4/allergyintolerance-nka.json.html) cité dans le [document technique, §6](03_document_technique_v6.pdf). Une absence de mention ne produit aucune ressource d'allergie ; une négation limitée à une substance n'est pas assimilée à « aucune allergie connue ». Les Bundles construits avant le cas audio (allergie probable, allergie niée, médicament libre, aucune allergie connue) ont passé les validations HAPI `Composition/$validate` et `Bundle/$validate` contre HDR 1.0.0 avec **0 erreur**. Les avertissements terminologiques et de récit demeurent. Ce corpus est une première recette technique, pas encore l'évaluation clinique et statistique prévue dans l'[état de l'art, §6.5](01_etat_de_l_art_v6.pdf).

### Correctif après `test 5.m4a` et l'export `(16)`

L'export `(16)` plaçait le résultat anatomopathologique en traitement habituel, ne créait aucune prescription et marquait `confirmed` une réaction au produit H alors que la dictée disait « possible, à confirmer ». Le worker reconnaît maintenant « je lui prescris » ou « je lui prescrit » après « à la sortie », sépare les produits fictifs coordonnés et attribue cinq jours uniquement au produit D ; la durée du produit F reste vide. La phrase sur le résultat de la pièce opératoire va dans « Actes et examens », et la consultation dans « Planification des soins ». La maquette réunit les deux phrases d'allergie avant de fixer le statut `unconfirmed`, et bloque l'approbation d'un passage libre contenant une prescription, une allergie ou un résultat clinique non classé. Le `code.text` de l'allergie prend « produit H » tandis que le récit conserve les phrases complètes. Un court vocabulaire de sénologie est fourni à Whisper ; sur cet audio, la nouvelle transcription propose « pansement » au lieu de « poncement ». La transcription reste à vérifier par écoute : ce vocabulaire n'est pas une preuve de fidélité à l'audio.

Le test automatisé `valider_bundle_audio_5.mjs` demande Ollama et HAPI local. Il repart de la transcription de ce cas, appelle le vrai worker et assemble le document avec la maquette. Il **simule** une correction médicale de la durée F à trois jours, uniquement pour rendre le Bundle testable. Sur HAPI local, `Composition/$validate` a répondu avec **0 erreur et 16 avertissements**, `Bundle/$validate` avec **0 erreur et 32 avertissements** ; le contrôle de dépôt de la maquette autoriserait ce Bundle. Aucun dépôt n'a été effectué par ce test.

Après ces modifications, redémarrer `worker/serveur_audio.py`, actualiser la maquette et **réimporter l'audio**. L'ancien fichier `(16)` ne change pas. Le nouveau parcours complet dans le navigateur, la correction médicale de la durée F, le dépôt et la récupération du Bundle restent à effectuer. Le contrôle attendu est : deux `MedicationRequest`, D à cinq jours, F à la durée décidée lors de la relecture, et `AllergyIntolerance.verificationStatus = unconfirmed`. La date du séjour et l'identité restent des données fictives préremplies dans cette maquette ; les vérifier avant toute lettre de recette. Ce contrôle correspond à la relecture et à la validation décrites dans le [document technique, §5 et §9](03_document_technique_v6.pdf).

### Dépannage du préremplissage

Si la maquette affiche `No profile found for definition: http://hl7.org/fhir/StructureDefinition/MedicationRequest`, laisser les deux serveurs ouverts. Dans un troisième terminal PowerShell, depuis la racine du dépôt, exécuter le contrôle seul.

```powershell
.\infra\lancer-maquette.ps1 -Projet "$PWD" -VerifierSeulement
```

Cette commande vérifie la définition et exécute le test de préremplissage. Lorsque le test affiche `OK`, revenir à la dictée et cliquer à nouveau sur **Préparer la relecture**. Si le contrôle échoue, relever le message du terminal. Pour consulter les derniers messages de HAPI, exécuter `docker logs --tail 80 ptut-fhir`.
