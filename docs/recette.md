# Recette de la lettre de sortie

## Parcours en cinq minutes

1. Vérifier les services indiqués dans le [README](../README.md). Actualiser la [maquette](http://127.0.0.1:8000/web/Maquette_Fyrstain_V6.html) avec **Ctrl + F5** et confirmer la patiente fictive.
2. Ouvrir **Dictée**, sélectionner **HAPI local · port 8090** puis **Charger une dictée libre fictive**. Le texte [senologie_libre.txt](../tests/dictee/senologie_libre.txt) remplace la saisie après confirmation. L'audio d'exemple est masqué pour éviter une fausse association.
3. Cliquer sur **Préparer la relecture**. Vérifier le motif, la tumorectomie gauche, le résultat en attente, les suites simples, l'allergie possible, le pansement dans deux jours et la consultation dans dix jours. La durée du paracétamol doit être de trois jours. Relire les passages restants.
4. Dans **Modifier**, essayer les quatre termes ci-dessous. Vérifier les libellés, puis confirmer uniquement les correspondances exactes pour ce cas fictif. La latéralité du diagnostic reste en texte. Le code d'acte concerne la tumorectomie réalisée. L'analyse en attente reste en texte. Conserver **Information incertaine** pour l'allergie.
5. Pour tester une correction, saisir temporairement une durée sans unité. La validation doit être bloquée. Remettre **3 jours**. Pour une trace avant/après, corriger la formulation de la synthèse sans en changer le sens. Valider chaque section, vérifier la lettre puis l'approuver.
6. Télécharger le JSON de la lettre. Cliquer sur **Contrôler et déposer dans HAPI**, télécharger le rapport HDR et rouvrir le document. Vérifier le même identifiant métier dans le rapport et la lettre. Rechercher la ligne de synthèse dans le QuestionnaireResponse et comparer les champs initial et relu. Vérifier la durée et le statut unconfirmed dans les ressources correspondantes.

| Champ | Recherche publique | Code SNOMED CT du test |
|---|---|---|
| Motif | breast cancer | 254837009 |
| Actes et examens | lumpectomy | 735085002 |
| Allergies | pénicilline | 764146007 |
| Prescription | paracetamol | 777067000 |

Ne jamais saisir de phrase identifiante dans la recherche publique. Une panne de terminologie laisse possible la relecture en texte. Le rapport HDR contient les diagnostics techniques du serveur et doit rester local.

## Contrôles dans VS Code

À la racine du dépôt, ces commandes ne déposent aucune nouvelle lettre. Le scénario libre utilise le worker local, Ollama, HAPI et [FHIRsmith](https://tx.fhir.org/R4). Les choix du relecteur sont simulés. Le test structuré vérifie séparément les unités jour, semaine et mois.

~~~powershell
python -B -m unittest discover -s tests -p 'test_structuration.py'
node tests/test_fhir_allergies.mjs
node tests/test_hdr_summary.mjs
node tests/test_controle_hdr.mjs
node tests/test_codage_sdc.mjs
node tests/test_codage_sdc.mjs --libre
~~~

Pour vérifier la dernière lettre de démonstration téléchargée, confirmer d'abord le nom affiché.

~~~powershell
$lettre = Get-ChildItem "$HOME\Downloads\lettre-sortie-senologie-demo*.json" | Sort-Object LastWriteTime -Descending | Select-Object -First 1
$lettre.Name
node tests/test_relecture_hapi.mjs $lettre.FullName
~~~

## Résultats du 16 décembre 2026

Le scénario libre a renvoyé les quatre codes attendus, une durée de trois jours et une allergie non confirmée. Avec [HDR 1.0.0](https://hl7.eu/fhir/hdr/StructureDefinition-bundle-eu-hdr.html), les deux validations ont signalé zéro erreur, 17 avertissements sur la Composition et 38 sur le Bundle. Les tests vérifient l'absence de dom-6. Les comptages dépendent des terminologies installées et du contenu de la lettre. Ils ne constituent pas une certification EHDS.

Le fichier (24) antérieur aux changements correspondait aux 12 entrées de Bundle/1136. Le nouveau parcours de dépôt a été simulé avec une erreur de validation, une réussite puis une altération. Le dépôt réel de la nouvelle lettre reste à tester dans le navigateur.
