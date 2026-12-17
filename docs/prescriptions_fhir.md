# Prescriptions : de la dictée à la `MedicationRequest`

1. Qwen donne le nom du médicament. [`worker/regles.py`](../worker/regles.py) relit le reste dans la phrase, mot pour mot.
2. Le médecin corrige les champs. Sous chaque prescription, la maquette affiche ce qui est **structuré dans FHIR**, **gardé en texte** ou **non dicté**.
3. `lirePosologie()`, dans la [maquette](../web/Maquette_Fyrstain_V6.html), traduit le texte relu en FHIR.

Exemple : « paracétamol 500 mg, deux comprimés trois fois par jour si douleur pendant 5 jours ».

| Champ relu | Valeur | Élément FHIR |
| --- | --- | --- |
| Dose | 500 mg | `medicationCodeableConcept.text` : « paracétamol 500 mg » |
| Quantité par prise | deux comprimés | `doseAndRate.doseQuantity` : 2, comprimé |
| Rythme | trois fois par jour | `timing.repeat` : `frequency` 3, `period` 1, `periodUnit` `d` |
| Durée | 5 jours | `timing.repeat.boundsDuration` (par `$extract`) |
| Condition | si douleur | `asNeededCodeableConcept`, code SNOMED CT 22253000 |

Sans quantité (« paracétamol 1 g trois fois par jour »), 1 g est la dose de chaque prise et va dans `doseQuantity`.

## Ce qui est reconnu

| Dictée | FHIR |
| --- | --- |
| « 2 à 3 fois par jour » | `frequency` 2, `frequencyMax` 3 |
| « toutes les 4 à 6 heures » | `period` 4, `periodMax` 6, `h` |
| « matin et soir », « 1-0-1 » | `when` : `MORN`, `EVE`, et `frequency` 2 |
| « avant les repas », « au coucher » | `when` : `AC`, `HS` |
| « à 8 h et 20 h » | `timeOfDay` |
| « chaque lundi » | `dayOfWeek` |
| « maximum 3 g par jour » | `maxDosePerPeriod` |
| « maximum 3 fois par jour » | `frequencyMax` 3 |
| « un à deux comprimés » | `doseRange` |
| « si besoin » | `asNeededBoolean` |
| « à jeun » | `additionalInstruction` |

La citation originale et les corrections restent dans le QuestionnaireResponse. Chaque instruction décrit sa propre prise.

## Ce qui n'est jamais deviné

Si un mot du rythme n'est pas compris, le rythme **entier** reste en texte et la dose n'est pas présentée comme une dose par prise.

- **« 40 mg par jour »** : en une ou plusieurs prises ? Le texte est gardé. Le médecin peut écrire « une fois par jour ».
- Une quantité sans unité dans une série de prises doit être précisée avant validation. Les séquences incomplètes sont à relire.
- **« 3 fois par jour, matin et soir »** : contradictoire, gardé en texte.
- **Dose, rythme ou voie absents** : aucun élément FHIR créé.
- **Durée absente** : le médecin doit la compléter avant de valider.

## Unités

- mg, g, µg, mL, UI et MUI : codes UCUM (`mg`, `g`, `ug`, `mL`, `[iU]`, `M[iU]`), vérifiés sur `tx.fhir.org`.
- Comprimé, gélule, sachet, ampoule, bouffée, goutte, patch, suppositoire : ce ne sont pas des unités UCUM. La maquette utilise les codes SNOMED CT d'unité de présentation, vérifiés aussi.
- « Unité », « flacon » et « cuillère » restent sans code, car ils sont ambigus.

## Statut

Toutes les prescriptions gardent `status: draft` et `intent: order` jusqu'à la décision du client. Un test le vérifie.

## Contrôles

- **HDR 1.0.0**, trois médicaments dans une phrase, avec Qwen, `$populate` et `$extract` : 0 erreur, 2 avertissements déjà connus (`AMB`). Lettre déposée et relue à l'identique sur un HAPI temporaire.
- **Anciens scores conservés** : prescriptions à 100 % sur les 30 comptes rendus annotés. Ces textes ont servi au développement ; ce n'est pas une estimation sur des textes nouveaux.
- **Lignes réelles PARHAF** (hors gynécologie), tirées au hasard, nom du médicament fourni par le test :
  - trois tirages de 60 lignes ont servi à corriger les règles ;
  - le quatrième, jamais vu : aucune dose par prise ni fréquence fausse sur 60 lignes. 17 lignes avaient un élément laissé en texte, surtout « X mg par jour ». Deux textes étaient coupés (« si EN > 3 », « 10-8-8 UI »), corrigés depuis.

  Cette lecture a été faite par l'équipe de développement, pas par un médecin.

## Relecture des prises et paliers

Les exemples sont fictifs et servent aux tests informatiques.

- **Prises différentes dans la journée.** Saisir dans Rythme « 1 comprimé le matin et 2 comprimés le soir ». Laisser Quantité par prise vide. Deux instructions de même séquence portent chacune leur quantité et leur moment. Le matin, le midi et le soir sont reconnus.
- **Paliers successifs.** Les champs habituels décrivent le premier palier. Le champ Paliers suivants accepte une ou plusieurs lignes au format `dose | quantité | rythme | durée`, séparées par un point-virgule. Exemple de deuxième palier fictif pour Bravo, `20 mg | 1 cp | par jour | 3 jours`. La séquence augmente à chaque palier. Chaque durée est obligatoire. Quand le dosage du produit change, il reste indiqué dans le texte de chaque étape. Le code associé au médicament doit rester pertinent pour toutes les étapes.
- **Date de fin.** Relire la date proposée et confirmer le début. Compléter l'année si elle manque. La maquette compte le premier et le dernier jour, vérifie la cohérence avec la durée saisie et crée un `boundsPeriod` dans le document. Le questionnaire SDC transporte une durée en jours. Une fin non incluse ou un changement de voie impose une relecture manuelle.
- **Voies.** La maquette code les voies explicites reconnues dans [le référentiel des voies SNOMED CT](https://hl7.org/fhir/STU3/valueset-route-codes.html). Les formulations non reconnues restent en texte. Voir aussi la [définition de Dosage en FHIR R4](https://hl7.org/fhir/R4/dosage-definitions.html).

## Contrôles et limites

Le worker vérifie les citations et les valeurs proposées à partir de la transcription. Une citation introuvable bloque l'import. Un passage historique, familial, négatif ou incertain détecté est conservé pour relecture. Le contrôle de présence des mots ne prouve pas leur interprétation clinique.

Les alertes de doublon et d'allergie comparent notamment paracétamol, acétaminophène, Doliprane et Efferalgan. Le lexique est limité. Il ne couvre ni les interactions, ni les allergies croisées, ni la composition de toutes les spécialités. Les noms originaux restent inchangés. Les listes affirmatives simples comme « pénicilline et latex » produisent deux ressources textuelles après validation. Séparer manuellement les formulations mixtes et vérifier le statut de chaque allergie.

Les paliers automatiques nécessitent des consignes complètes séparées par « puis », un seul produit et une voie commune. Vérifier les changements incomplets dans le passage à relire. Le SDC extrait le produit et la durée du premier palier. La maquette assemble les instructions relues. Les contrôles techniques ne constituent pas une validation médicale.

## Vérifier

```powershell
docker compose -f infra/compose.yaml restart terminologie   # une fois après la mise à jour
python -B -X utf8 -m unittest discover -s tests -p "test_*.py"
node tests/test_fhir_allergies.mjs
node tests/test_posologie_fhir.mjs
node tests/test_posologie_fhir.mjs --qwen --hdr
```
