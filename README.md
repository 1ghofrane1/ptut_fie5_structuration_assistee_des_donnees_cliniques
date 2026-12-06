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

### Dépannage du préremplissage

Si la maquette affiche `No profile found for definition: http://hl7.org/fhir/StructureDefinition/MedicationRequest`, laisser les deux serveurs ouverts. Dans un troisième terminal PowerShell, depuis la racine du dépôt, exécuter le contrôle seul.

```powershell
.\infra\lancer-maquette.ps1 -Projet "$PWD" -VerifierSeulement
```

Cette commande vérifie la définition et exécute le test de préremplissage. Lorsque le test affiche `OK`, revenir à la dictée et cliquer à nouveau sur **Préparer la relecture**. Si le contrôle échoue, relever le message du terminal. Pour consulter les derniers messages de HAPI, exécuter `docker logs --tail 80 ptut-fhir`.
