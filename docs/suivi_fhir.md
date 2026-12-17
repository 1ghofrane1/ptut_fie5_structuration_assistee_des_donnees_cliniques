# Suivi après la sortie, côté et dates

Le code est dans [`worker/suivi.py`](../worker/suivi.py) (règles, sans appel à Qwen) et dans le bloc « Suivi après la sortie » de la [maquette](../web/Maquette_Fyrstain_V6.html).

Le worker cite la phrase et lit le délai. La maquette calcule la date à partir du séjour saisi. Le médecin relit, corrige et valide. La phrase dictée reste dans la lettre.

## Correspondance FHIR

| Phrase dictée | Ressource | Points importants |
| --- | --- | --- |
| « Le résultat anatomopathologique est en attente. » | `DiagnosticReport`, statut `registered` (`partial` si résultat provisoire) | Séparé de la `Procedure`. Placé dans la section des résultats. |
| « Une biopsie est prévue demain. » | `ServiceRequest` | L'examen n'est pas encore fait : ce n'est pas un résultat en attente. |
| « Une infirmière refera le pansement à domicile dans deux jours. » | `ServiceRequest` | Professionnel, domicile, date ou fréquence. |
| « Une consultation de sénologie est prévue dans dix jours. » | `ServiceRequest`, intention `plan` | Spécialité et date. Aucun créneau n'est réservé. |
| « Je recommande une consultation d'oncogénétique. » | `ServiceRequest`, intention `proposal` | Un conseil n'est pas un rendez-vous. |
| « Rendez-vous confirmé le 8 janvier à 14h30. » | `Appointment`, statut `booked` | FHIR impose une heure de fin. Sans elle, la lettre garde un `ServiceRequest` : l'heure n'est pas inventée. |
| « Cancer du sein gauche », « tumorectomie du sein gauche » | `bodySite` de `Condition` et de `Procedure` | Codes SNOMED CT du sein gauche, droit ou des deux seins. Ces deux ressources existent seulement si le médecin a choisi un code. |

Le guide HDR 1.0.0 n'accepte dans la planification des soins qu'un `CarePlan` ou un document. Les `ServiceRequest` et `Appointment` sont donc rattachés à un `CarePlan`.

## Dates

- **Entrée, sortie, rédaction** : saisies sur le premier écran. La date du jour est seulement proposée.
- **Génération** : horloge au moment de l'approbation (`Bundle.timestamp`, `Provenance.recorded`).
- « Demain », « ce matin » : comptés depuis la rédaction.
- « Dans trois jours » : si la rédaction et la sortie ont la même date, le calcul est direct. Sinon, la maquette propose les deux dates et bloque la validation jusqu'au choix du médecin.
- « À J10 », « après l'intervention » : comptés depuis la date de l'acte, demandée si elle manque.
- « Dans 8 à 10 jours », « la semaine prochaine » : aucune date calculée, le texte est conservé.
- Une date de suivi antérieure à la sortie, ou un acte hors du séjour, demande une confirmation.
- Une date corrigée par le médecin n'est plus recalculée.

Un séjour sur plusieurs jours est transmis comme hospitalisation (`IMP`), et non comme ambulatoire (`AMB`).

## Côté

Le worker propose gauche, droite ou bilatéral seulement si le mot est écrit. La validation est bloquée si le diagnostic et l'intervention diffèrent, si le texte corrigé ne correspond plus au côté, ou si le code SNOMED choisi indique l'autre côté. Le médecin peut confirmer deux côtés différents.

## Mesures

12 comptes rendus PARHAF jamais utilisés, tirés au sort. Réponses attendues écrites avant l'essai.

| Information | Premier essai | Après correction |
| --- | --- | --- |
| Côté opéré | 8 trouvés sur 8, aucun ajout | 8 sur 8 |
| Date de contrôle | 4 sur 4, aucun ajout | 4 sur 4 |
| Examens, soins, consultations | 10 sur 15, aucun ajout | 15 sur 15 |

Seule la colonne « Premier essai » est une estimation honnête. Le premier essai a aussi montré un délai mal lu (« 4 à 6 semaines » compris comme 6 semaines), corrigé depuis. Le contenu détaillé (délai, professionnel, statut) n'est pas noté par ces comptes.

Sur les 30 textes plus anciens, le côté opéré est toujours retrouvé, avec deux ajouts : un compte rendu où le côté figure seulement dans les actes (178), et un ancien cancer pris pour l'intervention du séjour (332).

## Limites

- Une intervention chirurgicale prévue plus tard reste dans le texte de la planification.
- Les spécialités sont transmises en texte, sans code.
- Les références n'ont pas été relues par un médecin.

## Vérifier

```powershell
python -B -X utf8 tests/test_suivi.py
node tests/test_suivi_fhir.mjs
node tests/test_suivi_fhir.mjs --hdr
python -B -X utf8 tests/qwen_direct/evaluer_suivi.py --nom mon_essai
```
