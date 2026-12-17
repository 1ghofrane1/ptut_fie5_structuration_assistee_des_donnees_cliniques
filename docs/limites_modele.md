# Fonctionnement et limites du modèle

Mesures du 17 décembre 2026 sur le poste de développement (RTX 3050, 4 Go), avec Whisper `small` et `qwen2.5:7b`. Aucune donnée réelle de patient.

## Comment un résultat est obtenu

| Étape | Outil | Rôle |
|---|---|---|
| 1. Son → texte | Whisper `small` | Transcrit la dictée. Peut se tromper de mot sans le savoir |
| 2. Découpage | Code Python | Sépare les phrases, ou lit les titres si le texte en a |
| 3. Phrases évidentes | Règles du code | « Je prescris… », « allergique à… », « annulé » : rangées ou mises à relire sans Qwen |
| 4. Autres phrases | Qwen 2.5 7B | Choisit une rubrique et nomme les médicaments |
| 5. Dose, rythme, durée | Règles du code | Relues mot pour mot. Non dictées, elles restent vides |
| 6. Contrôle | Code Python | Une proposition sans passage dans la dictée est refusée |
| 7. Relecture | Médecin | Corrige et valide. Rien n'est définitif avant |

Qwen n'a pas été entraîné pour ce projet : il suit des consignes écrites. Il tourne en local, réglé sans hasard (température 0), mais deux passages peuvent quand même différer. Il ne donne pas de score de confiance. Le contrôle de l'étape 6 vérifie que les mots ont été dictés, pas qu'ils sont médicalement justes.

## Ce qui marche

- **Comptes rendus avec titres**, 8 textes de contrôle : prescriptions 100 %, allergies 8 sur 8. Le score des prescriptions n'est plus indépendant, car une règle a été corrigée avec ces textes.
- **Dictées pièges**, 60 textes : 92 points corrects sur 111, dont 34 sur 35 pour les prescriptions bien dictées.
- **Aucun médicament inventé** sur ces 60 dictées.
- **Résultat presque stable** : trois dictées longues lues trois fois donnent la même réponse, y compris avec les phrases dans l'autre sens. Sur 60 dictées pièges relancées, une seule a changé (voir limite 7).

## Les limites

Un point est « silencieux » quand la réponse est fausse et que rien ne prévient le médecin.

| Thème | Correct | Signalé | Silencieux |
|---|---:|---:|---:|
| Prescriptions | 34 | 0 | 1 |
| Médicament cité mais non prescrit | 9 | 1 | 2 |
| Allergies | 8 | 0 | 1 |
| Contradictions | 2 | 0 | 4 |
| Fautes de transcription | 1 | 0 | 4 |
| Style oral | 15 | 1 | 1 |
| Classement hors sénologie | 12 | 0 | 4 |
| Suivi | 6 | 0 | 0 |
| Rien à extraire | 5 | 0 | 0 |
| **Total** | **92** | **2** | **17** |

Ces dictées ont été écrites pour mettre le modèle en difficulté. 17 sur 111 n'est donc pas son taux d'erreur habituel.

### 1. Les noms de médicaments mal transcrits (le plus grave)

Huit phrases lues par une voix de synthèse, contenant 12 noms de médicaments :

| Son | Noms mal écrits |
|---|---:|
| Voix claire | 5 sur 12 |
| Avec du bruit | 9 sur 12 |

- « ibuprofène » devient « libuprofen », « Kardégic » devient « cardégique ».
- **« 1 gramme trois fois par jour » est devenu « 1,3g par jour »**, sur la voix claire.
- Le worker recopie ces erreurs sans avertir.
- L'alerte d'allergie disparaît : « allergique à l'ibuprofène » puis « je prescris de libuprofen » ne déclenche rien.

Une vraie voix peut donner un résultat meilleur ou moins bon.

### 2. Aucune connaissance médicale dans les alertes

| Dictée | Alerte |
|---|---|
| Allergie à l'ibuprofène, ibuprofène prescrit | Oui |
| Côté gauche puis côté droit | Oui |
| Allergie à la pénicilline, amoxicilline prescrite | **Non** |
| Allergie à l'aspirine, Kardégic prescrit | **Non** |
| Paracétamol 10 g quatre fois par jour | **Non** |
| Warfarine et kétoprofène | **Non** |

### 3. Des phrases mal comprises

| Dictée | Réponse fausse |
|---|---|
| « L'allergie à la pénicilline a été écartée » | Allergie confirmée |
| « On avait pensé à du tramadol, finalement non » | Traitement habituel |
| « Elle a terminé son traitement par rivaroxaban » | Traitement habituel |
| « Elle rentre avec de l'énoxaparine 4000 UI… » | Traitement habituel, pas une prescription |
| « Dans une semaine, euh non, dans dix jours » | Consultation dans une semaine |

### 4. Pas de rubrique pour les antécédents

L'hypertension, le diabète et le tabac vont dans la synthèse. Une appendicite de l'enfance va dans le motif. Les consignes ont été écrites pour la sénologie.

### 5. Une régression, corrigée le 17 décembre

Une opération déjà faite était rangée dans « Planification des soins » quand elle était écrite « Chirurgie programmée le 08/11/2025 ». Le score du jeu de contrôle (F1) était tombé de 98,2 % à 94,7 %. Après correction, il revient à 98,2 %.

« Programmée » est maintenant lu comme « non urgente » si le texte montre que l'opération est faite (« réalisée », ou « sous anesthésie… sans complication »), ou si aucune date ne l'annonce. Sinon, l'acte reste à venir.

### 6. Le temps

| Dictée | Temps | Appels à Qwen |
|---|---:|---:|
| Sénologie, 9 phrases | 8 s | 2 |
| Cardiologie ou orthopédie | 34 à 38 s | 6 à 9 |
| Pneumologie, 20 phrases | environ 90 s | non compté |

Les règles connaissent la sénologie. Ailleurs, Qwen est appelé phrase par phrase. Whisper ajoute environ 4 s par phrase courte.

### 7. Une dictée sans ponctuation peut perdre une information

La même dictée, sans point ni virgule, a donné deux réponses différentes. La première contient « elle est allergique au latex ». Dans la seconde, cette allergie a disparu, et cinq relances de suite l'ont aussi perdue. Qwen a découpé la phrase et n'a pas tout rendu ; le worker ne vérifie pas ce qui manque. L'écran affiche « Allergies non renseignées », sans dire que le mot a été dicté.

Le premier passage est celui du tableau ci-dessus. Au second, le total est de 91 corrects, 3 signalés et 17 silencieux.

## Ce que ces tests ne montrent pas

- Les réponses attendues n'ont pas été relues par un médecin. Deux ont été précisées après lecture des résultats, car la première notation ne voyait pas l'erreur.
- Aucune voix humaine, aucun accent et aucun vrai cabinet n'ont été testés.
- Huit textes de contrôle restent un petit échantillon.

## Refaire les tests

```powershell
python -B -X utf8 tests/qwen_direct/sonder_limites.py --nom essai
python -B -X utf8 tests/qwen_direct/evaluer_worker.py --nom essai --jeu controle
python -B -X utf8 tests/qwen_direct/rapport_worker.py --nom essai --jeu controle
```

Ollama doit être lancé. Choisir un nouveau `--nom` à chaque fois. Toutes les réponses du 17 décembre : `tests/resultats_worker/limites_sondage.json`.
