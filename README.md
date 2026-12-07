# Projet tutoré FIE5 — De la dictée à la lettre de sortie FHIR
## Lancer le POC Fyrstain sous Windows

Cette procédure permet de relancer le projet après un redémarrage du PC. Le conteneur Docker `ptut-fhir` et l’environnement Python `.venv-audio` doivent déjà être installés.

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

Pour finaliser le périmètre défini dans la [note de cadrage, §4 et §12](00_note_de_cadrage_v4.pdf) et le [document technique, §2, §5, §7 à §11](03_document_technique_v6.pdf), les principaux travaux restants sont : enregistrer l'audio et la transcription relue en `DocumentReference` ; préciser avec le commanditaire les rubriques à faire passer par SDC (actuellement les prescriptions utilisent `$populate` et `$extract`, les autres rubriques sont relues localement) ; tester le codage d'une vraie substance avec un serveur de terminologie ; évaluer plusieurs cas fictifs avec les métriques prévues dans l'[état de l'art, §6.5](01_etat_de_l_art_v6.pdf) ; et documenter les avertissements HDR sans changer artificiellement la classe ambulatoire du séjour. Le codage du traitement habituel doit aussi distinguer le produit du reste de la phrase de posologie avant de revendiquer une donnée médicamenteuse réellement structurée.

### Dépannage du préremplissage

Si la maquette affiche `No profile found for definition: http://hl7.org/fhir/StructureDefinition/MedicationRequest`, laisser les deux serveurs ouverts. Dans un troisième terminal PowerShell, depuis la racine du dépôt, exécuter le contrôle seul.

```powershell
.\infra\lancer-maquette.ps1 -Projet "$PWD" -VerifierSeulement
```

Cette commande vérifie la définition et exécute le test de préremplissage. Lorsque le test affiche `OK`, revenir à la dictée et cliquer à nouveau sur **Préparer la relecture**. Si le contrôle échoue, relever le message du terminal. Pour consulter les derniers messages de HAPI, exécuter `docker logs --tail 80 ptut-fhir`.
