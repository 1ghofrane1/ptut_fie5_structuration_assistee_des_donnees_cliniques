# Avertissements du contrôle HDR 1.0.0

Mesures du 16 décembre 2026, HAPI FHIR 9.0.0, sur la lettre fictive `3c204d20-91b3-4149-9497-6d15c1955c6b`.

## Résultat

| | Composition | Bundle | Total |
|---|---:|---:|---:|
| Contrôle d'origine | 17 | 38 | **55** |
| Après correction de `xml:lang` seule | 16 | 30 | **46** |
| Avec la vérification des codes | 0 | 3 | **3** |

Zéro erreur dans les trois cas. Vérifié de nouveau le 17 décembre : 0 erreur et 3 avertissements sur la dernière lettre déposée, 4 quand un diagnostic est codé. Aucune information médicale ni aucun code de la lettre n'a été modifié. Le total varie d'une unité d'un contrôle à l'autre, car HAPI signale `AMB` une ou deux fois.

## Cause et solution par type

| Problème | Nombre | Cause | Solution |
|---|---:|---|---|
| Codes LOINC inconnus | 18 | HAPI ne contient pas LOINC | Vérification par un serveur terminologique |
| Rubriques `urn:example:centre-demo` inconnues | 14 | Codes propres à la démonstration, jamais déclarés | Liste déclarée dans `infra/terminologie/codes/rubriques.json` |
| `xml:lang` manquant | 8 | Oubli dans la génération du texte | Corrigé dans la maquette |
| Version SNOMED CT indisponible | 8 | HAPI ne contient pas SNOMED CT. La version du document (édition internationale, 1er juillet 2026) est la bonne | Vérification par un serveur terminologique |
| ValueSets IPS absents | 3 | Le guide IPS 2.0.1, dépendance de HDR, n'est pas chargé | Fournis par le serveur terminologique |
| ValueSets eHDSI absents | 2 | Non publiés sur ce serveur | **Reste ouvert** |
| Classe `AMB` | 2 | Absente de la liste HDR | **Décision à prendre** |

Les neuf codes LOINC et les quatre codes SNOMED CT de la lettre sont maintenant réellement vérifiés, et ils sont valides. Ce contrôle est aussi plus exigeant : un code inexistant, accepté auparavant avec un avertissement, devient une erreur et bloque le dépôt.

## Fonctionnement

```text
Maquette → HAPI (8090) → relais local → tx.fhir.org
                              ↓
                       réponses gardées sur disque
```

- **Ce qui sort du poste :** uniquement des codes, leur système, leur version et leur libellé. Sur 236 requêtes examinées, aucune ne contenait le nom, la date de naissance, l'IPP ou le texte de la lettre. Le relais refuse toute autre demande.
- **Sans Internet :** les codes déjà vérifiés restent vérifiés. Un code nouveau redonne un simple avertissement, sans bloquer le dépôt.
- **Durée :** environ 70 s au tout premier contrôle, 10 s après un redémarrage, puis 3 à 7 s.
- **Autre serveur :** la variable `TERMINOLOGIE_PUBLIQUE` remplace `https://tx.fhir.org`. Ce serveur public est un service de test, sans garantie de disponibilité : il ne convient pas à une mise en production.

## Mise en route

**Attention :** la base de HAPI est en mémoire. Arrêter son conteneur ou redémarrer le poste efface les lettres déposées. Télécharger avant celles à conserver. Si l'ancien conteneur `ptut-fhir` tourne encore, l'arrêter d'abord : il utilise le même port.

```powershell
docker compose -f infra/compose.yaml up -d
.\infra\lancer-maquette.ps1
```

Contrôler ensuite une lettre codée, sans dépôt :

```powershell
node tests/controler_avertissements_hdr.mjs
```

Le résultat attendu est « Aucun avertissement inexpliqué ». Lancer cette commande avec Internet avant une démonstration : elle remplit le cache.

Pour revenir au fonctionnement précédent :

```powershell
docker compose -f infra/compose.yaml down
docker start ptut-fhir
```

## Avertissements restants

### Classe de séjour `AMB`

Le profil HDR décrit un séjour hospitalier. Sa liste contient `IMP`, `ACUTE`, `NONAC`, `OBSENC` et `SS`, mais pas `AMB`. Le lien est « extensible » : un autre code est permis seulement si aucun code de la liste ne convient. C'est donc un avertissement, et non une erreur.

- `AMB` (*ambulatory*) : soins sans hébergement, la personne n'occupe en général pas de lit.
- `SS` (*short stay*) : admission pour une durée prévue, en général de moins de 24 heures.

`SS` semble mieux décrire une chirurgie ambulatoire avec admission et sortie le même jour. Ce choix change toutefois le sens du document. `AMB` est donc conservé jusqu'à la réponse de Fyrstain à cette question :

> Pour une chirurgie ambulatoire, la lettre HDR doit-elle utiliser `SS`, ou conserver `AMB` selon l'usage français ?

À noter : `AMB` est utilisé seulement si l'entrée et la sortie ont lieu le même jour. Un séjour avec nuit est transmis en `IMP`.

### ValueSets eHDSI

`eHDSIIllnessandDisorder` et `eHDSIAllergenNoDrug` appartiennent aux services européens MyHealth@EU. Ni le paquet HDR 1.0.0 ni `tx.fhir.org` ne les fournissent. Ces listes servent aux échanges transfrontaliers. Les ajouter demanderait la version officielle, à obtenir auprès de MyHealth@EU. Une liste recréée à la main ferait disparaître l'avertissement sans rien vérifier.

## Solution écartée

Charger dans HAPI un extrait de LOINC limité à nos codes semblait plus simple. Cet essai a produit une erreur bloquante : HAPI tente alors de calculer la liste des types de documents avec un filtre qu'il ne prend pas en charge (`HAPI-3004`, propriété `SCALE_TYP`).
