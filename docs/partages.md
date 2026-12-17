# Évaluer la transcription et l'extraction

## Sources et choix du modèle

Le portail [PARTAGES](https://huggingface.co/spaces/HealthDataHub/PARTAGES) regroupe plusieurs ressources. [PARCOMED](https://huggingface.co/datasets/HealthDataHub/PARCOMED) fournit des textes médicaux et des jeux pour l'adaptation des modèles. Pour comparer une sortie à une annotation, nous avons retenu [PARHAF-conclusion-annotated](https://huggingface.co/datasets/HealthDataHub/PARHAF-conclusion-annotated), produit par le Health Data Hub et les partenaires PARTAGES. Les comptes rendus sont fictifs. D'autres annotations concernent [les biomarqueurs](https://huggingface.co/datasets/HealthDataHub/PARHAF-biomarkers-annotated), [la réponse au traitement](https://huggingface.co/datasets/HealthDataHub/PARHAF-response_to_treatment-annotated) et [l'infectiologie](https://huggingface.co/datasets/HealthDataHub/PARHAF-infectiology-annotated). Ces tâches demandent leurs propres champs et critères.

[PARTAGES Qwen3 4B](https://huggingface.co/HealthDataHub/PARTAGES-Qwen3-4B-PDAPT-SLERP) est une base adaptée au domaine médical par poursuite du préentraînement. Sa fiche ne garantit pas la production du JSON attendu par le worker. Conserver Qwen2.5 7B pour la démonstration. Pour comparer les modèles, réserver d'autres cas, vérifier leur absence du corpus d'adaptation si possible et mesurer les erreurs de champs, les oublis, le temps de calcul et la validité JSON à protocole identique.

## Comparaison exploratoire sur cinq extraits

Le script utilise le jeu dev de 108 documents, dont huit comptes rendus d'hospitalisation de cancérologie adulte. Il conserve les cinq avec une conclusion non vide après retrait du titre et intégralement présente dans les 600 derniers caractères. Les trois annotations réduites au titre sont exclues. L'archive publique est téléchargée à une révision fixe, contrôlée par SHA-256 et ignorée par Git. Seuls les identifiants et mesures sont sauvegardés.

~~~powershell
python -B tests/evaluer_partages.py
python -B tests/evaluer_partages.py --titres
~~~

Le premier test appelle le worker Python via son module et Ollama. Le second appelle la fonction de repérage de la maquette. Ajouter --rapport suivi d'un nouveau chemin JSON pour garder les résultats.

| Méthode | F1 lexical moyen | Correspondances exactes normalisées |
|---|---:|---:|
| [Synthèse du worker](../tests/resultats_partages.json) | 0,326 | 0/5 |
| [Repérage par titre](../tests/resultats_titres.json) | 1,000 | 5/5 |

Le score par extrait vaut deux fois le nombre de mots communs, répétitions comprises, divisé par la somme des longueurs en mots. On ignore la casse et la ponctuation. La moyenne donne le même poids à chaque extrait. Ce score ne mesure ni les négations ni la pertinence clinique. La synthèse du séjour peut exclure des éléments figurant dans la conclusion. Sur un cas, le worker n'a proposé aucune synthèse. La règle de titre a été ajustée sur ces cinq cas. Elle sert uniquement d'aide visuelle à la comparaison, sans ajout automatique à la lettre. Aucun de ces scores ne prédit la performance sur de nouvelles dictées. Cette mesure a été faite avec le premier worker et n'a pas été refaite. Pour la version actuelle, voir [Évaluation du worker](evaluation_worker.md).

## Mesurer Whisper avec une lecture humaine

Le test de fonctionnement sur test 5.m4a a renvoyé 106 mots séparés par des espaces. La transcription précédente ne constitue pas une référence humaine indépendante. Pour obtenir un taux d'erreur, afficher la conclusion fictive suivante, la lire exactement en enregistrant sa voix puis conserver le fichier hors du dépôt.

~~~powershell
$cas = 'CANCERO-ADULTE-00387_CRH.json'
python -B tests/evaluer_partages.py --lire $cas
~~~

Avec le worker du port 8001 actif et une lecture enregistrée dans Téléchargements sous le nom lecture.m4a, lancer la commande suivante. Le client Python utilise requests.

~~~powershell
python -B tests/evaluer_partages.py --lire $cas --audio "$HOME\Downloads\lecture.m4a" --rapport "$HOME\Downloads\mesure-whisper.json"
~~~

Le WER correspond à la somme des insertions, suppressions et substitutions divisée par le nombre de mots de référence. Un résultat de 0,10 correspond à 10 %. Les différences de transcription des nombres et abréviations peuvent augmenter le score. Répéter sur plusieurs cas et locuteurs avant toute conclusion. Aucune mesure sur une lecture humaine de PARTAGES n'est encore disponible.
