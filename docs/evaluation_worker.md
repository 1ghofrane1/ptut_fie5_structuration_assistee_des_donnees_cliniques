# Évaluation du worker : Qwen seul, worker initial, worker optimisé

Mesures du 16 décembre 2026, avec `qwen2.5:7b`, sur le poste de développement (RTX 3050, 4 Go). Textes : comptes rendus fictifs PARHAF (Health Data Hub, CC BY 4.0).

## Résultat à retenir

Sur 8 comptes rendus jamais vus pendant le développement :

| | Qwen seul | Worker initial | Worker optimisé |
|---|---:|---:|---:|
| Précision | 68,3 % | 61,6 % | **96,5 %** |
| Rappel | 73,2 % | 80,4 % | **98,2 %** |
| F1 | 70,7 % | 69,8 % | **97,4 %** |
| F1 des prescriptions | 66,7 % | 77,8 % | **98,7 %** |
| Médicaments corrects / oubliés / ajoutés à tort | 11 / 0 / 5 | 9 / 2 / 5 | **11 / 0 / 0** |
| Allergies correctes | 4 / 8 | 7 / 8 | **8 / 8** |
| Temps médian par compte rendu | 21,6 s | 117,8 s | **9,4 s** |

La seule erreur de prescription est un rythme manquant : « PARACETAMOL 1g par 6h ». Le champ reste vide, rien n'est inventé.

Relancé le 17 décembre après une correction, le jeu de contrôle donne 98,2 %. Ce jeu a servi à corriger le worker : ce n'est plus une mesure indépendante. Voir [Fonctionnement et limites du modèle](limites_modele.md).

## Les trois jeux de textes

| Jeu | Textes | Rôle | F1 Qwen seul | F1 worker initial | F1 worker optimisé |
|---|---:|---|---:|---:|---:|
| Départ | 12 | Ceux de la comparaison des modèles. Ont servi à écrire les règles | 71,6 % | 48,3 % | 100 % |
| Nouveaux | 10 | Tirés au sort ensuite. Premier passage, puis correction des erreurs | 57,1 % | non mesuré | 89,9 %, puis 100 % |
| Contrôle | 8 | Tirés au sort après les corrections | 70,7 % | 69,8 % | **97,4 %** |

Les 100 % ne sont pas une preuve de qualité : le code a été réglé sur ces textes. Seul le jeu de contrôle donne une estimation honnête. Après cette mesure, la lecture des dictées libres a encore été retouchée ; les trois jeux ont été relancés et le score de contrôle n'a pas changé.

## Ce que montre la mesure de départ

Sur les 12 premiers comptes rendus, le worker initial était moins bon que Qwen seul (48,3 % contre 71,6 %) et environ six fois plus lent (131 s contre 23 s, 941 appels à Qwen contre 12).

- **Prescriptions** : 9 médicaments sur 22 n'étaient pas proposés comme prescriptions, et 7 étaient ajoutés à tort, surtout des traitements d'entrée.
- **Motif et conclusion** : le texte était conservé, mais rangé ailleurs (« Actes et examens » ou « à relire »).
- **Allergies** : 11 sur 12 étaient correctes, contre 3 sur 12 pour Qwen seul, qui perd presque toujours « pas d'allergie ».

## Ce qui a changé

1. **Sections.** Le code repère les titres du compte rendu. Un traitement d'entrée ne peut plus devenir une prescription.
2. **Moins d'appels.** Les lignes à classer sont envoyées ensemble, et non une par une : 28 appels au lieu de 941 sur les 12 textes.
3. **Réponse JSON imposée** par un schéma à chaque appel. Une réponse coupée envoie le passage à la relecture.
4. **Prescriptions.** Qwen donne seulement le nom du médicament, vérifié dans le texte. La dose, le rythme, la durée et la condition sont relus mot pour mot par `worker/regles.py`. Une valeur absente ou ambiguë reste vide.
5. **Allergies.** Quatre statuts : confirmée, suspectée, absence explicite, non renseignée. Un cinquième, « à vérifier », couvre les phrases qui affirment et nient à la fois.
6. **Alertes** affichées en tête de la relecture : allergie incertaine, allergie à un produit prescrit, deux doses différentes, côté opéré différent, date de fin ou de reprise.

## Depuis cette mesure

La quantité par prise est maintenant séparée du rythme. Pour comparer avec les mêmes références, le rapport réunit les deux (« 1 cp » et « x 4 par jour »). Les trois jeux relancés donnent 100 % sur les prescriptions, y compris « par 6h », corrigé depuis. Le jeu de contrôle a servi à cette correction : son nouveau score n'est plus une estimation indépendante. Détail : [Prescriptions](prescriptions_fhir.md).

## Méthode

Les champs comparés sont le motif, les allergies, la conclusion et les cinq informations de chaque prescription. Le côté opéré et la date de contrôle ont été ajoutés au worker ensuite. Ils sont notés à part, voir [Suivi après la sortie, côté et dates](suivi_fhir.md).

- **Lecture tolérante** (tableaux ci-dessus) : accents, espaces et libellés ignorés. Une phrase attendue compte si elle figure dans la réponse, même entourée d'autres phrases.
- **Lecture stricte** : copie exacte. Sur le jeu de contrôle, Qwen seul obtient 56,0 %, le worker initial 58,9 % et le worker optimisé 74,3 %. Le worker optimisé perd ici des points car il ajoute d'autres phrases au motif et à la conclusion.

## Limites

- Huit textes de contrôle restent un petit échantillon. Les références ont été écrites par l'équipe de développement, sans relecture par un médecin.
- Les comptes rendus PARHAF se ressemblent. Un document avec d'autres titres peut donner un score plus bas.
- Le classement des phrases d'évolution, des actes et des examens n'est pas noté : aucune référence n'existe pour ces rubriques.
- L'alerte d'allergie compare les mots. Elle ne sait pas que l'amoxicilline est une pénicilline.
- Ces textes sont écrits. Les erreurs de transcription de Whisper ne sont pas mesurées ici.
- La lecture des dictées libres est vérifiée par 27 cas (27 réussis), qui ont servi au développement.

## Refaire les mesures

```powershell
python -B -X utf8 tests/qwen_direct/evaluer_worker.py --nom essai --jeu controle
python -B -X utf8 tests/qwen_direct/rapport_worker.py --nom essai --jeu controle
```

Après une modification du worker, choisir un nouveau `--nom` : les anciens résultats ne sont jamais écrasés. Rapports détaillés, texte par texte : [contrôle](../tests/resultats_worker/apres_controle/rapport.html), [worker initial sur le contrôle](../tests/resultats_worker/avant_controle/rapport.html), [worker initial sur les 12 textes](../tests/resultats_worker/avant/rapport.html).
