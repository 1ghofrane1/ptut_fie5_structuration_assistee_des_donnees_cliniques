# Comparaison directe des modèles sur des comptes rendus entiers

## Question

Quel modèle fournit les champs les plus fiables en une requête locale, avant toute adaptation du worker de Fyrstain ? On compare six configurations Ollama quantifiées en Q4_K_M sur les mêmes documents. Le test ne modifie aucun fichier du worker et ne demande aucune génération de FHIR.

## Décision pour le POC du 16 décembre 2026

Retenir **Qwen2.5 7B** pour la prochaine itération du worker. Il arrive premier en F1 direct dans les deux modes. Dans chaque mode, il reste premier sur les douze sous-ensembles obtenus en retirant successivement un dossier. Le classement porte sur 12 documents, 123 éléments de référence et 144 générations. Les deux modes utilisent les mêmes dossiers.

| Modèle | Structure conforme en texte brut | F1 direct texte brut | F1 texte brut sans balises | F1 direct conversation | F1 conversation sans balises |
|---|---:|---:|---:|---:|---:|
| Qwen2.5 7B | 10/12 | 69,5 % | 69,5 % | 65,1 % | 65,1 % |
| Qwen2.5 3B | 8/12 | 39,3 % | 39,3 % | 36,5 % | 36,5 % |
| PARTAGES Qwen3 0.6B | 0/12 | 0 % | 0 % | 0 % | 0 % |
| PARTAGES Qwen3 1.7B | 1/12 | 3,1 % | 51,9 % | 0 % | 0 % |
| PARTAGES Qwen3 4B | 1/12 | 13,2 % | 17,8 % | 35,2 % | 67,5 % |
| PARTAGES Qwen3 8B | 0/12 | 0 % | 60,9 % | 0 % | 56,6 % |

En texte brut, Qwen2.5 7B atteint 64,3 % de F1 sur les prescriptions et une médiane de 19,26 s par dossier. PARTAGES 8B fournit douze réponses structurellement conformes après retrait des balises, avec un F1 de 43,4 % sur les prescriptions et une médiane de 32,95 s. PARTAGES 4B mérite attention si la priorité devient la vitesse en mode conversation. Avec la tolérance aux balises, son F1 global atteint 67,5 % en 11,15 s de médiane.

Aucun des six modèles ne reproduit entièrement un seul dossier selon les critères stricts. La prochaine étape est de vérifier les informations proposées contre les passages sources, en priorité les allergies, les rythmes et les durées, puis de tester le worker sur des dossiers indépendants avec relecture médicale. Cette campagne ne teste ni la transcription, ni la conformité FHIR, ni le dépôt HAPI.

## Consulter les résultats

- [Rapport en texte brut](sans_gabarit/rapport.html) et [rapport en mode conversation](sorties/rapport.html). Sélectionner un modèle et un dossier pour voir la réponse originale, la référence et les différences. Les rapports fonctionnent hors ligne.
- [Comparaison des deux modes](sans_gabarit/controle.csv) et [bilan en texte brut](sans_gabarit/bilan.csv).
- [Bilan des modèles](sorties/bilan.csv) et [détail des scores](sorties/scores.json).
- [Consigne commune](consigne.txt) et [attendus préparés avant les essais](reference.json).
- Le répertoire sorties contient aussi les réponses intégrales de l'API en JSON, une par document et par modèle, ainsi que l'empreinte du contenu envoyé, les paramètres, la version d'Ollama et l'identifiant local des poids.

## Exemples à vérifier dans le rapport en texte brut

Sélectionner Qwen2.5 7B et déplier le compte rendu complet.

- **GYNECOLOGIE-00054**. La prescription de sortie nomme le paracétamol sans durée. La réponse ajoute « 4 jours ». Une durée sans justification dans la prescription doit rester à confirmer.
- **GYNECOLOGIE-00099**. La phrase « Aucune allergie connue » devient `null`. La distinction entre une négation explicite et une information absente est perdue.
- **GYNECOLOGIE-00103**. Le modèle garde « PENICILLINE » en omettant le libellé de la ligne. Le score de copie exacte pénalise aussi cet écart de forme. Il faut donc lire les divergences avant d’en apprécier la gravité.

## Données

Health Data Hub et partenaires du projet PARTAGES, [PARHAF, révision 60426ccd](https://huggingface.co/datasets/HealthDataHub/PARHAF/tree/60426ccdbbbb335e0281f2e5c236b89100ffbd42), archive standalone/data.zip. Licence [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Les comptes rendus portent sur des patients fictifs. D'après la fiche du corpus, ils ont été rédigés par des internes et relus par des pairs. Les douze textes proviennent du répertoire GYNECOLOGIE, catégorie CRH. Les textes en entrée sont complets, sans sélection de passages, traduction ou correction. Les références et les réponses des modèles sont des travaux d'évaluation distincts.

Les cas ont été choisis avant les essais en fonction de la diversité des situations de chirurgie mammaire. Ils comprennent des actes bilatéraux, des reconstructions, des interventions conservatrices, des mastectomies, des allergies positives ou absentes, des classes médicamenteuses non nommées, des prescriptions multiples et des contrôles datés. Ils ne sont pas un échantillon aléatoire. Le corpus diffusé est une partition publique d'entraînement. Une exposition antérieure des modèles à certains textes ne peut pas être exclue. Les résultats ne valent ni validation clinique ni test sur des dossiers hospitaliers privés.

## Protocole figé

Chaque modèle lit une fois chaque document dans chacun des deux modes. En mode conversation, Ollama applique le gabarit associé au modèle installé. Pour PARTAGES, le fichier d’installation définit le même gabarit ChatML minimal pour les quatre tailles. Le contrôle en texte brut envoie le contenu du message tel quel à `/api/generate` avec `raw=true`, sans préfixes de rôles. C’est le test le plus proche d’une entrée identique pour tous. Les tokeniseurs et les critères d’arrêt peuvent différer. Le contrôle, étendu aux douze cas après les premiers essais, permet de vérifier si le classement dépend du gabarit.

1. Définir les références techniques en relisant les douze textes avant génération. Pour éviter les erreurs de saisie, references.py copie les lignes sources sélectionnées. Les attributs de prescription et le côté ont été renseignés séparément. Le script de génération ne passe aux modèles ni ces annotations ni les résultats des autres modèles.
2. Chaque modèle reçoit un seul message utilisateur contenant la consigne puis le document. Les deux seules balises entourent le compte rendu. Aucune instruction système ajoutée, aucun exemple corrigé, découpage, prétraitement clinique, recherche externe, outil, schéma JSON forcé ou deuxième appel de correction. Les gabarits de dialogue des modèles installés restent actifs.
3. Les paramètres communs sont une température de 0, une graine de 42, une fenêtre de 4 096 tokens et un plafond de 768 tokens générés. Les réponses arrêtées à la limite sont signalées. Le plafond commun peut désavantager les modèles bavards. Une seule génération par couple modèle-document. La requête de chargement initiale ne contient pas de document. La latence est indicative, après chargement et avec réutilisation possible du préfixe par Ollama. Certains téléchargements ont eu lieu pendant la mesure.
4. Le code de notation lit ensuite les réponses figées. Il ne fait jamais appel à un modèle pour juger ou corriger un autre modèle. Il contrôle les empreintes des entrées. Les réponses déjà enregistrées sont réutilisées lors d'une reprise à protocole identique.
5. Le choix du POC s'appuie d'abord sur le F1 global des réponses directement exploitables. Examiner ensuite le F1 des prescriptions, les omissions et ajouts de produits, le côté opéré, les allergies et les dates. À résultats comparables, préférer le modèle plus rapide sur ce poste. Les modèles PARTAGES sont des bases adaptées au biomédical. L'essai évalue leur capacité immédiate à suivre cette instruction avec la configuration locale, sans trancher la question générale de leur connaissance médicale.

## Lecture des scores

Le JSON doit être un objet sans clé dupliquée, avec les clés et types exacts demandés. Un JSON syntaxiquement lisible peut être non conforme, par exemple si le côté est « droit » au lieu de « droite ». Une sortie non conforme compte comme une omission de tous les éléments du document dans le score principal. Les ajouts sont décomptés uniquement sur les réponses exploitables. Un modèle muet ou entièrement hors format peut donc avoir zéro ajout sans être fiable.

Le F1 global regroupe les éléments de tous les documents. Un élément est un champ non vide, un nom de produit ou un attribut rattaché à ce nom. Les répétitions comptent. Les valeurs absentes correctement laissées à null ne donnent pas de points. On neutralise la casse, certains espaces, le point final, les variantes d'apostrophe et du signe de multiplication. La négation, les chiffres et les unités restent significatifs. Une citation légèrement reformulée peut compter à la fois comme une omission et un ajout. Le score est une mesure de fidélité à un contrat d'extraction, pas une mesure de justesse médicale au sens large.

Deux lectures complémentaires montrent l'effet du format. La première tolère une paire de balises Markdown autour d'un objet JSON. La seconde compte les éléments récupérables sous les clés demandées dans un objet lisible, même si d'autres clés ne sont pas conformes. Ces calculs ne changent ni les réponses brutes ni le classement principal. Une réponse en texte libre doit être analysée manuellement.

## Reproduire sur le poste de Ghofrane

Ouvrir un terminal PowerShell à la racine du dépôt. Le serveur Flask, le serveur HAPI et Whisper ne sont pas nécessaires. Le script ne contacte qu'Ollama en local pour l'inférence. Si l'archive source est absente, il la télécharge depuis le dépôt public et vérifie son empreinte.

~~~powershell
ollama list
python -B -X utf8 -m unittest discover -s tests/qwen_direct
python -B -X utf8 tests/qwen_direct/rapport.py
python -B -X utf8 tests/qwen_direct/rapport.py tests/qwen_direct/sans_gabarit
Start-Process .\tests\qwen_direct\sans_gabarit\rapport.html
Start-Process .\tests\qwen_direct\sorties\rapport.html
~~~

Pour exécuter une nouvelle campagne indépendante, choisir un dossier vide. Compter un temps d'inférence variable selon les ressources du poste. La même commande permet de reprendre après interruption.

~~~powershell
python -B -X utf8 tests/qwen_direct/executer.py --sortie tests/qwen_direct/essai2/sorties
python -B -X utf8 tests/qwen_direct/sans_gabarit.py --campagne tests/qwen_direct/essai2
python -B -X utf8 tests/qwen_direct/rapport.py tests/qwen_direct/essai2/sorties
python -B -X utf8 tests/qwen_direct/rapport.py tests/qwen_direct/essai2/sans_gabarit
~~~

Les modèles Qwen2.5 sont ceux déjà présents dans Ollama. Les modèles [PARTAGES](https://huggingface.co/HealthDataHub) ont été convertis depuis les poids publics de chaque révision épinglée dans [installer_partages.py](../installer_partages.py) avec llama.cpp b6990 puis importés sous les noms fyrstain-partages:0.6b, :1.7b, :4b et :8b. Ce sont des configurations locales quantifiées et non des poids pleine précision. Les modèles standards qwen3 du catalogue Ollama ne sont pas les variantes PARTAGES.
