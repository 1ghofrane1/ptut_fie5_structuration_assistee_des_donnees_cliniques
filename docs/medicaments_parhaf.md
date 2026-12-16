# Évaluer l’extraction de médicaments à partir de comptes rendus

Ce deuxième essai compare les trois configurations locales sur de vrais noms de médicaments et des mentions de prises issues de textes médicaux fictifs. Il teste la fidélité au texte. Les posologies du corpus ne constituent pas des recommandations médicales.

## Résultats du 16 décembre 2026

[Rapport détaillé](../tests/resultats_medicaments/rapport.html) et [tableau CSV](../tests/resultats_medicaments/modeles.csv). Le cas de suspension a été traité uniquement par Python. Les onze autres entrent dans le classement.

| Modèle | Cas exacts | F1 micro | JSON lisibles | Médiane par texte |
|---|---:|---:|---:|---:|
| Qwen2.5 7B | 5/11 | 0,800 | 17/17 | 9,96 s |
| PARTAGES 0.6B | 1/11 | 0,339 | 14/18 | 1,59 s |
| PARTAGES 1.7B | 1/11 | 0,581 | 17/17 | 1,25 s |

Conserver Qwen2.5 7B comme référence du POC. Sur les dix lignes de sortie, il retrouve neuf noms et neuf doses ou volumes liés au produit attendu. Il reste des erreurs sur les conditions de prise et les fréquences. Par exemple, « /8h » devient « 8h » et la durée « 07 jours » reste à relire. Le cas avec DOLIPRANE illustre aussi une limite de la notation stricte, qui exige la dénomination commune même quand le texte donne les deux noms. Le plafond de 384 tokens par appel peut contribuer aux quatre échecs JSON de la variante 0.6B.

## D’où viennent les données ?

- **Textes.** Health Data Hub et partenaires PARTAGES, [PARHAF-conclusion-annotated](https://huggingface.co/datasets/HealthDataHub/PARHAF-conclusion-annotated/tree/9872530b0ebdfb56cd4b6a461a190b8d801f14c2), fichier standalone/dev.zip, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Douze lignes tirées de sept comptes rendus d'hospitalisation. Les puces sont supprimées et le titre de la rubrique d'origine est repris en tête de chaque ligne, avec une ponctuation homogène. Chaque exemple indique le document et le numéro de ligne, à partir de 1. Les documents ne proviennent pas de dossiers de patients réels.
- **Nomenclature.** [Base de données publique des médicaments](https://base-donnees-publique.medicaments.gouv.fr/telechargement), fichier français des spécialités CIS_bdpm.txt, mise à jour du 30 novembre 2026. Pour chaque mention, le script cherche au moins une dénomination commercialisée avec autorisation active, dont le préfixe et une teneur ou un volume correspondent au critère retenu. La BDPM n'est pas transmise au modèle. Ce contrôle ne déduit aucun identifiant CIS du texte.
- **Références attendues.** Les annotations du jeu PARHAF portent sur la conclusion. Les champs médicament, quantité, fréquence, durée, voie et condition ont été préparés pour cette expérience avant exécution. Ils restent à relire par un professionnel. Les indications absentes ne sont pas complétées à partir de la BDPM.

Pour le contrôle lexical, les équivalences d'unités sont indiquées explicitement dans le fichier de test. Ainsi une mention de 1 g de paracétamol peut être recherchée parmi les dénominations à 1000 mg. Dans une spécialité associant plusieurs substances, le texte peut ne citer qu'une composante. Le contrôle de dénomination n'autorise pas à compléter l'autre. Le volume d'une seringue ne suffit pas à identifier une dose administrée.

## Ce que l’on mesure

Dix lignes concernent la sortie. Deux lignes d'entrée en cancérologie testent la distinction avec un traitement habituel et une suspension. Les autres spécialités incluent la cardiologie, la chirurgie orthopédique, la pneumologie, l'obstétrique et l'urologie. Ce choix diversifie les abréviations disponibles. Ces résultats ne sont pas propres à la sénologie.

Le [protocole commun](comparaison_qwen.md) s'applique sans modification du worker. Les modèles reçoivent uniquement le texte de chaque cas. Le classement porte sur les cas qui utilisent les trois modèles. Le tableau par champ compte les données attendues retrouvées et attribuées au bon médicament. Lorsqu'une ligne présente ensemble la dénomination commune et la marque, le test attend la dénomination commune. Une variante de libellé et une erreur de sens doivent être examinées séparément.

Un seul essai par modèle, avec des lignes isolées. Les résultats décrivent le modèle et les règles Python utilisés ensemble. Ils n'évaluent ni l'audio, ni une ordonnance complète, ni la pertinence clinique. Pour une validation indépendante, réserver d'autres documents et faire annoter prescriptions et statuts par un médecin avant toute modification des règles.

## Reproduire sur ce poste

Le [corpus versionné](../tests/dictee/medicaments_parhaf.json) est déjà prêt. Avec Ollama ouvert, exécuter depuis la racine du dépôt. La première commande recalcule les résultats et remplace les fichiers du deuxième essai uniquement.

~~~powershell
python -B -X utf8 tests/medicaments_parhaf.py
Start-Process .\tests\resultats_medicaments\rapport.html
~~~

Ajouter --reprise pour poursuivre une exécution interrompue. L'option --rapport reconstruit uniquement le rapport. L'option --sources vérifie les empreintes des deux fichiers sources, contrôle les dénominations et reconstruit les cas. Elle utilise l'archive dans tests/dictee et le fichier CIS conservé dans D:\Fyrstain-modeles. Si la BDPM en ligne change, une nouvelle version doit être vérifiée et documentée avant de remplacer les données de référence.
