Destinataires : Luc Chatty (Fyrstain, commanditaire), Mme Imen Meghdiche (ISIS, tutrice académique) et Renaud Schiappa (Centre Antoine Lacassagne, référent métier).

Ce document fixe ce que l’équipe va faire, pour qui, comment et dans quel délai. Il s’appuie sur le sujet et sur les réunions des 14 octobre, 13 novembre, 25 novembre, 3 décembre et 10 décembre 2026. Cette version 5 intègre la réunion du 10 décembre (démonstration du POC, codage, contrôle européen, corpus PARTAGES, livrables en anglais) et l’état du prototype au 17 décembre. Les objectifs et le périmètre de la version 4 sont conservés. Les points marqués *[à confirmer]* seront validés avec le commanditaire lors du prochain point d’étape, ou avec la tutrice pour ce qui concerne le cadre ISIS.

Cette note ne remplace pas les spécifications (briques, workflow fonctionnel et technique, concept et standard à chaque étape), qui font l’objet d’un document technique distinct (voir la section 5). La note précise le contour du projet, ses objectifs, ses cibles et ses contraintes. Elle peut aussi tenir lieu de plan de projet demandé par le module *[à confirmer]* ; une version courte de 5 pages maximum sera produite si la tutrice le souhaite.

# 1 Fiche d’identité du projet

- Intitulé : structuration assistée des données cliniques, de la voix ou du document au FHIR validé par le praticien.
- Commanditaire (maître d’ouvrage) : Luc Chatty, Fyrstain, qui apporte un appui technologique (FHIR SDC, entrepôt FHIR, intégration, restitution).
- Tutrice académique : Mme Imen Meghdiche, ISIS.
- Partenaires : le Centre Antoine Lacassagne (Unicancer, Nice), terrain clinique, représenté par Renaud Schiappa, qui a transmis les modèles de lettre et les critères de l’indicateur HAS ; industriel et éditeur EMS Health cité par le sujet (rôle à préciser *[à confirmer]*).
- Équipe : Antonio Fauci (chef de projet), Yasmine Belarbi (référente fonctionnelle), Ghofrane Bouallegue (référente technique).
- Charge : environ 140 h par personne au planning de l’école, soit environ 420 h au total, hors travail personnel.
- Démarrage : réunion de cadrage le 14 octobre 2026 ; points avec le commanditaire les 13 novembre, 25 novembre, 3 décembre et 10 décembre 2026. Prochain point : 18 décembre 2026.
- Fin du projet : 17 janvier 2027 (date indiquée le 3 décembre) ; date de soutenance à fixer *[à confirmer]*.
- Évaluation : l’évaluation ISIS comporte une partie individuelle et une partie collective, la grille est à confirmer avec la tutrice. Le commanditaire attend par ailleurs que la conduite de projet compte au même titre que le résultat technique.

# 2 Contexte et enjeux

Une grande partie de l’information clinique est encore produite en texte libre, en dictée ou en document scanné. La structurer après coup coûte cher, et imposer une saisie structurée aux médecins leur prendrait beaucoup plus de temps. Or une obligation de comptes rendus structurés arrive : le règlement européen sur l’espace européen des données de santé (EHDS) est entré en vigueur le 26 mars 2025 ; il prévoit l’échange au format européen du résumé patient et des prescriptions électroniques à partir de 2029, puis des comptes rendus de sortie, des résultats de laboratoire et de l’imagerie à partir de 2031 (source : Commission européenne).

Le projet doit montrer qu’on peut s’insérer dans le travail du médecin : l’automatisation prépare la donnée, le médecin la vérifie et la valide. Cette validation est obligatoire. Selon le commanditaire, une IA qui structurerait seule la donnée deviendrait un dispositif médical, avec la responsabilité portée par le fabricant. La qualification réglementaire réelle dépend de la destination déclarée du logiciel (voir l’état de l’art, section 2.3). Dans tous les cas, le questionnaire FHIR SDC sert d’étape intermédiaire contrôlée par le praticien, et chaque champ doit être validé avant que le compte rendu soit finalisé.

Le commanditaire vise le compte rendu de sortie au format européen (HL7 Europe Hospital Discharge Report, HDR), produit sous la forme d’un document FHIR : un *Bundle* de type `document`. Le compte rendu reste un document unique ; le projet ne reconstitue pas un dossier patient structuré.

Le sujet a déjà été confié l’an dernier à une équipe de l’Université de Lisbonne, qui a travaillé en cycle en V sur la partie IA et n’a jamais dépassé cette étape. Ses travaux ont été perdus. Le commanditaire attend donc une chaîne complète, menée en parallèle et par itérations.

# 3 Objectifs

## 3.1 Problématique

Comment intégrer la transcription vocale, l’extraction d’informations cliniques et les standards FHIR SDC afin de produire un compte rendu structuré, vérifiable et validé par un praticien ?

## 3.2 Objectif technique

Réaliser un POC de bout en bout :

dictée vocale (ou texte) → transcription → brouillon de compte rendu produit par un LLM → questionnaire FHIR SDC prérempli (`$populate`) → validation par le praticien → Bundle FHIR de type `document`, contrôlé sur le guide HL7 Europe HDR et enregistré dans le serveur FHIR

Toutes les étapes doivent exister à la fin du projet, même avec des niveaux de maturité différents.

Exemple de recette : le médecin dicte deux prescriptions, la durée de la première (deux jours) mais pas celle de la seconde. Le système laisse la seconde durée à compléter, le médecin saisit « 3 jours », et le document final porte 2 jours sur la première prescription et 3 jours sur la seconde. Une allergie seulement possible garde son statut non confirmé.

**État au 17 décembre.** Ce parcours fonctionne de bout en bout sur des cas fictifs. Le dernier contrôle européen donne 0 erreur et 3 avertissements. La lettre déposée est relue à l’identique dans HAPI. Deux points restent ouverts : seules les prescriptions passent par le questionnaire SDC, et l’audio n’est pas enregistré dans le serveur.

## 3.3 Objectif de conduite de projet

Montrer une démarche d’ingénierie en e-santé complète : recueil du besoin, état de l’art, spécifications, organisation à trois, communication avec le commanditaire, suivi des risques et traçabilité des choix. Le commanditaire souhaite que ce travail soit évalué au même titre que le POC, et il doit pouvoir nourrir un poster ou un article.

# 4 Périmètre

## 4.1 Dans le périmètre

- Scénario principal : compte rendu de sortie dicté à la voix, préféré par le commanditaire pour l’effet démonstratif. Une saisie de texte permet de tester la chaîne en parallèle.
- Une entrée vocale sur fichier audio dès l’itération 0, avec une qualité de transcription moyenne acceptée au départ, puis améliorée aux itérations suivantes.
- Un questionnaire FHIR SDC limité à un petit nombre de champs utiles (de l’ordre de 5 à 15), aligné sur le compte rendu de sortie européen (HDR), défini avec un médecin si possible.
- Une interface de validation, qui est l’affichage du questionnaire SDC, lisible d’un coup d’œil (une carte résumé par section, le détail ne se déplie qu’en cas de désaccord), distinguant les champs proposés, incertains et absents, avec l’extrait du texte source pour chaque valeur. Chaque champ doit être traité avant la validation finale.
- La traçabilité de la donnée : détectée, proposée, corrigée, validée.
- La régénération du compte rendu à partir des réponses validées, sous la forme d’un Bundle FHIR de type `document` (`Composition`, `Patient`, `Encounter`, `AllergyIntolerance`, `MedicationRequest`, `Provenance`), conservé comme un seul document sur un serveur FHIR.
- Le stockage du fichier audio et de sa transcription dans le serveur FHIR, sous forme de `DocumentReference`.
- L’accès à un serveur de terminologie pour coder les allergies (et, si le temps le permet, les médicaments).
- Un public visé élargi : les praticiens, mais aussi les professionnels qui les assistent (assistants de recherche clinique, service qualité), à confirmer avec le commanditaire *[à confirmer]*.
- Une vue de restitution : le compte rendu de sortie validé.
- Un jeu de cas de test fictifs et une évaluation simple : précision du préremplissage, nombre de corrections, données manquantes.

| Élément du périmètre | État au 17 décembre 2026 |
|---|---|
| Entrée vocale et saisie de texte | Fait (Whisper `small`, micro, fichier ou texte) |
| Questionnaire SDC de 5 à 15 champs | Partiel : produit, durée et champs techniques de chaque prescription. Les autres rubriques sont relues dans la maquette |
| Interface de validation avec phrase source | Fait. À essayer avec des utilisateurs |
| Traçabilité proposée, corrigée, validée | Fait, dans la `QuestionnaireResponse` et la `Provenance` |
| Bundle `document` conservé sur le serveur FHIR | Fait |
| Audio et transcription en `DocumentReference` | Non fait |
| Codage par un serveur de terminologie | Fait en SNOMED CT : diagnostic, acte, allergie, médicament |
| Cas de test et évaluation | Fait par l’équipe. Temps de relecture et voix réelles non mesurés |
| Public élargi (assistants de recherche clinique, service qualité) | À confirmer |

## 4.2 Hors périmètre

- Remplacer le médecin ou prendre une décision médicale.
- Entraîner un modèle d’IA spécifique : on utilise des briques existantes.
- Traiter de vraies données patient : le POC travaille uniquement sur des cas fictifs ou anonymisés.
- Viser la conformité complète aux guides FR Core ou HL7 Europe (le guide HDR sert de cible et de référence), ou le marquage dispositif médical.
- Intégrer le POC dans un système d’information hospitalier : il fonctionne en local, avec une petite interface et un petit LLM.
- Une base de données applicative, des sessions ou une authentification : le serveur FHIR est l’unique entrepôt (décision du 3 décembre).
- Constituer un dossier patient structuré : la restitution est le compte rendu lui-même.

## 4.3 Extensions si le planning le permet

- Un second scénario : résultat de laboratoire scanné, traité par OCR.
- Un codage en CIM-10. Le codage SNOMED CT des médicaments et des diagnostics, prévu comme extension, est réalisé.
- La transcription en temps réel.

## 4.4 Hypothèses de travail

- Pas de contrainte d’hébergement de données de santé pour le POC (confirmé par le commanditaire) : des services existants, y compris cloud, sont utilisables sur des données fictives.
- Le serveur FHIR est la brique HAPI FHIR fournie par le commanditaire (dépôt `hl7-eu/hapi-fhir-jpaserver-starter`, profil `qe`), qui apporte les opérations `$populate` et `$extract` ; l’équipe la déploie en Docker. Le prototype utilise la configuration `qe` avec l’image publique HAPI 9.0.0. Le préremplissage par expressions et l’extraction par définition ont été testés avec succès.
- L’architecture est limitée à quatre briques : le navigateur, un worker Python pour la transcription et l’extraction, le moteur de questionnaires et le serveur HAPI FHIR. Ces deux derniers partagent une seule installation. Un relais local vers le serveur de terminologie s’y ajoute. Le serveur d’application FastAPI, la base PostgreSQL applicative et l’authentification sont retirés (réunion du 3 décembre).
- Le modèle d’extraction est Qwen2.5 7B, préentraîné et exécuté en local avec Ollama. Le 10 décembre, le commanditaire a confirmé qu’aucun modèle ne doit être entraîné. Le modèle reste remplaçable.

# 5 Livrables et jalons

- Note de cadrage (ce document), version 5 : 17 décembre 2026.
- État de l’art (réglementation, principes de FHIR et FHIR SDC, compte rendu européen, techniques, travaux de recherche), analyse de l’existant (solutions et outils comparables, brique du commanditaire) et document technique (workflow fonctionnel et technique, schémas FHIR et SDC, concept et standard à chaque étape, lien avec la maquette) : trois documents distincts, mis à jour le 17 décembre 2026 (version 7). Le document technique décrit `$populate` et `$extract`, comme demandé le 10 décembre.
- Spécifications et architecture : briques, cycle de vie de la donnée, rôle de chaque standard, écrans et ressources FHIR associées (document technique).
- Maquette de l’interface (dictée, validation, compte rendu final, évaluation), alignée sur le workflow du commanditaire, avec un parcours interactif.
- Dépôt de code (GitHub, accès restreint) : parcours complet, contrôles automatiques, tests et résultats d’évaluation.
- POC, de la voix au FHIR puis à la restitution : première version présentée le 10 décembre, version complétée au 17 décembre, version finale avant le 17 janvier 2027.
- Jeu de tests et évaluation : réalisés en décembre sur des comptes rendus fictifs PARHAF et sur 60 dictées pièges. À compléter début janvier par des voix humaines et des relecteurs.
- Poster A2 : mis à jour le 17 décembre 2026.
- Deux courtes présentations PowerPoint en anglais, demandées le 10 décembre pour la communauté hospitalière : l’usage de l’IA pour structurer la donnée, puis SDC, le format européen et la conception de l’application. Les textes sont prêts ; la mise en page, les photos et les contacts de l’équipe restent à faire.
- Documentation de projet : comptes rendus de réunion, planning, suivi des risques, spécifications et tests documentés, base de données de tests pour la non-régression, dépôt Git. En continu.
- Comptes rendus d’activité individuels, avec le nombre d’heures passées, envoyés à la tutrice pour validation : deux par mois.
- Rapport final de 35 pages maximum, parties individuelles et annexes comprises. Le plan détaillé et la pagination sont validés au préalable par la tutrice. Remise huit jours avant la soutenance.
- Soutenance : 20 minutes d’exposé, plus 5 minutes éventuelles de démonstration, puis questions à toute l’équipe. À fixer après le 17 janvier 2027 *[à confirmer]*.
- Bonus : un POC présentable à l’université d’été de la e-santé à Castres, date *[à confirmer]*.

À la deuxième réunion, le commanditaire a préféré des spécifications et une architecture à un cahier des charges classique, à présenter au point d’étape suivant. L’équipe suit cette demande.

# 6 Parties prenantes

- Luc Chatty (Fyrstain), commanditaire et maître d’ouvrage. Il attend un POC de bout en bout et une conduite de projet rigoureuse. Contact par mail de préférence, via le chef de projet.
- Mme Imen Meghdiche (ISIS), tutrice académique. Elle accompagne l’avancement, conseille l’équipe sur ses choix et garantit les objectifs pédagogiques. Elle doit être avertie de toute difficulté qui les mettrait en cause. Contact par mail, comptes rendus d’activité et rendez-vous de suivi.
- Renaud Schiappa (Centre Antoine Lacassagne), référent métier. Il a transmis les modèles de lettre et les critères de l’indicateur HAS, et son équipe a construit un outil interne de contrôle de ces critères. Il est disponible pour les points d’étape.
- Les utilisateurs finaux : les médecins, qui veulent gagner du temps, ne pas ressaisir et garder le contrôle, mais aussi les professionnels qui les assistent (assistants de recherche clinique, service qualité). Le temps de validation est de quelques minutes par document. L’équipe n’accède aux médecins qu’indirectement.
- Fyrstain, appui technologique, qui souhaite tester l’intérêt de SDC comme mécanisme intermédiaire. Il fournit la brique HAPI FHIR avec le moteur de questionnaires.
- EMS Health, industriel et éditeur. Son rôle est à préciser *[à confirmer]* et l’équipe ne l’a pas rencontré.
- Le jury ISIS, qui évalue le rapport et la soutenance. La soutenance est publique, sauf avis contraire du commanditaire. Contact via la tutrice.
- Les acteurs européens intéressés par les résultats, de façon indirecte, via le commanditaire.

# 7 Organisation et gouvernance

## 7.1 Rôles

Chaque référent est responsable de son sujet, sans travailler seul dessus : tout le monde contribue à l’analyse, au développement, aux tests et à la rédaction des documents finaux.

- Antonio Fauci, chef de projet et interlocuteur du commanditaire : fiche de cadrage, planning, organisation des réunions, suivi de l’avancement et des risques, estimation des charges, répartition des tâches, centralisation des questions, communication avec Fyrstain, comptes rendus.
- Yasmine Belarbi, référente fonctionnelle : utilisateurs finaux, questions aux médecins, workflow médical actuel, scénario prioritaire, informations à extraire et obligatoires, spécifications fonctionnelles, règles de validation, ergonomie du formulaire.
- Ghofrane Bouallegue, référente technique : architecture, transcription vocale, OCR, modèle de données intermédiaire, Questionnaire et QuestionnaireResponse FHIR, logique SDC, serveur FHIR, tests techniques, Git et Docker.

## 7.2 Communication

- Les échanges avec Fyrstain passent par le chef de projet, pour éviter de multiplier les interlocuteurs. Le mail est le canal préféré du commanditaire ; un groupe de messagerie (WhatsApp) est prévu pour les échanges rapides.
- Points d’étape avec le commanditaire : tous les quinze jours, le vendredi matin. Le chef de projet envoie l’invitation ; sans réponse après deux jours, il relance par SMS.
- La tutrice reçoit la note de cadrage, les comptes rendus d’activité individuels et l’information sur les difficultés éventuelles.
- Point interne d’équipe chaque semaine.
- Chaque réunion fait l’objet d’un enregistrement (avec accord), d’une transcription et d’un compte rendu.

## 7.3 Outils

Google Docs pour la rédaction collaborative, GitHub (dépôt partagé à créer par le chef de projet) pour le code et les versions, Docker pour le déploiement local, Notion pour le suivi des tâches et du planning.

# 8 Démarche et planning

## 8.1 Démarche

Le commanditaire a rappelé trois phases : qu’est-ce qu’on veut faire, comment on le fait, puis on le fait. Pour ne pas reproduire le blocage de l’équipe précédente, l’équipe les mène en parallèle sur deux axes :

- l’axe besoin : workflow fonctionnel, maquette, spécifications, puis retours des médecins quand le commanditaire pourra les organiser ;
- l’axe technique : prise en main dès maintenant des briques nécessaires quel que soit le besoin (transcription, extraction, SDC, serveur FHIR), puis construction d’une chaîne minimale qu’on enrichit à chaque itération.

Le cycle de vie retenu, itératif et avec des points réguliers avec le commanditaire, fera l’objet d’une analyse critique (avantages et inconvénients) en fin de projet, comme le demande le module.

## 8.2 Phases et jalons

Le projet se termine le 17 janvier 2027. Le planning est serré et traverse la période de fin d’année : les phases d’étude et de réalisation se chevauchent, et la prise en main des briques a commencé dès octobre. Les dates ci-dessous sont une proposition, à ajuster au point d’étape *[à confirmer]*.

- Phase 0, cadrage (14 octobre à début novembre 2026) : réunion de cadrage, note de cadrage, état de l’art, répartition des rôles. Jalon atteint.
- Phase 1, étude (octobre à novembre 2026) : état de l’art, analyse de l’existant, maquette. Jalon atteint : documents réorganisés le 20 novembre.
- Phase 2, spécification (20 novembre au 3 décembre 2026) : workflow fonctionnel et technique, questionnaire SDC cible, lecture du guide HDR, architecture simplifiée. Jalon atteint : document technique du 3 décembre, après la réunion du même jour.
- Itération 0 (4 au 11 décembre 2026) : HAPI en Docker, questionnaire SDC, première transcription, extraction par un LLM local. Jalon atteint : démonstration au commanditaire le 10 décembre.
- Itération 1 (11 au 23 décembre 2026) : codage SNOMED CT, contrôle HDR, évaluation sur le corpus PARTAGES, prescriptions et suivi structurés, interface de relecture. Réalisée pour l’essentiel au 17 décembre. Restent la voix humaine, les présentations en anglais et les retours du point du 18 décembre.
- Pause de fin d’année (24 décembre au 3 janvier 2027), avec une charge réduite.
- Itération 2 (4 au 10 janvier 2027) : mesure avec des voix humaines, temps de relecture, comparaison aux critères de l’indicateur HAS, rubriques validées avec le référent métier, corrections. Jalon : évaluation du POC. Le compte rendu du 10 décembre prévoyait un point le 6 janvier, à maintenir ou non *[à confirmer]*.
- Clôture (11 au 17 janvier 2027) : rapport final, limites et améliorations, préparation de la soutenance. Jalon : rapport remis huit jours avant la soutenance *[à confirmer]*.
- Bonus, selon l’avancement et la date de l’événement : OCR de résultats de laboratoire et démonstration à l’université d’été de la e-santé.

## 8.3 Répartition indicative de la charge

Sur environ 420 h au total :

- cadrage, étude du besoin et état de l’art : 20 % ;
- spécifications : 15 % ;
- réalisation et intégration : 40 % ;
- tests et évaluation : 10 % ;
- pilotage, réunions, documentation et soutenance : 15 %.

# 9 Dimensions économique, sociale, juridique et environnementale

Le module demande de réfléchir à l’influence de ces dimensions sur les choix du projet. Premières pistes, à développer dans le rapport final :

- économique : gain de temps médical attendu face au coût des services utilisés (transcription, LLM), coûts à estimer à partir des tests ;
- sociale : acceptation par les praticiens, charge réelle de validation, risque de validation sans relecture (biais d’automatisation) ;
- juridique : règlement EHDS, RGPD (cas fictifs uniquement dans le POC), qualification éventuelle en dispositif médical selon la destination déclarée, règlement européen sur l’IA ;
- environnementale : coût énergétique des modèles, préférence pour des modèles légers et pour l’exécution locale quand la qualité le permet.

# 10 Confidentialité

- Le POC ne traite que des cas fictifs ou anonymisés : aucune donnée patient réelle.
- Les réunions ne sont enregistrées qu’avec l’accord des participants.
- Les documents et outils fournis par Fyrstain ne sont pas diffusés hors de l’équipe, de la tutrice et du jury sans accord du commanditaire *[à confirmer]*.
- Le dépôt Git est partagé en accès restreint *[à confirmer]*.
- Toute publication (poster, article) est soumise à l’accord du commanditaire *[à confirmer]*.

# 11 Principaux risques

- Rester bloqué sur l’IA comme l’équipe précédente (probabilité moyenne, impact élevé). Mesure : une chaîne complète dès l’itération 0. Risque écarté : la chaîne va jusqu’au document enregistré.
- Accès aux médecins indirect et limité, et temps de validation très court en pratique (probabilité élevée, impact élevé). Mesure : cas fictifs rédigés par l’équipe, interface lisible d’un coup d’œil, retours du référent métier à chaque point d’étape.
- Valeurs inventées par l’IA (hallucination) ou négations mal comprises (probabilité élevée, impact élevé). Mesure : extrait source obligatoire, champ vide si rien n’est trouvé, validation humaine. Constat : aucun médicament inventé sur 60 dictées pièges, mais 17 points sur 111 sont faux ou oubliés sans avertissement.
- Validation sans relecture par le médecin, ou biais d’automatisation (probabilité moyenne, impact élevé). Mesure : champs incertains mis en évidence, extrait source visible, suivi du taux de correction.
- Qualité de transcription sur le vocabulaire médical français (probabilité moyenne, impact moyen). Mesure : correction par le médecin avant l’extraction. Constat : 5 noms de médicaments sur 12 mal écrits avec une voix de synthèse claire, 9 sur 12 avec du bruit. Ce risque passe à une probabilité et un impact élevés.
- Complexité de FHIR SDC pour le préremplissage et l’extraction (probabilité moyenne, impact moyen). Mesure : démarrer avec peu de champs. Risque maîtrisé pour les prescriptions ; le passage aux autres rubriques reste à décider.
- Brique HAPI du commanditaire ne couvrant pas tout (variantes de `$populate` ou `$extract` absentes, `$populate` impossible sur un brouillon non enregistré, assemblage du document) (probabilité moyenne, impact moyen). Constat : `$populate` accepte un brouillon non enregistré, `$extract` renvoie les prescriptions, et l’application assemble le Bundle. Risque levé pour ce périmètre.
- Écart avec le guide HDR (probabilité faible, impact moyen). Le contrôle est exécuté avant chaque dépôt et bloque en cas d’erreur. Il donne 0 erreur, et 3 ou 4 avertissements selon la lettre. Cela ne vaut pas conformité complète à l’EHDS. Mesure : choisir avec le commanditaire la classe de séjour (`AMB` ou `SS`).
- Accès à un serveur de terminologie (SNOMED CT demande une licence ; serveur de l’ANS à confirmer) (probabilité moyenne, impact moyen). Constat : le serveur public de HL7 convient au POC, sans garantie de disponibilité. Les codes déjà vérifiés sont gardés sur le poste. Mesure : choisir avec le commanditaire le serveur d’un futur déploiement.
- Absence de connaissance médicale dans les alertes (probabilité élevée, impact élevé). Le prototype ne relie pas l’amoxicilline à une allergie à la pénicilline et ne signale pas une dose anormale. Mesure : l’annoncer clairement, garder la validation médicale obligatoire.
- Dispersion de l’équipe (travaux parallèles, documents divergents) (probabilité moyenne, impact moyen). Mesure : un seul document de référence par sujet, un dépôt partagé, un point d’équipe chaque semaine.
- Disponibilité limitée du commanditaire (probabilité moyenne, impact moyen). Mesure : mails groupés et préparés, comptes rendus systématiques.
- Charge mal répartie entre les trois membres (probabilité faible, impact moyen). Mesure : suivi hebdomadaire des tâches par le chef de projet, comptes rendus d’activité individuels.

# 12 Critères de réussite

- À partir d’une dictée ou d’un texte non structuré, le système propose une structuration lisible.
- Le médecin peut valider ou corriger rapidement, et on voit ce qui a été automatisé et ce qui a été validé.
- Le compte rendu produit est un Bundle FHIR de type `document`, valide, stocké comme un seul document et consultable, avec chaque champ validé par le médecin.
- Les résultats sont mesurés sur un jeu de cas de test.
- La conduite de projet est documentée et traçable : planning, comptes rendus, risques, décisions.

# 13 Points à confirmer

## 13.1 Avec le commanditaire et le référent du Centre (point du 18 décembre 2026)

- classe du séjour pour une chirurgie ambulatoire : `SS` (séjour court, présent dans la liste européenne) ou `AMB` (usage actuel, signalé par un avertissement) ;
- statut des prescriptions dans la lettre : elles restent `draft` tant que le commanditaire n’a pas tranché ;
- étendue du questionnaire SDC : prescriptions seules, ou toutes les rubriques ;
- enregistrement de l’audio et de la transcription dans HAPI ;
- correspondance des rubriques des modèles A2 et B3 avec les sections HDR, et rattachement du modèle A2 à la sénologie ;
- public visé : praticien, assistant de recherche clinique, service qualité ;
- relecteurs disponibles pour mesurer le temps de relecture et relire les réponses attendues ;
- serveur de terminologie et licence SNOMED CT pour un futur déploiement ;
- réception de la charte graphique et des fichiers que l’équipe n’a pas pu ouvrir. En attendant, la maquette reprend les couleurs, les polices et le logo du site de Fyrstain ;
- date du point suivant, participation à l’université d’été de la e-santé, accord sur la confidentialité et les publications.

## 13.2 Avec la tutrice (Mme Meghdiche)

- la note de cadrage peut-elle tenir lieu de plan de projet (5 pages maximum) ou faut-il une version courte ;
- grille d’évaluation ISIS (parties individuelle et collective) ;
- date de soutenance, plan détaillé du rapport final et pagination à faire valider.
