# Interface de relecture du médecin

L'écran **Relecture médicale** montre une ligne par information. Un panneau reprend tout ce qui reste à traiter, à côté de la dictée d'origine.

## Ce que voit le médecin

| Élément | Fonctionnement |
|---|---|
| Résumé | Une ligne par information : intitulé, valeur, bouton **Source**, bouton **Modifier**. Les rubriques vides sont regroupées sous « Non renseigné ». |
| Phrase source | **Source** surligne la phrase dans la dictée. Ouvrir une ligne la surligne aussi. Sur un petit écran, la phrase s'affiche sous la ligne. |
| Alertes | Le panneau les trie : contradiction, à compléter, à vérifier. Un clic mène à la ligne. Le message figure aussi sur chaque ligne concernée. |
| Information manquante | Les rubriques vides et les doses, rythmes ou voies absents sont listés dès l'ouverture. Rien n'est rempli automatiquement. |
| Correction | Une seule ligne s'ouvre. **Entrée** ou **Terminé** la referme, **Rétablir la proposition** annule. |
| Réponse en un clic | Durée, information présente ou absente, côté, date et classement d'une phrase se règlent sur la ligne. |
| Code SNOMED CT | **Associer un code** figure sur la ligne. Le nom du médicament est déjà rempli, le médecin lance la recherche. Le code choisi reste affiché sur la ligne. |
| Paliers et dates | Volet séparé dans la correction, ouvert d'office s'il est rempli. |

Une alerte disparaît quand les lignes concernées sont validées. Une alerte sans ligne correspondante reste affichée jusqu'à **Vu**, et elle est rappelée avant l'approbation de la lettre.

## Charte graphique

Couleurs et polices relevées sur fyrstain.com le 17 décembre 2026 : rouge `#E40032`, ardoise `#333F4C`, gris `#EFF0F1`, titres en Georama, texte en Lato. Les polices sont intégrées au fichier, qui s'affiche donc sans Internet. Le logo vient du site : à remplacer si le client envoie une autre version.

| Couleur | Sens |
|---|---|
| Rouge | Action principale, ou **Contradiction** en étiquette pleine |
| Ocre | À compléter ou à vérifier |
| Jaune | Phrase source en cours de lecture |
| Ardoise | Identité de la patiente, boutons secondaires, code associé |

L'en-tête, le bandeau d'identité et la barre du bas occupent toute la largeur de la fenêtre. Le contenu s'arrête à 1640 px pour rester lisible. Le bandeau d'identité reste visible pendant le défilement. Les animations durent au plus 220 ms, sauf l'étiquette d'un code ajouté, et respectent le réglage « réduire les animations » du système.

## Règles de sécurité

- Une section qui contient un point « à compléter » ne peut pas être validée.
- **Valider les sections sans alerte** ne concerne jamais les prescriptions, les allergies ni une section avec un point ouvert. Les rubriques vides de ces sections sont alors confirmées vides.
- Aucune réponse médicale n'est présélectionnée, même au clavier.

## Nombre de clics

Le même parcours a été joué avec de vrais clics dans Edge, avant et après, de l'ouverture de la relecture à l'affichage de la lettre.

| Cas | Avant | Après |
|---|---|---|
| Dictée d'exemple, rien à corriger | 6 | 4 |
| Durée manquante et allergie à préciser | 10 | 6 |

Le choix dans une liste déroulante compte pour deux clics. Cette mesure date du 16 décembre, avant la nouvelle charte. Le parcours est simulé : il ne dit rien du temps réel d'un médecin.

## Temps de relecture

La mesure commence à l'ouverture de la relecture et s'arrête à l'approbation de la lettre. Une pause compte au plus 60 secondes. L'attente d'un service et l'onglet masqué ne comptent pas.

Après l'approbation, **Voir les décisions de relecture** affiche le temps et le nombre de clics. **Télécharger la mesure** produit un fichier JSON avec le temps à chaque validation et le nombre de valeurs acceptées, corrigées, ajoutées ou retirées. Il ne contient aucun texte de la dictée.

Pour un essai : donner la même dictée à plusieurs relecteurs, ne pas les aider, puis garder un fichier par relecteur. **Aucun médecin n'a encore été chronométré.**

## Services indisponibles

| Panne | Ce qui est conservé | Ce que le médecin peut faire |
|---|---|---|
| Serveur audio, pendant la transcription | Enregistrement | Réessayer ou saisir le texte |
| Serveur audio ou Qwen, pendant l'analyse | Dictée | Réessayer, ou continuer et classer chaque phrase |
| Séparation du suivi | Dictée et propositions | Vérifier le texte ou reprendre l'analyse |
| HAPI, à la préparation | Dictée et propositions, sans relancer Qwen | Réessayer ou continuer sans HAPI |
| HAPI, à l'approbation | Corrections | Réessayer ou approuver sans HAPI |
| HAPI, au dépôt | Lettre approuvée | Réessayer ou télécharger |
| Recherche de codes | Texte | Continuer sans code |

Sans HAPI, les prescriptions sont préparées par la maquette au lieu de `$populate` et `$extract`. L'écran l'indique. Le contrôle HDR et le dépôt restent obligatoirement faits par HAPI, quand il répond de nouveau.

Recharger la page efface la relecture en cours.

## Vérifier

```powershell
node tests/test_interface_medecin.mjs
node tests/test_alertes_relecture.mjs
```

Ces tests n'utilisent ni navigateur, ni réseau, ni Qwen, ni HAPI.
