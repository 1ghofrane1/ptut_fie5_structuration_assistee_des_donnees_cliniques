# Choisir un modèle pour l’extraction dans Fyrstain

Le test mesure ce que le worker rend à la maquette à partir d'une dictée déjà transcrite. Whisper, les recherches terminologiques, les opérations SDC et la validation HDR sont hors de ce périmètre.

## Décision pour le POC du 16 décembre 2026

Conserver **Qwen2.5 7B** pour la démonstration. Sur 12 textes fictifs, un cas a été entièrement traité par les règles. Les 11 autres donnent les résultats suivants sur ce PC équipé de 16 Go de RAM et d'une RTX 3050 Laptop de 4 Go.

| Modèle | Cas exacts | F1 micro | Objets JSON lisibles | Temps médian par texte |
|---|---:|---:|---:|---:|
| Qwen2.5 7B | 11/11 | 1,000 | 24/24 | 5,88 s |
| PARTAGES Qwen3 0.6B | 2/11 | 0,357 | 19/23 | 1,92 s |
| PARTAGES Qwen3 1.7B | 5/11 | 0,564 | 23/23 | 0,95 s |

Le 1.7B est le plus rapide sur cet essai. Dans le cas « habituel », il a proposé un médicament de sortie alors que le texte décrivait une prise antérieure à l'admission. Dans « lien », il a interprété « Un comprimé » comme un deuxième produit. Le 0.6B a notamment classé une phrase de suivi dans les allergies. Ces erreurs comptent davantage pour le choix du POC que le gain de temps.

Il s'agit d'une comparaison exploratoire des trois configurations telles qu'intégrées, sans adaptation des consignes à chaque modèle. Les téléchargements et conversions en arrière-plan ont pu modifier les temps, particulièrement pour le 0.6B. Ces résultats ne sont pas comparables au F1 lexical sur les conclusions PARHAF, dont la tâche et les références sont différentes.

## Reproduire sur ce poste

Utiliser le terminal PowerShell de VS Code à la racine du dépôt, avec le Python système et Ollama ouverts. La maquette et HAPI peuvent rester fermés. Les scripts ne modifient pas le modèle par défaut du serveur audio.

~~~powershell
ollama list
python -B -m unittest discover -s tests -p test_comparer_qwen.py
python -B -X utf8 tests/comparer_qwen.py --sortie tests/essai_qwen
python -B -X utf8 tests/rapport_qwen.py tests/essai_qwen
Start-Process .\tests\essai_qwen\rapport.html
~~~

Ajouter --reprise à la commande de comparaison pour continuer un essai interrompu dans le même dossier. Un essai complet écrase les résultats de ce dossier si on le réutilise sans --reprise. Choisir un dossier distinct par répétition. Pendant les mesures, garder le PC branché et éviter de solliciter Ollama depuis d'autres applications.

- [Ouvrir la comparaison des cas avec appel au modèle](../tests/resultats_qwen/rapport.html)
- [Consulter les scores des modèles](../tests/resultats_qwen/modeles.csv)
- [Consulter les scores du worker entier](../tests/resultats_qwen/bilan.csv)
- [Lire les textes et réponses attendues](../tests/dictee/comparaison_qwen.json)

## Protocole

Les 12 cas sont fictifs, écrits pour le projet et proches des règles existantes. Les références techniques sont définies avant les essais. Aucun modèle n'est entraîné. Chaque scénario est exécuté une fois par configuration. Une règle Python peut traiter intégralement une phrase, par exemple la négation dans le cas « absence ». Pour comparer les modèles, le rapport ne compte que les cas ayant déclenché des requêtes pour les trois modèles. Le CSV du worker conserve tous les cas.

Les trois modèles utilisent Ollama, une quantification Q4_K_M, les mêmes consignes du worker, une température de 0 et une fenêtre de 4 096 tokens. Pour borner le temps de test, la comparaison ajoute un plafond de 384 tokens générés par appel. Cette limite peut tronquer des réponses. Le serveur habituel ne la fixe pas. Les fichiers JSON sauvegardent l'empreinte du protocole, l'identifiant du modèle installé, le temps par cas, les sorties et les écarts. La médiane couvre le traitement complet du texte après une requête de chargement, y compris les appels en échec. La charge du PC et la répartition CPU/GPU peuvent modifier ces durées.

Les modèles du [Health Data Hub](https://huggingface.co/HealthDataHub) ont été adaptés au domaine médical à partir de modèles de base. On teste leur compatibilité directe avec les instructions existantes et le format JSON. Le résultat ne mesure pas leur connaissance générale du français médical. Le modèle généraliste a déjà servi à développer les consignes, ce qui peut l'avantager.

## Lire les erreurs avant de choisir

Chaque citation rattachée à une rubrique, chaque produit et chaque attribut de prescription associé au produit comptent pour un élément. Une durée placée sur le mauvais médicament produit une omission et un ajout. Un passage conservé dans « À relire » peut être une décision prudente même si la référence attend une rubrique. La correspondance ignore la casse, les espaces multiples, la forme des apostrophes et certains signes de ponctuation aux extrémités. Elle reste stricte sur les termes et les unités.

La précision est la part correcte des éléments retournés. Le rappel est la part des éléments attendus retrouvée. Le F1 micro combine les deux en regroupant les éléments de tous les cas. Une erreur de lecture JSON compte comme un échec du cas et tous les éléments attendus sont alors comptés comme manquants. Le nombre d'objets JSON lisibles rapporté au nombre d'appels ne garantit pas la conformité du contenu.

Priorité aux négations, aux allergies, aux omissions et aux associations produit–durée. Examiner ensuite les cas entièrement exacts, le F1, puis la latence à qualité comparable. Avant une décision clinique, faire annoter de nouveaux cas indépendants par un praticien, conserver une série de test à part et répéter les mesures en faisant varier l'ordre des modèles. Les annotations de conclusion de PARHAF ne couvrent pas les produits, les posologies et toutes les rubriques du POC.

## Installation des deux modèles PARTAGES sur un autre poste Windows x64

Les fichiers sources sont publics. Voir [PARTAGES 0.6B](https://huggingface.co/HealthDataHub/PARTAGES-Qwen3-0.6B-PDAPT-SLERP) et [PARTAGES 1.7B](https://huggingface.co/HealthDataHub/PARTAGES-Qwen3-1.7B-PDAPT-SLERP). Les scripts épinglent les révisions, vérifient les empreintes des fichiers et utilisent [llama.cpp b6990](https://github.com/ggml-org/llama.cpp/releases/tag/b6990) pour convertir puis quantifier localement les poids. Ollama importe le GGUF sous un nom distinct. Les modèles du catalogue Ollama nommés qwen3:0.6b et qwen3:1.7b ne correspondent pas aux deux variantes PARTAGES.

Ces commandes d'installation sont inutiles si les trois noms apparaissent déjà dans ollama list. Prévoir le téléchargement des poids PARTAGES (environ 5,6 Go), les outils et de l'espace pour la conversion. Ce poste dispose de Python 3.13, requests, PyTorch CPU, NumPy et des dépendances de Transformers. Le dossier D:\Fyrstain-modeles contient les sources et les outils de conversion, hors du dossier de la maquette.

~~~powershell
python -B tests/outils_partages.py
python -B -X utf8 tests/installer_partages.py 0.6 1.7
ollama list
~~~
