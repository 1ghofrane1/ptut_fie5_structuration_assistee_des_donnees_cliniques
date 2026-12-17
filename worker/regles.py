"""Règles de lecture sans modèle de langage.

Qwen repère et classe. Ce fichier relit le texte d'origine pour tout ce qui ne doit
jamais être inventé : dose, quantité par prise, rythme, durée, condition, statut d'une allergie.
"""
import re
import unicodedata

I = re.I


def simplifier(texte):
    """Minuscules sans accents, pour comparer deux écritures du même mot."""
    texte = unicodedata.normalize("NFD", (texte or "").casefold().replace("’", "'"))
    return "".join(c for c in texte if not unicodedata.combining(c))


# --- 1. Sections d'un compte rendu ---------------------------------------------------

# L'ordre compte : « Antécédents et allergies » est un titre d'antécédents.
TITRES = [
    ("motif", r"motifs?(?: d['’](?:hospitalisation|admission)| de (?:l['’]hospitalisation|séjour|consultation|prise en charge))?"),
    ("antecedents", r"antécédents?\b[^:]{0,60}|ATCD|terrain"),
    ("allergies", r"allergies?(?: connues?)?|intolérances?"),
    ("mode_vie", r"modes? de vie|contexte social"),
    ("sortie", r"(?:traitements?|ordonnances?|prescriptions?|médicaments?)(?: prescrits?)?"
               r"(?: médicamenteu\w+)? (?:de|à la|pour la) sortie|ordonnances?|prescriptions?"),
    ("traitement_habituel", r"traitements?(?: médicamenteux)? (?:à l['’](?:entrée|admission)|habituels?|"
                            r"en cours|personnels?|actuels?|de fond|avant (?:l['’])?hospitalisation)|traitements? d['’]entrée"),
    ("histoire", r"histoire (?:de la maladie|récente)(?: actuelle)?|anamnèse|rappel clinique"),
    ("examens", r"examens?(?: (?:cliniques?|complémentaires?|paracliniques?|physique))?(?: (?:à|de|d['’]) ?l?['’]?(?:entrée|admission|arrivée))?|"
                r"(?:bilans?|biologie|imagerie|histologie|anatomopathologie|mammographie|échographie|irm|scanner|(?:micro)?biopsies?)\b[^:.]{0,50}"),
    ("evolution", r"[ée]volution(?: (?:dans le service|clinique|et prise en charge|au cours du séjour))?|"
                  r"(?:déroulement|suites?) (?:du séjour|opératoires)|"
                  r"prise en charge|traitements? (?:au cours du|pendant le|durant le|du) séjour|j(?:our)? ?\d+\b[^:]{0,25}"),
    ("consignes", r"consignes?(?: (?:de sortie|de surveillance|à la sortie))?|recommandations?|conduite à tenir|surveillance"),
    ("suivi", r"suivi|rendez-vous|consultations?(?: de suivi)?"),
    ("conclusion", r"(?:en )?conclusions?|synthèse(?: du séjour)?|au total"),
    ("signature", r"signataires?|signature|signé par"),
]
TITRES = [(nom, re.compile(rf"(?:{motif})\s*(?P<fin>:|$)", I)) for nom, motif in TITRES]


def titre(ligne):
    """Renvoyer (section, contenu après les deux-points), ou None."""
    for nom, motif in TITRES:
        m = motif.match(ligne)
        if m:
            # Un examen nommé (« Mammographie : … ») garde son nom dans la citation.
            reste = ligne[m.end():].strip()
            if reste and nom in ("examens", "allergies", "suivi", "signature", "mode_vie"):
                reste = ligne
            return nom, reste
    return None


def sections(texte):
    """Découper un compte rendu en (section, ligne). Une dictée sans titres renvoie None."""
    courante, resultat, trouvees = "entete", [], set()
    for brute in texte.splitlines():
        ligne = re.sub(r"^[\s\-–•*]+", "", brute).strip()
        if not ligne:
            continue
        t = titre(ligne)
        if t:
            nom, reste = t
            trouvees.add(nom)
            # « Traitements habituels : » à l'intérieur de l'ordonnance annonce leur reprise.
            if (nom, courante) == ("traitement_habituel", "sortie") and re.search(r"habituel", ligne, I):
                nom = "sortie"
            # « Traitement habituel : 0 » n'a de sens qu'avec son titre.
            if re.fullmatch(r"(?:0|aucune?|non|néant|ras|/)\W*", reste, I):
                reste = ligne
            if reste:
                resultat.append((nom, reste))
            # « Motif : X » ou « Allergies : X » tiennent sur une ligne.
            if nom in ("motif", "allergies") and reste:
                courante = "antecedents" if nom == "allergies" else "entete"
            else:
                courante = nom
            continue
        resultat.append((courante, ligne))
        if courante == "motif":
            courante = "entete"
    # Deux titres isolés peuvent figurer dans une dictée : il en faut au moins trois.
    return resultat if len(trouvees) >= 3 else None


# --- 2. Informations d'une prescription ----------------------------------------------

NOMBRES = {"un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "sept": 7,
           "huit": 8, "neuf": 9, "dix": 10, "onze": 11, "douze": 12, "treize": 13, "quatorze": 14,
           "quinze": 15, "seize": 16, "vingt": 20, "vingts": 20, "trente": 30, "quarante": 40,
           "cinquante": 50, "soixante": 60, "cent": 100, "cents": 100, "mille": 1000}
MOT = rf"(?:{'|'.join(sorted(NOMBRES, key=len, reverse=True))})\b"
# Lire le nombre entier : « vingt-cinq » ne doit jamais devenir « cinq ».
MOTS = rf"{MOT}(?:(?:[\s-]+et)?[\s-]+{MOT})*"


def entier(texte):
    """« 12 » ou « vingt-cinq » : renvoyer un entier. Suite de mots impossible : None."""
    if texte.isdigit():
        return int(texte)
    total = courant = 0
    for mot in re.split(r"[\s-]+(?:et[\s-]+)?", texte.lower()):
        n, reste = NOMBRES[mot], courant % 100
        if n == 1000:
            total, courant = (courant or 1) * 1000, 0
        elif n == 100:
            if courant > 9:
                return None
            courant = (courant or 1) * 100
        elif n == 20 and reste == 4:          # quatre-vingt
            courant += 76
        elif reste and not (reste in (20, 30, 40, 50) and n < 10 or reste in (60, 80) and n < 20):
            return None
        else:
            courant += n
    return total + courant


NB = rf"(?:\d+(?:[.,]\d+)?|{MOTS})"
NBI = rf"{NB}(?:\s*(?:à|ou|-)\s*{NB})?"       # « 2 à 3 », « 1 ou 2 »
PRISE = (r"(?:comprimés?|comps?|cps?|cprs?|gélules?|gels?|capsules?|sachets?|ampoules?|flacons?|bouffées?|gouttes?|patchs?|"
         r"suppositoires?|cuillères?(?: à (?:soupe|café))?)")
UNITE = (r"(?:mg|g|µg|μg|mcg|ml|MUI|UI|grammes?|milligrammes?|microgrammes?|millilitres?|unités?)")

VALEUR = rf"(?:\d{{1,3}}(?:[  ]\d{{3}})+|{NB})"
DOSAGE = re.compile(rf"(?<![\w.,/])(?<!\d-)(?:{VALEUR}\s*(?:{UNITE}\s*)?(?:à|ou|-)\s*)?{VALEUR}\s*{UNITE}\b"
                    rf"(?:\s*/\s*{VALEUR}\s*{UNITE}\b)?", I)      # « 1 g/125 mg » : deux substances
QUANTITE = re.compile(
    rf"(?<![\w.,/])(?:(?:1/2|½|(?:une?\s+)?demie?)[\s-]*{PRISE}|{NBI}\s*{PRISE}(?:\s+et\s+demie?)?)\b", I)
# « boîte de 8 comprimés » décrit l'emballage, pas une prise.
EMBALLAGE = re.compile(r"\b(?:boîtes?|bte|plaquettes?|tubes?|flacons?)\s+(?:de\s+|d['’])$", I)

MAX = (r"(?:(?:au\s+)?max(?:imum|\.)?(?:\s+de)?|au\s+plus|jusqu['’]à|sans\s+dépasser|"
       r"(?:ne\s+)?pas\s+(?:dépasser|plus\s+de))")
PAR = r"(?:/\s*|par\s+)(?:24\s*h(?:eures)?|jours?|j|semaines?|sem|mois)\b"
TOUS = (rf"(?:(?:(?:toutes|tous)\s+les\s+|/\s*)(?:{NBI}\s*)?(?:heures?|h|jours?|semaines?|mois|matins?|soirs?)"
        rf"|par\s+{NB}\s*h(?:eures?)?)\b")
PRISES = r"(?:injections?|prises?|fois|x)"
REPAS = r"(?:(?:trois\s+|3\s+)?repas|petit[\s-]déjeuner|déjeuner|dîner)"
MOT_MOMENT = (
    r"(?:(?:avant|après|pendant|au\s+cours\s+d(?:es|u|e)|au\s+moment\s+d(?:es|u|e)|au\s+début\s+d(?:es|u)|"
    r"à\s+la\s+fin\s+d(?:es|u))\s*(?:les?\s+|chaque\s+)?" + REPAS + r"|(?:aux?|à\s+chaque)\s+" + REPAS +
    r"|à\s+jeun|(?:avant\s+le|au)\s+coucher|(?:la|chaque)\s+nuit|chaque\s+jour"
    r"|(?<!\bce\s)(?<!\bcet\s)(?<!\bdemain\s)(?<!\bhier\s)"      # « ce matin » est une date
    r"(?:chaque\s+|le\s+|l['’]|au\s+|à\s+)?\b(?:après-midi|matin|midi|soir|coucher))\b")
MOMENT = rf"{MOT_MOMENT}(?:(?:\s*,\s*(?:et\s+)?|\s+et\s+|\s*-\s*|\s+){MOT_MOMENT})*"
FOIS = r"(?<![a-zà-ÿ])[x×*]"          # pas le x final de « Lovenox 2 »
HEURE = r"\d{1,2}\s*h(?:eures?)?(?:\s*\d{2})?\b"
JOUR = r"(?:lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche)s?\b"
RYTHME = re.compile(
    rf"(?:\b{MAX}\s+{NBI}\s*(?:{PRISE}|{UNITE}|{PRISES})?\s*{PAR})"
    rf"|(?:(?<![\w.,]){NB}\s*(?:{PRISE}|{UNITE}|{PRISES})?\s*{PAR}\s*(?:au\s+)?(?:max(?:imum)?|plus)\b)"
    rf"|(?:\b{MAX}\s+{TOUS})"
    # « 1 comprimé le matin et 2 le soir », « 2 x 3/j » : garder chaque nombre, il change la dose.
    rf"|(?:(?<![\w.,/]){NB}\s*(?:{PRISE}\s*)?{MOMENT})"
    # « 2 pipettes le matin » : unité inconnue, le nombre reste visible.
    rf"|(?:(?<![\w.,/])\d+\s+(?!jours?|sem|mois|fois|prises?|injections?)[a-zà-ÿ]{{2,}}\.?\s*(?:{MOMENT}|{PAR}))"
    rf"|(?:(?<![\w.,/]){NB}\s*[x×*]\s*{NB}\s*(?:fois\s*)?{PAR})"
    rf"|(?:(?:{PAR}\s+)?en\s+{NB}\s+prises?\b(?:\s*{PAR})?)"
    rf"|(?:(?:{FOIS}\s*|(?<![\w.,])){NBI}\s*(?:{PRISE}|{PRISES})?\s*(?:{PAR}|{TOUS}))"
    rf"|\b(?:un|1)\s+jour\s+sur\s+{NB}\b"
    rf"|{PAR}|{TOUS}|\bquotidien(?:ne)?(?:ment)?\b|\b\d{{1,2}}\s*-\s*\d{{1,2}}\s*-\s*\d{{1,2}}(?:\s*-\s*\d{{1,2}})?\b"
    rf"|\bà\s+{HEURE}(?:(?:\s*,\s*|\s+et\s+)(?:à\s+)?{HEURE})*"
    rf"|\b(?:chaque|les?|tous\s+les)\s+{JOUR}(?!\s+\d)(?:(?:\s*,\s*|\s+et\s+)(?:les?\s+)?{JOUR}(?!\s+\d))*"
    rf"|{MOMENT}|{FOIS}\s*{NB}\b(?!\s*(?:jours?|j|sem\w*|mois|{UNITE}|{PRISE})\b)", I)

DUREE = re.compile(
    rf"(?<![\w.,/])(?P<n>\d+|{MOTS})\s*(?P<u>jours?|j|semaines?|sem|mois)\b(?!\s*(?:après|plus tard|avant|sur\b|/))", I)
PAS_UNE_DUREE = re.compile(r"(?:tous les|toutes les|dans|d['’]ici|après|depuis|il y a|chaque|par|/|[x×*])\s*$", I)
INTERVALLE = re.compile(rf"(?:{NB})\s*(?:à|-|ou|/)\s*$", I)
DATE_FIN = re.compile(r"\bjusqu['’]au\s+(\d{1,2}/\d{1,2}(?:/\d{2,4})?|\d{1,2}\s+[a-zéû]+(?:\s+\d{4})?)", I)
REPRISE = re.compile(r"\b(?:reprise|reprendre|à (?:partir|compter) d[ue]|dès le|à débuter|début le)\b", I)
CONDITION = re.compile(
    r"\b(?:si|en cas de)\s+[^,.;:()\n]*?(?=\s*(?:[,.;:()]|$)|\s+(?:pendant|durant|pour|sur|max\w*|jusqu|à raison)\b"
    rf"|(?<![<>=≤≥])\s+[x×*/]?\s*\d|\s+(?:{NB}\s*(?:{PRISES}|{PRISE})\b|{PAR}|{TOUS}|{MAX}|{MOMENT}))", I)
VOIE = re.compile(
    r"\b(?:voie\s+)?(orale|sous-cutanée|intraveineuse|intramusculaire|cutanée|rectale|sublinguale|per os|SC|IV|IM)\b", I)


def lire_duree(segment):
    """Renvoyer (jours, texte, doute). Sans nombre ET unité explicites, il n'y a pas de durée."""
    trouvees, doute = set(), None
    for m in DUREE.finditer(segment):
        avant = segment[:m.start()]
        if INTERVALLE.search(avant) and not re.search(r"/\s*$", avant):
            doute = "durée donnée en intervalle"
            continue
        if PAS_UNE_DUREE.search(avant):
            continue
        n = entier(m["n"])
        if n is None:
            doute = "durée sans nombre ou sans unité lisible"
            continue
        u = m["u"].lower()
        unite = "jours" if u.startswith("j") else "semaines" if u.startswith("sem") else "mois"
        if 0 < n <= 2147483647:
            trouvees.add((n, unite))
    if len(trouvees) > 1:
        return None, None, "plusieurs durées"
    if doute:
        return None, None, doute
    if not trouvees:
        if re.search(r"\b(?:pendant|durant|durée)\b", segment, I):
            return None, None, "durée sans nombre ou sans unité lisible"
        return None, None, None
    n, unite = trouvees.pop()
    if unite == "jours":
        return n, None, None
    return None, f"{n} {'semaine' if unite == 'semaines' and n == 1 else unite}", None


def lire_attributs(segment):
    """Lire chaque information mot pour mot. Absente = None.

    dose : « 1 g », le dosage ; quantite : « 2 comprimés », à chaque prise ; rythme : sans les répéter.
    """
    a = {"dose": None, "quantite": None, "rythme": None, "voie": None, "condition": None, "duree_jours": None}
    doutes = []
    reste = segment

    def masquer(morceau):
        """Remplacer par des espaces ce qui est déjà lu, sans changer les positions."""
        nonlocal reste
        reste = reste[:morceau.start()] + " " * len(morceau.group()) + reste[morceau.end():]

    for champ, motif, pluriel in (("dose", DOSAGE, "dosages"), ("quantite", QUANTITE, "quantités")):
        trouves = [m for m in motif.finditer(segment)
                   if not re.search(MAX + r"\s*$", segment[:m.start()], I)
                   and not re.match(rf"\s*{PAR}\s*(?:au\s+)?(?:max|plus\b)", segment[m.end():], I)
                   and not EMBALLAGE.search(segment[:m.start()])]
        if len({simplifier(m.group()).replace(" ", "") for m in trouves}) > 1:
            # Choisir la première serait deviner : le rythme garde le texte complet.
            doutes.append("plusieurs " + pluriel)
        elif trouves:
            a[champ] = trouves[0].group().strip()
            for m in trouves:
                masquer(m)
    condition = CONDITION.search(reste)
    if condition:
        a["condition"] = condition.group().strip()
        masquer(condition)
    a["duree_jours"], texte, doute = lire_duree(segment)
    if texte:
        a["duree_texte"] = texte
    if doute:
        doutes.append(doute)
    else:
        for m in re.finditer(r"\b(?:pendant|durant)\s+(?:encore\s+)?" + DUREE.pattern, reste, I):
            masquer(m)
    rythmes = list(RYTHME.finditer(reste))
    if rythmes:
        debut, fin = rythmes[0].start(), rythmes[-1].end()
        if any(len(" ".join(reste[x.end():y.start()].split())) > 25 for x, y in zip(rythmes, rythmes[1:])):
            fin = rythmes[0].end()
            doutes.append("plusieurs rythmes")
        a["rythme"] = re.sub(r"(?:\s*,)+", ",", " ".join(reste[debut:fin].split())).strip(" ,")
    # « 1 comprimé le matin et 2 le soir » : ne pas appliquer 1 aux deux moments.
    mixte = re.search(rf"({QUANTITE.pattern}\s+(?:le )?(?:matin|midi|soir)"
                       rf"(?:,?\s+(?:et )?{NB}(?:\s+{PRISE})?\s+(?:le )?(?:matin|midi|soir))+)", segment, I)
    if mixte:
        a.update(quantite=None, rythme=mixte[1])
        if "plusieurs quantités" not in doutes:
            doutes.append("vérifier les quantités par moment")
    # Le nombre de prises reste distinct des quantités par moment.
    if a["quantite"] and a["rythme"] and re.fullmatch(r"(?:le )?(?:matin|midi|soir) par jour", a["rythme"], I):
        a["rythme"] = a["rythme"][:-9]
    voie = VOIE.search(segment)
    if len({simplifier(m[1]) for m in VOIE.finditer(segment)}) > 1:
        doutes.append("voies différentes")
    elif voie:
        a["voie"] = voie[1]
    fin = DATE_FIN.search(segment)
    if len(list(DATE_FIN.finditer(segment))) > 1:
        doutes.append("plusieurs dates de fin")
    elif fin:
        a["date_fin"] = fin[1]
    return a, doutes


def est_posologie(phrase):
    """« Un comprimé le soir pendant trois jours. » : rien d'autre qu'une consigne de prise."""
    if not any(lire_attributs(phrase)[0].values()):
        return False
    for motif in (CONDITION, DOSAGE, QUANTITE, RYTHME, DUREE, VOIE):
        phrase = motif.sub(" ", phrase)
    reste = re.sub(r"\b(?:pendant|durant|pour|encore|à raison de|à prendre|prendre|prise|en|par|de|et|puis)\b|\bd['’]",
                   " ", phrase, flags=I)
    return not re.search(r"\w", reste)


def a_une_duree(rx):
    return bool(rx.get("duree_jours") or rx.get("duree_texte") or rx.get("date_fin"))


def contient_terme(source, terme):
    """Éviter notamment de lire « 5 mg » à l'intérieur de « 15 mg »."""
    debut = r"(?<!\w)(?<!\d[.,])" if terme[:1].isdigit() else r"(?<!\w)"
    return bool(terme and re.search(debut + re.escape(terme) + r"(?!\w)", source, I))


# « 1 g de paracétamol » : la dose précède le nom.
AVANT_NOM = (rf"(?:{QUANTITE.pattern}\s*(?:de\s+|d['’]\s*))?(?:{DOSAGE.pattern}|{QUANTITE.pattern})"
             r"\s*(?:de\s+|d['’]\s*|du\s+)")


def lire_paliers(segment):
    """Aucune durée implicite. La validation de la maquette exige les durées manquantes."""
    parties = re.split(r"\bpuis\b", segment, flags=I)
    if len(parties) < 2:
        return None
    phases = []
    for i, partie in enumerate(parties):
        a, doutes = lire_attributs(partie)
        if (doutes or not (a["dose"] or a["quantite"]) or not a["rythme"]
                or a.get("date_fin") or a["condition"]):
            return None
        # Aucun nom de produit ou qualificatif résiduel après « puis ».
        if i and not est_posologie(partie):
            return None
        phases.append(a)
    if len({x["voie"] for x in phases}) != 1:
        return None
    if any(not a_une_duree(x) for x in phases):
        return None
    premier = phases[0]
    premier["paliers"] = phases[1:]
    return premier


def rattacher(source, noms):
    """Donner à chaque médicament les seules informations écrites à côté de son nom.

    Renvoie (prescriptions, doutes). Une information placée après une liste de
    médicaments peut les concerner tous : elle reste vide et la phrase est à relire.
    """
    places = []
    for nom in noms:
        m = re.search(r"(?<!\w)" + re.escape(nom) + r"(?!\w)", source, I)
        if m and not any(m.start() < f and d < m.end() for d, f, _ in places):
            places.append((m.start(), m.end(), m.group()))
    places.sort()
    if not places:
        return [], []
    if len(places) > 1 and re.search(r"\bpuis\b", source, I):
        return [], ["vérifier les produits et les étapes successives"]
    if len(places) == 1:
        segments = [source[:places[0][0]] + " . " + source[places[0][1]:]]
    else:
        # Chaque médicament va de son nom, ou de la dose écrite juste avant, jusqu'au suivant.
        motif = AVANT_NOM + r"$"
        if re.search(AVANT_NOM + r"?$", source[:places[0][0]], I):
            motif = AVANT_NOM + r"?$"
        debuts = []
        for i, (debut, _, _) in enumerate(places):
            precedent = places[i - 1][1] if i else 0
            dose = re.search(motif, source[precedent:debut], I)
            debuts.append(precedent + dose.start() if dose else debut)
        fins = debuts[1:] + [len(source)]
        segments = [source[d:nom] + " . " + source[f:fin]
                    for (nom, f, _), d, fin in zip(places, debuts, fins)]

    prescriptions, doutes = [], []
    for (_, _, nom), segment in zip(places, segments):
        phases = lire_paliers(segment) if len(places) == 1 else None
        if phases:
            a, d = phases, []
        elif re.search(r"\bpuis\b", segment, I) and len(list(DOSAGE.finditer(segment))) >= 2:
            # Ne jamais appliquer le rythme du second palier au premier.
            return [], ["changement de dosage incomplet ou ambigu"]
        else:
            a, d = lire_attributs(segment)
            if a_une_duree(a) and re.fullmatch(
                    rf"{QUANTITE.pattern}\s+(?:le )?(?:matin|midi|soir)(?:(?:,?\s+(?:et )?){QUANTITE.pattern}\s+(?:le )?(?:matin|midi|soir))+", a["rythme"] or "", I):
                d = [x for x in d if x not in ("plusieurs quantités", "vérifier les quantités par moment")]
        prescriptions.append({"source": source, "produit": nom, **a})
        doutes += [f"{nom} : {x}" for x in d]
    if len(prescriptions) > 1:
        dernier = prescriptions[-1]
        sans_consigne = [rx for rx in prescriptions[:-1]
                         if not (rx["rythme"] or rx["condition"] or a_une_duree(rx))]
        if sans_consigne and (dernier["rythme"] or dernier["condition"] or a_une_duree(dernier)):
            dernier.update(quantite=None, rythme=None, condition=None, duree_jours=None)
            dernier.pop("duree_texte", None)
            dernier.pop("date_fin", None)
            doutes.append("consigne commune ou propre au dernier médicament ?")
    return prescriptions, doutes


# Classes, formes et mots généraux : ce ne sont pas des noms de médicaments.
GENERIQUE = re.compile(
    r"^(?:(?:les?|la|des?|du|un|une)\s+)?(?:ant(?:i|al)[\w-]*(?:ques?|toires?|lants?)|antalgies?|collyres?|pommades?|crèmes?|"
    r"traitements?|médicaments?|ordonnances?|prescriptions?|vitamines?|compléments?|laxatifs?|"
    r"corticoïdes?|diurétiques?|bêta-?bloquants?|statines?|IPP|AINS|HBPM|paliers?|soins?)"
    r"(?:\s+(?:de palier \d|simples?|usuel\w*|habituel\w*|oculaires?|locaux|alimentaires?|nutritionnels?|\d))*$", I)
SOIN = re.compile(
    r"\b(?:soins?|pansements?|IDE|infirmi\w+|kinésith\w+|kiné|contention|compression|soutien-gorge|bas de|"
    r"drains?|redons?|cicatrices?|fils?|surjet|agrafes?|bandes?|attelles?|mobilisation|rééducation|"
    r"repos|arrêt de travail|douches?|hygiène|matériel|prothèse|SSIAD|HAD)\b", I)
RENDEZ_VOUS = re.compile(
    r"\b(?:consultations?|rendez-vous|rdv|revoir|reverra\w*|revue? en|suivi|contrôle (?:chirurgical|post))\b", I)


# --- 3. Allergies --------------------------------------------------------------------

PAS_RENSEIGNE = re.compile(
    r"\b(?:non (?:renseigné\w*|précisé\w*|documenté\w*)|à (?:préciser|vérifier|rechercher)|inconnu\w*|ne sait pas)\b", I)
SANS_ALLERGIE = re.compile(
    r"\baucun\w*\s+(?:\w+\s+){0,2}(?:allerg|réaction|intolér|hypersens)|\bpas (?:d['’]|de |eu d['’e]\s*)\s*(?:\w+\s+)?(?:allerg|réaction|intolér)|"
    r"\bsans (?:aucune )?(?:allerg|intolér)|\babsence d['’](?:allerg|intolér|antécédents? allerg)|\bpas (?:été )?allergique|"
    r"\bjamais\b.{0,40}\b(?:allerg|réaction)|\bnon allergique|"
    r"allerg\w*\s*(?:\w+\s*)?(?::|=)?\s*(?:0\b|aucune?\b|néant|non\b(?! (?:renseign|précis|document))|pas d|ø|RAS\b)", I)
ALLERGIE_DOUTEUSE = re.compile(
    r"\b(?:possibles?|possiblement|probables?|suspect\w*|suspicion|doutes?|douteu\w*|incertain\w*|éventuel\w*|"
    r"serait|aurait|semble\w*|sans certitude|lien (?:non établi|à confirmer)|(?:à|reste à) confirmer|non confirmé\w*)\b|\?", I)
ANTECEDENT_FAMILIAL = re.compile(r"\b(?:sa |son |ses )?(?:mère|père|sœur|soeur|frère|fille|fils|grand-\w+|famili\w+)\b", I)


# Lexique restreint pour les alertes, sans substitution du produit prescrit.
ALIAS = {"doliprane": "paracetamol", "efferalgan": "paracetamol",
         "acetaminophene": "paracetamol", "acetaminophen": "paracetamol"}


def substance(texte):
    return re.sub(r"\b\w+\b", lambda m: ALIAS.get(m[0], m[0]), simplifier(texte))


def clauses_allergies(texte):
    # Ne pas découper « pas d'allergie à A et B » en une négation et une affirmation.
    return [c.strip() for c in re.split(
        r"(?:[,;]|\bmais\b|\bet\b)\s*(?=(?:pas d['’]|aucune |possible |non )?allerg\w*\b)", texte, flags=I)
        if c.strip()]


def statut_allergie(citation):
    if re.search(r"\b(?:ne peut (?:pas )?exclure|ne saurait exclure|impossible d'exclure|"
                 r"pas (?:certain|sur|exclu)|n'est pas exclu|pas impossible|sans preuve|"
                 r"non exclu|non confirme|a exclure|ne sait (?:plus )?pas si|"
                 r"pas d'allergie (?:connue )?(?:sauf|hormis)|sauf|hormis)\w*\b", simplifier(citation)):
        return "à vérifier"
    if re.search(r"\b(?:nie (?:toute |une |etre )?|n'a jamais ete |n'est pas )allerg", simplifier(citation)):
        return "absence explicite"
    if re.search(r"\b(?:pas|sans|aucune?)\b.*\b(?:mais|sauf|hormis|excepté)\b", citation, I):
        return "à vérifier"
    if PAS_RENSEIGNE.search(citation):
        return "non renseignée"
    if SANS_ALLERGIE.search(citation):
        # « Allergie à A, pas d'allergie à B » contient deux affirmations opposées.
        reste = SANS_ALLERGIE.sub(" ", citation)
        if re.search(r"\ballerg\w*\s+(?:au|aux|à)\b|\ballergique\b", reste, I) and re.search(r"\bmais\b|,|;", citation):
            return "à vérifier"
        return "absence explicite"
    return "suspectée" if ALLERGIE_DOUTEUSE.search(citation) else "confirmée"


def bilan_allergies(citations):
    """Statut général : ne jamais confondre « pas d'allergie » et « rien de dit »."""
    details = [{"statut": statut_allergie(c), "citation": c}
               for phrase in citations for c in clauses_allergies(phrase)]
    statuts = {d["statut"] for d in details}
    if "absence explicite" in statuts and statuts & {"confirmée", "suspectée"}:
        return "à vérifier", details
    for statut in ("à vérifier", "confirmée", "suspectée", "absence explicite"):
        if statut in statuts:
            return statut, details
    return "non renseignée", details


# --- 4. Incertitudes et contradictions -----------------------------------------------

def cotes(texte):
    texte = simplifier(texte)
    if re.search(r"\bbilateral", texte):
        return {"gauche", "droit"}
    return {c for c in ("gauche", "droit") if re.search(rf"\b{c}e?\b", texte)}


def chercher_alertes(resultat):
    """Comparer les informations extraites entre elles. Ne corrige rien, signale."""
    alertes = []

    def signaler(genre, message, *sources):
        alertes.append({"type": genre, "message": message, "sources": list(dict.fromkeys(sources))})

    details = resultat["allergies_detail"]
    presentes = [d["citation"] for d in details if d["statut"] in ("confirmée", "suspectée")]
    # « Pas d'allergie au latex » ne contredit pas une allergie à la pénicilline.
    absences = [d["citation"] for d in details if d["statut"] == "absence explicite"
                and not re.search(r"allerg\w*\s+(?:au|aux|à)\b", d["citation"], I)]
    if presentes and absences:
        signaler("contradiction", "Une allergie ou intolérance et une absence d'allergie sont toutes deux mentionnées.",
                 *presentes, *absences)
    for d in details:
        if d["statut"] in ("suspectée", "à vérifier", "non renseignée"):
            signaler("incertain", "Allergie à confirmer.", d["citation"])

    for d in details:
        if d["statut"] != "absence explicite" or d["citation"] in absences:
            continue
        cible = re.search(r"\ballerg\w* (?:au |aux |a (?:la |l')?)([\w-]+)", substance(d["citation"]))
        if cible:
            for autre in presentes:
                if contient_terme(substance(autre), cible[1]):
                    signaler("contradiction", "Allergie affirmée et niée pour la même substance.", d["citation"], autre)

    par_produit = {}
    for rx in resultat["prescriptions"]:
        nom = substance(rx["produit"])
        par_produit.setdefault(nom, []).append(rx)
        mots = [m for m in re.findall(r"\w{5,}", nom) if m != "produit"]
        if re.fullmatch(r"produit (?:fictif )?\w", nom):
            mots = [nom]
        for citation in presentes:
            if any(re.search(rf"\b{re.escape(m)}\b", substance(citation)) for m in mots):
                signaler("contradiction", f"{rx['produit']} est prescrit alors qu'une allergie est mentionnée.",
                         citation, rx["source"])
        if REPRISE.search(rx["source"]):
            signaler("incertain", f"{rx['produit']} : date de début ou de reprise à vérifier.", rx["source"])
        if rx.get("date_fin"):
            signaler("incertain", f"{rx['produit']} : arrêt prévu le {rx['date_fin']}, confirmer la date de début et la fin incluse.", rx["source"])
    for lignes in par_produit.values():
        if len({simplifier(x["produit"]) for x in lignes}) > 1:
            signaler("contradiction", "Possible doublon de substance sous plusieurs noms. Vérifier les produits.",
                     *(x["source"] for x in lignes))
        for champ in ("dose", "quantite", "rythme", "duree_jours", "duree_texte", "date_fin", "voie"):
            valeurs = {simplifier(str(rx[champ])).replace(" ", "") for rx in lignes if rx.get(champ)}
            if len(valeurs) > 1:
                signaler("contradiction", f"{lignes[0]['produit']} apparaît avec deux valeurs de {champ.split('_')[0]}.",
                         *(rx["source"] for rx in lignes))

    motif = resultat["champs"].get("Motif", [])
    comparaison = (resultat["synthese"] or "").splitlines() + resultat["champs"].get("Actes et examens", [])
    cote_motif = cotes(" ".join(motif))
    if len(cote_motif) == 1:
        opposees = [x for x in comparaison if cotes(x) and not cotes(x) & cote_motif
                    and re.search(r"\b(?:sein|mastectomie|tumorectomie|exérèse|curage)\b", x, I)]
        if opposees:
            signaler("contradiction", "Le côté du motif diffère de celui d'un autre passage.", *motif, *opposees)
    return alertes
