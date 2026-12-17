"""Suivi après la sortie, côté opéré et dates, sans modèle de langage.

Le worker cite le texte et lit les délais. Il ne calcule aucune date : « dans dix jours »
dépend de la date de la dictée, que seul le formulaire de séjour connaît.
"""
import re
from datetime import date

from regles import I, MOTS, NB, entier, simplifier

# --- 1. Dates et délais --------------------------------------------------------------

MOIS = ["janvier", "fevrier", "mars", "avril", "mai", "juin", "juillet", "aout",
        "septembre", "octobre", "novembre", "decembre"]
NOM_MOIS = r"(?:janvier|f[ée]vrier|mars|avril|mai|juin|juillet|ao[ûu]t|septembre|octobre|novembre|d[ée]cembre)"
UNITE = r"(?P<u>jours?|j|semaines?|sem|mois|ans?|heures?|h)\b"
NOMBRE = rf"(?P<n>\d+|{MOTS})"

DATE_CHIFFRES = re.compile(r"(?<![\d/])(?P<j>\d{1,2})/(?P<m>\d{1,2})(?:/(?P<a>\d{4}|\d{2}))?(?![\d/])")
DATE_LETTRES = re.compile(rf"\b(?P<j>1er|\d{{1,2}})\s+(?P<m>{NOM_MOIS})\b(?:\s+(?P<a>\d{{4}}))?", I)
HEURE = re.compile(r"\bà\s*(?P<h>[01]?\d|2[0-3])\s*(?:h(?:eures?)?|:)\s*(?P<min>[0-5]\d)?\b", I)
PROCHE = [(r"après[- ]demain", 2), (r"avant[- ]hier", -2), (r"demain", 1), (r"hier", -1),
          (r"aujourd['’]hui|ce (?:jour|matin|soir|midi)|cet après-midi", 0)]
VAGUE = re.compile(
    rf"\bdans\s+(?:une?\s+(?:dizaine|quinzaine|vingtaine)\s+de\s+jours|quelques\s+\w+|environ\s+{NB}\s+\w+)|"
    # « Sous 4 à 6 semaines » : aucune des deux bornes n'est la date.
    rf"\b(?:(?:dans|sous|d['’]ici|à)\s+)?{NB}\s*(?:à|ou|-)\s*{NB}\s*(?:jours?|semaines?|mois|ans?)\b|"
    r"\b(?:la\s+semaine|le\s+mois)\s+(?:prochaine?|suivante?)|"
    r"\b(?:lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche)(?:\s+prochain)?\b|"
    r"\bprochainement\b|\bd['’]ici\s+(?:là|peu)\b", I)
DEPUIS = (r"(?P<repere>\s*(?:après|suivant|de|à partir de|à compter de|depuis)\s+(?:la|le|l['’]|sa|son|cette)\s*"
          r"(?:sortie|retour à domicile|intervention|opération|acte|chirurgie)|\s*(?:en\s+)?post[- ]?op\w*)?")
DELAI = re.compile(rf"\b(?P<intro>dans(?:\s+les)?|d['’]ici|sous|à)\s+{NOMBRE}\s*{UNITE}{DEPUIS}", I)
JOUR_POSTOP = re.compile(r"\bJ\s?\+?\s?(?P<n>\d{1,3})\b")


def vide(texte, **valeurs):
    return {"texte": texte, "valeur": None, "unite": None, "date": None, "heure": None,
            "repere": None, "au_plus_tard": False, **valeurs}


def lire_dates(texte):
    """Dates écrites. Sans année, la date reste « --MM-JJ » : le formulaire la complète."""
    trouvees = []
    for motif in (DATE_CHIFFRES, DATE_LETTRES):
        for m in motif.finditer(texte):
            jour = int(re.match(r"\d+", m["j"])[0])
            mois = int(m["m"]) if m["m"].isdigit() else MOIS.index(simplifier(m["m"])) + 1
            annee = m["a"] and (int(m["a"]) if len(m["a"]) == 4 else 2000 + int(m["a"]))
            try:
                date(annee or 2024, mois, jour)  # 2024 est bissextile : accepte le 29 février
            except ValueError:
                continue
            trouvees.append((m.group(), f"{annee or '-'}-{mois:02d}-{jour:02d}"))
    return trouvees


def lire_echeance(texte):
    """Renvoyer la date ou le délai écrit, ou None. Une formule vague garde seulement son texte."""
    # « jusqu'à la consultation de J10 » est une durée, pas la date du soin.
    texte = re.sub(r"\bjusqu['’](?:à|au)\b[^,;.]*", " ", texte, flags=I)
    dates = lire_dates(texte)
    if len({iso for _, iso in dates}) == 1:
        heure = HEURE.search(texte)
        ecrit = dates[0][0] + (" " + heure.group() if heure else "")
        return vide(ecrit, date=dates[0][1],
                    heure=f"{int(heure['h']):02d}:{heure['min'] or '00'}" if heure else None)
    if dates:
        return vide(" / ".join(d for d, _ in dates))
    vague = VAGUE.search(texte)
    if vague:
        return vide(vague.group())
    for motif, jours in PROCHE:
        m = re.search(rf"\b(?:{motif})(?!\w)", texte, I)
        if m:
            return vide(m.group(), valeur=jours, unite="jours", repere="dictée")
    m = JOUR_POSTOP.search(texte)
    if m:
        return vide(m.group(), valeur=int(m["n"]), unite="jours", repere="intervention")
    m = DELAI.search(texte)
    if m and m["intro"].lower() == "à" and not m["repere"] and not re.search(
            r"\b(?:consultation|contrôle|rendez-vous|rdv|revoir|revue?|reverra\w*)\b", texte, I):
        m = None
    if not m:
        m = re.search(rf"\b{NOMBRE}\s*{UNITE}(?P<repere>\s*(?:après|suivant)\s+(?:la|le|l['’]|sa|son)\s*"
                      r"(?:sortie|retour à domicile|intervention|opération|acte|chirurgie))", texte, I)
    if not m:
        return None
    valeur, unite = entier(m["n"]), m["u"].lower()
    if valeur is None:
        return vide(m.group().strip())
    if unite.startswith("h"):
        if valeur % 24:
            return vide(m.group().strip())
        valeur, unite = valeur // 24, "jours"
    unite = ("jours" if unite.startswith("j") else "semaines" if unite.startswith("sem")
             else "ans" if unite.startswith("an") else "mois")
    repere = m["repere"] or ""
    intro = (m.groupdict().get("intro") or "").lower()
    return vide(m.group().strip(), valeur=valeur, unite=unite,
                repere=None if not repere else "sortie" if re.search(r"sortie|retour", repere, I) else "intervention",
                au_plus_tard=intro not in ("", "dans", "à"))


# --- 2. Examens en attente, soins et consultations -----------------------------------

EXAMENS = [
    (r"anatomo-?\s?patholog\w*|anapath\w*|\banat\w* path\w*|histolog\w*|extemporané\w*|"
     r"(?:analyse|examen|étude|résultats?) (?:définiti\w+ )?de (?:la |l['’])?(?:pièce|prélèvement)\w*(?: opératoire)?|pièce opératoire",
     "Examen anatomopathologique"),
    (r"(?:micro|macro)?biopsies?|pipelles?", "Biopsie"), (r"mammographies?", "Mammographie"),
    (r"échographies?(?: (?:pelvienne|mammaire|axillaire|abdominale))?", None), (r"IRM(?: mammaires?)?", None),
    (r"scanners?|TDM", "Scanner"), (r"TEP\w*|PET[- ]?scan", "TEP"), (r"scintigraphies?(?: osseuse)?", None),
    (r"radiographies?", "Radiographie"), (r"ECBU|hémocultures?|bactériologi\w*", "Examen bactériologique"),
    (r"(?:bilans?|contrôles?) (?:biologiques?|sanguins?)|NFS", "Bilan biologique"), (r"bilans? d['’]extension", None), (r"prélèvements?", "Prélèvement"),
    (r"analyses?|examens?", None), (r"résultats? (?:\w+ ){0,3}en attente", "Résultats d'examens"),
]
# Dans une conclusion, une consultation n'est à venir que si la phrase le dit.
A_VENIR = re.compile(
    rf"\b(?:est|sont|sera|seront)\s+(?:prévu|programmé|planifié|fixé|revu|vu)\w*|\breverr\w+|\b(?:prévue?s?|programmée?s?|à prévoir)\b.{{0,40}}\b(?:dans|le|sous)\b|"
    rf"\b(?:dans|sous|d['’]ici)\s+{NB}\s*(?:jours?|semaines?|mois|ans?)\b", I)
EN_ATTENTE = re.compile(
    r"\ben attente\b|\ben cours\b|\b(?:pas|non) (?:encore )?(?:été )?(?:revenu|reçu|parvenu|disponible|connu|rendu|communiqué)\w*|"
    r"\battendu\w*|\bà (?:venir|recevoir|suivre)\b|\b(?:sera|seront) (?:communiqué|transmis|disponible|adressé)\w*", I)
PARTIEL = re.compile(r"\brésultats?\b[^.;]{0,40}\b(?:provisoires?|préliminaires?|partiels?)\b", I)
A_REALISER = re.compile(
    r"\b(?:prévu\w*|programmé\w*|planifié\w*|à (?:réaliser|prévoir|programmer|faire|refaire)|"
    r"(?:sera|seront|doit être|devra être) (?:réalisé|effectué|fait|pratiqué)\w*)\b", I)
ANNULE = re.compile(
    r"\b(?:annulé\w*|refusé\w*|reporté\w*|aucun\w*|pas (?:de|d['’]|nécessaire|besoin)|sans|inutile|"
    r"plus (?:de |en |besoin))", I)
CONDITIONNEL = re.compile(r"\b(?:si|en cas (?:de|d['’]))\b", I)
DEJA_FAIT = re.compile(r"\b(?:a|ont|avons|ai) (?:déjà )?(?:été |bénéficié |eu |consulté)|\b(?:réalisée?|effectuée?) (?:le|hier|ce)\b", I)

CONSULTATION = re.compile(
    r"\b(?:consultations?|téléconsultations?|rendez-vous|rdv|(?:la |être |sera )?rev(?:oir|ue?)\b|reverr\w+)", I)
CONFIRMEE = re.compile(
    r"\b(?:rendez-vous|rdv|consultation)\b.{0,50}\b(?:pris|confirmé|fixé|donné|obtenu)e?\b|\ba (?:un )?(?:rendez-vous|rdv)\b", I)
NON_CONFIRMEE = re.compile(r"\bà (?:confirmer|prendre|fixer|programmer|prévoir|organiser)\b|\bnon (?:confirmé|fixé|pris)\w*|\bpas encore\b", I)
CONSEIL = re.compile(
    r"\b(?:recommand\w*|conseill\w*|préconis\w*|souhaitable|propos\w*|il (?:faudrait|serait)|"
    r"à (?:prendre|prévoir|programmer|organiser)|devr(?:a|ait) (?:prendre|consulter|revoir))\b", I)
SPECIALITES = [
    (r"sénolog\w*", "sénologie"), (r"onco-?génét\w*", "oncogénétique"), (r"gynéco-?oncolog\w*", "oncologie"),
    (r"oncolog\w*", "oncologie"), (r"radiothérap\w*", "radiothérapie"), (r"gynécolog\w*", "gynécologie"),
    (r"chirurgi\w* plasti\w*", "chirurgie plastique"), (r"chirurg\w*", "chirurgie"),
    (r"anesthés\w*", "anesthésie"), (r"cardiolog\w*", "cardiologie"), (r"médecin traitant", "médecin traitant"),
    (r"dermatolog\w*", "dermatologie"), (r"endocrinolog\w*", "endocrinologie"), (r"psycholog\w*", "psychologie"),
    (r"allergolog\w*", "allergologie"), (r"sage-femme", "sage-femme"),
]
MEDECIN = re.compile(r"\b(?:Dr|Docteur|Pr|Professeur)\.?\s+[A-ZÉÈ][\w'’-]+(?:\s+(?:De\s+|Le\s+)?[A-ZÉÈ][\w'’-]+){0,3}")

SOINS = [
    (r"(?:ablation|retrait)\s+(?:des?|du|de la|de l['’])\s*(?:pansements?(?: compressifs?)?|fils?|agrafes?|drains?|redons?|compressif)", None),
    (r"pansements?", "Pansement"), (r"injections?|piqûres?", "Injection"),
    (r"drainages? lymphatiques?", "Drainage lymphatique"), (r"kinésithérap\w*|kiné\b|rééducation", "Kinésithérapie"),
    (r"soins? locaux", "Soins locaux"), (r"soins? (?:infirmiers?|IDE)", "Soins infirmiers"),
]
INFIRMIER = re.compile(r"\b(?:(infirmi(?:er|ère))s?|(IDEL?))\b(?:\s+(?:libérale?|à domicile))?")
PROFESSIONNELS = [(r"kinésithérapeutes?|kiné\b", "kinésithérapeute"), (r"sages?-femmes?", "sage-femme"),
                  (r"aides?-soignantes?", "aide-soignante"), (r"médecin traitant", "médecin traitant"),
                  (r"HAD|hospitalisation à domicile", "HAD"), (r"SSIAD", "SSIAD")]
FREQUENCE = re.compile(
    rf"(?:\b(?:tous|toutes)\s+les\s+(?:{NB}\s*)?(?:jours?|h(?:eures?)?|semaines?|matins?|soirs?)\b|/\s*\d+\s*h\b|"
    rf"\b(?:1|un)\s+jours?\s+sur\s+(?:2|deux)\b|\b{NB}\s*(?:fois|x)\s*(?:par|/)\s*(?:jour|semaine)\b|"
    r"\bquotidien\w*|\bchaque\s+jour\b)"
    rf"(?:\s+(?:pendant|durant)\s+{NB}\s*(?:jours?|semaines?|mois)\b)?"
    r"(?:\s*(?:,\s*)?jusqu['’](?:à|au)\s+[^,;.]+)?", I)
# Couper « …dans deux jours et une consultation… » sans couper « à domicile, dans deux jours ».
COUPURE = re.compile(
    r"(?<=[.;!?])\s+|\n+|\s*,\s*(?=(?:le|la|les|l['’]|une?|mais|puis|avec|consultation|rendez-vous|rdv|pansements?)\b)|"
    r"\s+(?=(?:et|puis|mais)\s+(?:le|la|les|une?|consultation|rendez-vous|rdv)\s|et\s+l['’])|\s*;\s*", I)


def trouver(motifs, texte):
    """Renvoyer le libellé retenu, ou le texte écrit quand le libellé dépend de la phrase."""
    for motif, libelle in motifs:
        m = re.search(rf"(?<!\w)(?:{motif})(?!\w)", texte, I)
        if m:
            return libelle or m.group()[0].upper() + m.group()[1:]
    return None


def lire_examen(clause, planifie):
    examen = trouver(EXAMENS, clause)
    if not examen or ANNULE.search(re.sub(r"\bpas (?:encore|été|revenu|reçu|disponible|parvenu)", " ", clause, flags=I)):
        return None
    echeance = lire_echeance(clause)
    resultat = bool(re.search(r"\brésultats?\b|\banalyse\b|\bcompte[- ]rendu\b", clause, I))
    if PARTIEL.search(clause):
        statut = "Résultat partiel"
    elif EN_ATTENTE.search(clause) or (planifie and resultat and echeance):
        statut = "Résultat en attente"
    elif planifie and not resultat and (A_REALISER.search(clause) or echeance):
        statut = "À réaliser"
    else:
        return None
    return {"type": "examen", "libelle": examen, "intervenant": None, "lieu": None,
            "frequence": None, "echeance": echeance, "statut": statut}


def lire_consultation(clause):
    sans_fin = re.sub(r"\bjusqu['’](?:à|au)\b[^,;.]*", " ", clause, flags=I)
    if not CONSULTATION.search(sans_fin) or DEJA_FAIT.search(sans_fin) or CONDITIONNEL.search(sans_fin):
        return None
    if ANNULE.search(sans_fin) or re.search(r"\bconsignes? de\b", sans_fin, I):
        return None
    echeance = lire_echeance(clause)
    medecin = MEDECIN.search(clause)
    specialites = list(dict.fromkeys(nom for motif, nom in SPECIALITES
                                     if re.search(rf"(?<!\w)(?:{motif})", clause, I)))
    if "oncogénétique" in specialites and not re.search(r"(?<!\w)oncolog", clause, I):
        specialites = [s for s in specialites if s != "oncologie"]
    if "chirurgie plastique" in specialites:
        specialites.remove("chirurgie") if "chirurgie" in specialites else None
    # Une date et une heure précises désignent un créneau ; une date seule reste une prévision.
    confirmee = (CONFIRMEE.search(clause) or (echeance and echeance["heure"])) and not NON_CONFIRMEE.search(clause)
    statut = "Rendez-vous confirmé" if confirmee else "Recommandée" if CONSEIL.search(clause) else "Prévue"
    nature = "Téléconsultation" if re.search(r"téléconsultation", clause, I) else "Consultation"
    if re.search(r"post[- ]?op", clause, I):
        nature += " postopératoire"
    return {"type": "consultation", "libelle": nature,
            "intervenant": " / ".join(specialites + ([medecin.group()] if medecin else [])) or None,
            "lieu": None, "frequence": None, "echeance": echeance, "statut": statut}


def lire_soin(clause):
    if ANNULE.search(clause) or CONDITIONNEL.search(clause):
        return None
    # « après l'ablation du pansement » situe une autre consigne dans le temps.
    corps = re.sub(r"\baprès\s+(?:l['’]|la |le )?(?:ablation|retrait)[^,;.]*", " ", clause, flags=I)
    soins, place = [], 0
    for motif, libelle in SOINS:
        m = re.search(rf"(?<!\w)(?:{motif})(?!\w)", corps, I)
        if m:
            place = place or m.start()
            soins.append(libelle or m.group()[0].upper() + m.group()[1:])
            corps = corps.replace(m.group(), " " * len(m.group()))
    infirmier = INFIRMIER.search(clause)
    professionnel = (infirmier[1] or infirmier[2]).replace("IDEL", "IDE") if infirmier else trouver(PROFESSIONNELS, clause)
    if not soins and infirmier:
        soins = ["Soins infirmiers"]
    domicile = bool(re.search(r"\b(?:à|au) (?:son )?domicile\b|\bchez elle\b", clause, I))
    echeance = lire_echeance(clause)
    # « Lovenox tous les jours et pansement tous les 2 jours » : prendre le rythme du soin.
    frequence = FREQUENCE.search(clause, place) or FREQUENCE.search(clause)
    frequence = frequence.group().strip() if frequence else None
    fin = re.search(r"\bjusqu['’](?:à|au)\s+[^,;.]+", clause, I)
    if frequence and fin and fin.group().strip() not in frequence:
        frequence += " " + fin.group().strip()
    if not soins or not (professionnel or domicile or frequence or echeance):
        return None
    if re.match(r"ablation|retrait", soins[0], I):
        if frequence and "Pansement" in soins:
            # « Pansement quotidien avec ablation du drain à J10 » : J10 ne concerne que le drain.
            soins, echeance = ["Pansement"], None
        soins = soins[:1]
    if soins[0] == "Pansement":
        soins = [s for s in soins if s not in ("Soins infirmiers", "Soins locaux")]
    statut = ("Prescrit" if re.search(r"\b(?:ordonnance|prescri\w*)\b", clause, I)
              else "Recommandé" if CONSEIL.search(clause) else "Prévu")
    return {"type": "soin", "libelle": ", ".join(soins), "intervenant": professionnel,
            "lieu": "Domicile" if domicile else None,
            "frequence": frequence, "echeance": echeance, "statut": statut}


def lire_passage(passage, planifie, seulement_a_venir=False):
    """Chaque proposition cite la partie de la phrase dont elle vient."""
    propositions, debut = [], 0
    limites = [(m.start(), m.end()) for m in COUPURE.finditer(passage)] + [(len(passage), len(passage))]
    for fin, suite in limites:
        clause = passage[debut:fin].strip()
        debut = suite
        if not clause or contexte_non_actuel(clause):
            continue
        futur = planifie or (seulement_a_venir and bool(A_VENIR.search(clause))
                             and not re.search(r"\binitialement\b", clause, I))
        consultation = lire_consultation(clause) if futur else None
        if consultation:
            # « Consultation pour communication des résultats en attente » : deux informations.
            attendu = re.search(r"\brésultats?\b[^,;.]{0,40}\ben attente\b", clause, I)
            trouves = [consultation] + ([lire_examen(attendu.group(), False)] if attendu else [])
        else:
            # Les soins répétés dans une conclusion figurent déjà dans la planification.
            trouves = [lire_examen(clause, futur) or (lire_soin(clause) if planifie else None)]
        propositions += [{**t, "source": clause} for t in trouves if t]
    return propositions


# --- 3. Côté ------------------------------------------------------------------------

COTE = re.compile(r"\b(?:(?P<b>bilatéra\w*|(?:des|les|aux) deux (?:seins|côtés))|(?P<g>gauches?|gche)|(?P<d>droite?s?|dte))\b", I)
ACTE = re.compile(
    r"\b(?:\w*ectomie|\w*plastie|exérèse|curage|prothèses?|reconstruction|symétrisation|biopsie|intervention|"
    r"pamectomie|capsul\w*|reprise|implant\w*|opéré\w*)\b", I)


def lire_cote(textes):
    """« gauche », « droite » ou « bilatéral ». Deux côtés différents : « à préciser »."""
    trouves = {"bilatéral" if m["b"] else "gauche" if m["g"] else "droite"
               for texte in textes for m in COTE.finditer(texte)}
    if not trouves:
        return None
    return trouves.pop() if len(trouves) == 1 else "à préciser"


def lire_lateralite(motif, actes, synthese):
    """Comparer le côté du diagnostic et celui de l'intervention."""
    # « Mastectomie gauche en 2015 » est un antécédent, pas l'intervention du séjour.
    def operations(textes):
        return [x for x in textes if ACTE.search(x) and not contexte_non_actuel(x) and not re.search(r"\ben (?:19|20)\d\d\b|\bancienne?\b", x, I)]
    diagnostic, acte = lire_cote(motif), lire_cote(operations(actes))
    conclusion = lire_cote(operations(synthese))
    coherente = None if None in (diagnostic, acte) or "à préciser" in (diagnostic, acte) else diagnostic == acte
    # Côté opéré : d'abord l'opération écrite dans le motif ou la conclusion, puis les actes.
    retenu = next((c for c in (lire_cote(operations(motif)), conclusion, acte) if c and c != "à préciser"), None)
    return {"diagnostic": diagnostic, "acte": acte, "coherente": coherente,
            "opere": None if coherente is False else retenu}


# --- 4. Assemblage -------------------------------------------------------------------

def date_de_l_acte(actes):
    """« réalisée ce matin » ou « le 03/10/2025 ». Plusieurs dates : aucune n'est retenue."""
    dates = []
    for phrase in re.split(r"(?<=[.;!?])\s+|\n+", "\n".join(actes)):
        if ACTE.search(phrase) and not A_REALISER.search(re.sub(r"\bprogrammée? le\b", "", phrase)) \
                and not EN_ATTENTE.search(phrase) and not re.search(r"\b(?:ablation|retrait)\b", phrase, I):
            lue = lire_echeance(phrase)
            if lue and (lue["date"] or (lue["repere"] == "dictée" and lue["valeur"] <= 0)):
                dates.append(lue)
    differentes = {(d["date"], d["valeur"]) for d in dates}
    return dates[0] if len(differentes) == 1 else None


def contenu_dans(a, b):
    """Vrai si un soin ou une consultation ne dit rien de plus qu'un autre."""
    if a["type"] != b["type"] or a["type"] == "examen":
        return False
    if a["type"] == "consultation" and not a["echeance"]:
        return False  # deux consultations sans date peuvent être distinctes
    quand_a, quand_b = [(p["echeance"] or {}).get("date") or p["echeance"] for p in (a, b)]
    return quand_a in (None, quand_b) and all(
        a[k] in (None, b[k]) for k in ("libelle", "intervenant", "lieu", "frequence", "statut"))


def contexte_non_actuel(texte):
    return re.search(r"\b(?:antécédents?|atcd|ancien(?:ne)?|antérieurement|sa mère|son père|"
                     r"familia\w*|annulé\w*|refusé\w*|non réalisé\w*|pas de|aucune?|"
                     r"il y a (?:\d+|\w+) (?:ans?|années?|mois))\b", texte, re.I)


def lire_suivi(resultat):
    """Compléter les rubriques déjà classées. Rien n'est retiré du texte proposé."""
    champs = resultat.get("champs") or {}
    motif, actes = champs.get("Motif", []), champs.get("Actes et examens", [])
    synthese = (resultat.get("synthese") or "").splitlines()
    propositions = []
    for passages, planifie in ((actes, False), (champs.get("Planification des soins", []), True),
                               (synthese + (resultat.get("a_relire") or []), False)):
        for passage in passages:
            for p in lire_passage(passage, planifie, passages is not actes):
                if not p.get("source") or p["source"] not in passage:
                    raise ValueError("Source du suivi absente du passage.")
                # Le même examen attendu, cité dans les actes et dans la conclusion.
                if p["type"] == "examen" and any(q["type"] == "examen" and q["libelle"] == p["libelle"]
                                                 and q["statut"] == p["statut"] for q in propositions):
                    continue
                # « Pansement quotidien » répété dans une ligne plus complète.
                propositions = [q for q in propositions if not contenu_dans(q, p)]
                if not any(contenu_dans(p, q) for q in propositions):
                    propositions.append(p)
    return {"suivi": propositions, "lateralite": lire_lateralite(motif, actes, synthese),
            "date_acte": date_de_l_acte(actes)}
