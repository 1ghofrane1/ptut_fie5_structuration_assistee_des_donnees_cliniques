# Recette de la lettre de sortie

Version du 17 décembre 2026, pour la démonstration au commanditaire du 18 décembre.

## Avant la réunion

1. Ne pas arrêter HAPI ni redémarrer le poste si des lettres déposées doivent être montrées : la base est en mémoire.
2. Redémarrer le serveur audio pour charger la dernière version du worker : **Ctrl + C** dans son terminal, puis `.\.venv-audio\Scripts\python.exe .\worker\serveur_audio.py`.
3. Actualiser la [maquette](http://127.0.0.1:8000/web/Maquette_Fyrstain_V6.html) avec **Ctrl + F5**.
4. Avec Internet, lancer `node tests/controler_avertissements_hdr.mjs`. Les codes vérifiés restent disponibles sur le poste. La recherche d'un nouveau code demande toujours Internet.
5. Jouer le parcours une fois en entier avec l'enregistrement prévu. Le premier appel à Qwen est plus long, car le modèle se charge.

Pour la voix, préparer un enregistrement déjà testé. Si la transcription échoue, utiliser **Charger une dictée libre fictive**.

## Parcours en cinq minutes

1. **Séjour.** Vérifier la patiente fictive et confirmer.
2. **Dictée.** Dicter ou importer l'enregistrement, puis relire la transcription, surtout les noms de médicaments et les doses. En secours, **Charger une dictée libre fictive** remplace la saisie par [senologie_libre.txt](../tests/dictee/senologie_libre.txt). Sous la dictée, la ligne **Moteur SDC · HAPI local** doit être affichée. Sinon, l'ouvrir et choisir **HAPI local · port 8090**.
3. Cliquer sur **Préparer la relecture**. Avec la dictée fictive, vérifier le motif, la tumorectomie gauche, le résultat en attente, les suites simples, l'allergie possible, le pansement dans deux jours et la consultation dans dix jours. La durée du paracétamol est de trois jours. La dose et le rythme, non dictés, sont affichés « Non renseigné ».
4. **Relecture.** Montrer le panneau des points à traiter. Cliquer sur **Source** pour surligner la phrase d'origine. Cliquer sur **Associer un code** sous une ligne : le nom du médicament est déjà rempli. Essayer les termes ci-dessous et choisir seulement une correspondance exacte. Conserver **Information incertaine** pour l'allergie. Le résultat en attente reste en texte.
5. Pour montrer une correction, saisir une durée sans unité : la validation est bloquée. Remettre **3 jours**. Valider chaque section.
6. **Lettre.** Relire, approuver, puis télécharger le JSON. Cliquer sur **Contrôler et déposer dans HAPI**. Télécharger le rapport HDR et rouvrir la lettre enregistrée. Le résultat attendu est 0 erreur et 3 ou 4 avertissements.

| Champ | Recherche publique | Code SNOMED CT du test |
|---|---|---|
| Motif | breast cancer | 254837009 |
| Actes et examens | lumpectomy | 735085002 |
| Allergies | pénicilline | 764146007 |
| Prescription | paracetamol | 777067000 |

Ne jamais saisir de phrase identifiante dans la recherche publique. Une panne de terminologie laisse possible la relecture en texte. Le rapport HDR contient les diagnostics techniques du serveur et doit rester local.

## Ce qu'il faut dire des limites

- Le contrôle européen est technique. Il ne vaut pas certification EHDS.
- Les noms de médicaments sont le point faible de la transcription. Le médecin relit le texte avant l'analyse.
- Le programme n'a pas de connaissance médicale : pas d'alerte entre amoxicilline et pénicilline, ni sur une dose anormale.
- Seules les prescriptions passent par `$populate` et `$extract`. L'audio n'est pas encore enregistré dans HAPI.
- Aucun médecin n'a encore été chronométré.

Le détail est dans [Fonctionnement et limites du modèle](limites_modele.md).

## Questions à poser au commanditaire

1. Pour une chirurgie ambulatoire, faut-il utiliser la classe `SS` ou conserver `AMB` ?
2. Les prescriptions d'une lettre approuvée doivent-elles rester `draft` ou passer à `active` ?
3. Le questionnaire SDC doit-il couvrir toutes les rubriques ?
4. Qui pourrait relire quelques lettres fictives pour mesurer le temps de relecture ?
5. Quand la charte graphique et les fichiers manquants seront-ils transmis ?

## Contrôles dans VS Code

À la racine du dépôt, ces commandes ne déposent aucune lettre. Le scénario libre utilise le module Python, Ollama, HAPI et [tx.fhir.org](https://tx.fhir.org/R4). Les choix du relecteur sont simulés. Le test structuré vérifie séparément les unités jour, semaine et mois.

~~~powershell
python -B -X utf8 -m unittest discover -s tests
node tests/test_fhir_allergies.mjs
node tests/test_posologie_fhir.mjs
node tests/test_suivi_fhir.mjs
node tests/test_hdr_summary.mjs
node tests/test_controle_hdr.mjs
node tests/test_alertes_relecture.mjs
node tests/test_interface_medecin.mjs
node tests/test_dictee_sdc.mjs
node tests/test_codage_sdc.mjs
node tests/test_codage_sdc.mjs --libre
node tests/valider_bundle_audio_5.mjs
~~~

Pour vérifier la dernière lettre de démonstration téléchargée, confirmer d'abord le nom affiché.

~~~powershell
$lettre = Get-ChildItem "$HOME\Downloads\lettre-sortie-senologie-demo*.json" | Sort-Object LastWriteTime -Descending | Select-Object -First 1
$lettre.Name
node tests/test_relecture_hapi.mjs $lettre.FullName
~~~

## Résultats du 17 décembre 2026

| Contrôle | Résultat |
|---|---|
| Tests Python | 80 réussis |
| Lettre avec deux prescriptions, sans dépôt | 0 erreur, 3 avertissements |
| Scénario libre avec quatre codes, sans dépôt | 0 erreur, 4 avertissements |
| Dernière lettre déposée depuis la maquette (Bundle/1139) | 0 erreur, 3 avertissements, 15 entrées identiques au fichier téléchargé |

Les comptages utilisent [HDR 1.0.0](https://hl7.eu/fhir/hdr/StructureDefinition-bundle-eu-hdr.html). Ils dépendent des terminologies disponibles et du contenu de la lettre. Les avertissements restants sont expliqués dans [Avertissements HDR](avertissements_hdr.md).
