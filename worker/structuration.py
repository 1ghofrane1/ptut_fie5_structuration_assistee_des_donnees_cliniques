import json
import os
import re
from urllib.request import Request, urlopen

from regles import (ANTECEDENT_FAMILIAL, DOSAGE, GENERIQUE, RENDEZ_VOUS, SOIN, a_une_duree, bilan_allergies,
                    chercher_alertes, contient_terme, est_posologie, lire_attributs, lire_duree,
                    rattacher, sections)
from suivi import lire_suivi

TEXTE = (
    "Les suites opératoires ont été simples. "
    "La patiente signale une possible allergie au produit C, à confirmer. "
    "À la sortie, produit A pendant 7 jours."
)
def objet(champs):
    return {"type": "object", "properties": champs, "required": list(champs),
            "additionalProperties": False}

texte = {"type": "string"}
# Dose, durée et condition sont relues par le code : les demander à Qwen ferait perdre du temps.
prescription = objet({
    "produit": texte,
    "rythme": {"type": ["string", "null"]},
    "voie": {"type": ["string", "null"]},
})
CHAMPS = {
    "motif": "Motif",
    "actes_examens": "Actes et examens",
    "traitement_habituel": "Traitement habituel",
    "planification_soins": "Planification des soins",
    "surveillance_contacts": "Surveillance et contacts",
    "evenement_indesirable": "Événement indésirable",
    "portage_bmr_bhre": "Portage BMR ou BHRe",
    "produits_sanguins": "Produits sanguins",
    "dispositif_implantable": "Dispositif implantable",
}

INDICE_ALLERGIE = r"\b(?:allerg\w*|hypersensibilit\w*|urticaire|anaphylax\w*|réaction\w*\s+(?:au|à la|aux)|mal\s+(?:réagi|supporté|toléré))\b"

# Les indices explicites l'emportent sur le classement du modèle. Une phrase
# qui touche plusieurs rubriques reste à relire au lieu d'être dupliquée.
INDICES = {
    "synthese": r"\b(?:suites (?:post)?opératoires|suites (?:sont|ont été) simples|rentre à domicile|retour à domicile|douleur (?:est )?contrôlée|état stable)\b",
    "motif": r"\b(?:motif|lésion|tumeur)\b",
    "actes_examens": r"\b(?:tumorectomie|mastectomie|biopsie|exérèse|curage|intervention réalisée|anatomopatholog\w*|examen\w*|pièce opératoire)\b",
    "traitement_habituel": r"\b(?:habituellement|traitement habituel|traitement de fond)\b",
    "planification_soins": r"\b(?:pansement|consultation|rendez-vous|suivi prévu|infirmièr\w*.*(?:passera|soin))\b",
    "surveillance_contacts": r"\b(?:en cas de|joindre|contacter le service|numéro de contact|doit appeler|doit contacter)\b",
    "evenement_indesirable": r"\b(?:événement indésirable|incident)\b",
    "portage_bmr_bhre": r"\b(?:BMR|BHRe|portage)\b",
    "produits_sanguins": r"\b(?:produit\w* sanguin\w*|transfusion|culots? globulaires?)\b",
    "dispositif_implantable": r"\b(?:dispositif implantable|implant\w*|prothèse)\b",
}

REVUE_SORTIE = re.compile(
    r"\b(?:je l['’]ai|nous l['’]avons|(?:la patiente|elle) a été)\s+"
    r"(?:revu|examiné|réévalué)e?\b[^.!?]*\bavant (?:sa |la )?sortie\b", re.I)
SUIVI_FUTUR = re.compile(
    r"\b(?:nous ferons le point|je ferai le point|nous reverrons|"
    r"nous discuterons|je la reverrai)\b", re.I)


def rubrique_explicite(passage):
    if re.match(r"\s*je dicte\b", passage, re.I):
        return "a_relire"
    allergie = bool(re.search(INDICE_ALLERGIE, passage, re.I))
    indices = [nom for nom, motif in INDICES.items()
               if re.search(motif, passage, re.I)]
    if REVUE_SORTIE.search(passage) and "synthese" not in indices:
        indices.append("synthese")
    if SUIVI_FUTUR.search(passage) and "planification_soins" not in indices:
        indices.append("planification_soins")
    prescription = bool(re.search(
        r"\b(?:je\s+(?:lui\s+)?prescri\w*|prescription|traitement de sortie|ordonnance de sortie)\b|^\s*[àa] la sortie\s*[, :]",
        passage, re.I,
    ))
    if allergie:
        return "allergie" if not indices and not prescription else "a_relire"
    if "traitement_habituel" in indices:
        return "traitement_habituel" if len(indices) == 1 and not prescription else "a_relire"
    if prescription:
        return "prescription" if not indices else "a_relire"
    if len(indices) > 1:
        return "a_relire"
    return indices[0] if indices else None

schema_prescriptions = objet({
    "prescriptions": {"type": "array", "items": prescription}
})
schema_lien_prescription = objet({
    "relation": {"type": "string", "enum": ["meme_prescription", "ambigu", "sans_lien"]},
    # Citer la phrase aide Qwen à juger le lien ; les valeurs sont relues par le code.
    "dose": {"type": ["string", "null"]},
    "rythme": {"type": ["string", "null"]},
    "duree": {"type": ["string", "null"]},
})
RUBRIQUES = [*CHAMPS, "synthese", "allergie", "prescription"]
schema_faits = objet({"faits": {"type": "array", "items": objet({
    "rubrique": {"type": "string", "enum": RUBRIQUES}, "citation": texte})}})
schema_oui = objet({"oui": {"type": "boolean"}})


def demander_qwen(consigne, contenu, format_sortie):
    """Un appel à Ollama. Le schéma JSON transmis impose la forme de la réponse."""
    corps = {
        "model": os.environ.get("FYRSTAIN_OLLAMA_MODEL", "qwen2.5:7b"),
        "stream": False,
        "format": format_sortie,
        # Garder le modèle en mémoire évite de le recharger à chaque dictée.
        "keep_alive": "30m",
        "options": {"temperature": 0, "seed": 42, "num_ctx": 4096, "num_predict": 768},
        "messages": [
            {"role": "system", "content": consigne},
            {"role": "user", "content": contenu},
        ],
    }
    requete = Request(
        "http://127.0.0.1:11434/api/chat",
        data=json.dumps(corps).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urlopen(requete, timeout=180) as reponse:
        contenu = json.load(reponse)["message"]["content"]
    try:
        return json.loads(contenu)
    except json.JSONDecodeError:
        # Réponse coupée : rien n'est retenu, l'appelant envoie le passage à la relecture.
        return None


CONSIGNE_FAITS = (
    'Tu extrais les faits d’une dictée de sortie en sénologie. Réponds UNIQUEMENT avec un JSON '
    '{"faits":[{"rubrique":"...","citation":"..."}]}. Chaque citation doit être une '
    'sous-chaîne EXACTE du passage, sans changer un mot. Un même passage peut contenir plusieurs '
    'faits : crée alors une entrée par idée clinique. Rubriques possibles : motif (raison ou lésion), '
    'actes_examens (opération, examen, résultat ou résultat en attente), synthese (état, suites, '
    'retour à domicile), allergie (réaction, intolérance, suspicion ou négation), '
    'traitement_habituel (médicament pris avant le séjour), prescription (médicament prescrit '
    'pour après la sortie), planification_soins (pansement ou consultation future), '
    'surveillance_contacts (consigne ou contact en cas de symptôme), evenement_indesirable, '
    'portage_bmr_bhre, produits_sanguins, dispositif_implantable. '
    'Exemples : "Elle rentre chez elle" => {"faits":[{"rubrique":"synthese",'
    '"citation":"Elle rentre chez elle"}]}. "Elle prenait D avant; je prescris F après" => '
    '{"faits":[{"rubrique":"traitement_habituel","citation":"Elle prenait D avant"},'
    '{"rubrique":"prescription","citation":"je prescris F après"}]}. '
    '"L analyse de la pièce n est pas revenue" => {"faits":[{"rubrique":"actes_examens",'
    '"citation":"L analyse de la pièce n est pas revenue"}]}. '
    '"Si la plaie saigne, elle appelle le service" => {"faits":[{"rubrique":"surveillance_contacts",'
    '"citation":"Si la plaie saigne, elle appelle le service"}]}. '
    '"Au départ, elle devra prendre le produit Y" => {"faits":[{"rubrique":"prescription",'
    '"citation":"Au départ, elle devra prendre le produit Y"}]}. '
    'Un médicament à prendre après la sortie est une prescription, jamais un traitement habituel. '
    'Conserve dans chaque citation la négation, le doute et la date du fait. '
    'Une intervention prévue relève de planification_soins. Un traitement arrêté, '
    'refusé ou seulement envisagé ne constitue pas une prescription de sortie. '
    'Ne crée aucun fait absent. Une phrase purement introductive donne faits=[].'
)


def extraire_faits(passage):
    """Propositions libres du modèle, conservées seulement avec une citation exacte."""
    reponse = demander_qwen(CONSIGNE_FAITS, passage, schema_faits)
    faits = reponse.get("faits", []) if isinstance(reponse, dict) else []
    valides = []
    for fait in faits if isinstance(faits, list) else []:
        if not isinstance(fait, dict):
            continue
        rubrique, citation = fait.get("rubrique"), fait.get("citation")
        if (isinstance(rubrique, str)
                and rubrique in RUBRIQUES
                and isinstance(citation, str) and citation.strip()
                and citation.strip() in passage):
            proposition = (rubrique, citation.strip())
            if proposition not in valides:
                valides.append(proposition)
    return valides


# Sans aucun de ces indices, inutile de poser à Qwen une deuxième question sur l'allergie.
INDICE_REACTION = re.compile(
    r"réagi|réaction|rouge|éruption|bouton|plaque|démang|gratt|prurit|gonfl|œdème|oedème|eczéma|"
    r"toléran|toléré|supporté|malaise|choc|allerg|sensib|urticaire|anaphyla|"
    r"après (?:la prise|l['’]injection|l['’]administration|avoir pris)", re.I)


def confirmer_allergie(citation):
    if re.search(INDICE_ALLERGIE, citation, re.I):
        return True
    reponse = demander_qwen(
        'La phrase exprime-t-elle explicitement une allergie, intolérance ou réaction '
        'possiblement due à une substance ? Réponds uniquement en JSON {"oui": true/false}. '
        'Une lésion mammaire ou un traitement sans réaction ne sont pas une allergie. '
        'Un doute sur le lien avec un produit compte comme oui.',
        citation, schema_oui,
    )
    return isinstance(reponse, dict) and reponse.get('oui') is True


JOURS = "un deux trois quatre cinq six sept huit neuf dix".split()
DUREE = r"(?P<nombre>[1-9]\d*|" + "|".join(JOURS) + r")\s+jours?"
RX_DEMO = re.compile(
    r"(?:[àa] la sortie\s*[:,]?\s*)?(?:le\s+)?(?P<produit>produit (?:fictif )?[a-z])"
    r"(?:\s*,?\s*(?P<rythme>le matin|le soir|à midi))?"
    r"(?:(?:\s*,?\s*pendant\s+|\s*,\s*)" + DUREE + r")?[.!]?",
    re.I,
)


def prescriptions_demo_multiples(passage):
    """Séparer les produits fictifs coordonnés sans partager leurs durées."""
    if rubrique_explicite(passage) != "prescription":
        return [], []
    noms = re.findall(r"\bproduit\s+(?:fictif\s+)?[a-z]\b", passage, re.I)
    if len(noms) < 2:
        return [], []
    propositions, doutes = rattacher(passage, noms)
    # Une durée placée après le dernier produit peut qualifier toute la liste.
    if any(not a_une_duree(rx) for rx in propositions[:-1]) and a_une_duree(propositions[-1]):
        for rx in propositions:
            rx["duree_jours"] = None
            rx.pop("duree_texte", None)
        doutes.append("durée commune ou propre au dernier médicament ?")
    return propositions, doutes


def jours_demo(match):
    nombre = match["nombre"]
    if not nombre:
        return None
    jours = int(nombre) if nombre.isdigit() else JOURS.index(nombre.lower()) + 1
    return jours if jours <= 2147483647 else None


def verifier_prescription(proposition, passage):
    """Garder un médicament seulement si son nom et ses informations sont dans le passage."""
    if not isinstance(proposition, dict) or not isinstance(proposition.get("produit"), str):
        return None
    produit = proposition["produit"].strip(" .,;:-®[]()")
    # Le modèle colle parfois le dosage au nom : « Paracétamol 1 g ».
    dosage = DOSAGE.search(produit)
    if dosage and dosage.start():
        produit = produit[:dosage.start()].strip(" :,-")
    if len(produit) == 1:
        nom_fictif = re.search(r"\bproduit\s+(?:fictif\s+)?" + re.escape(produit) + r"\b",
                                passage, re.I)
        if nom_fictif:
            produit = nom_fictif.group()
    # « Atorvastatine [TAHOR] » : la marque entre crochets désigne le même médicament.
    marque = re.search(r"([\w-]+)\s*[\[(]\s*" + re.escape(produit), passage, re.I)
    if marque and len(marque[1]) > 2 and not GENERIQUE.match(marque[1]):
        produit = marque[1]
    if len(produit) < 3 or GENERIQUE.match(produit) or not contient_terme(passage, produit):
        return None
    verifiee = {"source": passage, "produit": produit}
    for champ in ("rythme", "voie"):
        valeur = proposition.get(champ)
        valeur = valeur.strip() if isinstance(valeur, str) else ""
        verifiee[champ] = valeur if contient_terme(passage, valeur) else None
    return verifiee


def passages_dictee(texte):
    # Conserver les virgules internes, notamment « possible, à confirmer ».
    frontiere = (
        r"(?<=[.!?])\s+|[;\n]+|"
        r"\s+(?=à la sortie\s*[:,]?\s+produit\b)|"
        r"(?:,\s*|\s+et\s+)(?=produit\s+(?:fictif\s+)?[a-z]\b)|"
        r"(?:,\s*|\s+et\s+)(?=(?:les suites|une? infirmièr\w*|la patiente doit (?:appeler|contacter))\b)|"
        r"(?:,\s*|\s+)(?=(?:il y a |la patiente (?:signale|rapporte) )"
        r"(?:un[e]? )?(?:doute|possible allergie|allergie)\b)"
    )
    passages = []
    for phrase in re.split(r"(?<=[.!?])\s+|[;\n]+", texte):
        # Une coordination après une négation ou une allergie peut se
        # rapporter à la même mention (« allergie au produit A et produit B »).
        debut = 0
        for limite in re.finditer(frontiere, phrase, re.I):
            precedent = phrase[debut:limite.start()]
            if precedent.strip().casefold() == "à la sortie":
                continue
            if (rubrique_explicite(precedent) == "prescription"
                    and re.match(r"\s*(?:,\s*|et\s+)?(?:le\s+)?produit\b",
                                 phrase[limite.start():], re.I)):
                continue
            if re.search(r"\b(allerg\w*|sans|aucun\w*|pas|arrêt\w*|suspend\w*)\b", precedent, re.I):
                continue
            if precedent.strip():
                passages.append(precedent.strip())
            debut = limite.end()
        if phrase[debut:].strip():
            passages.append(phrase[debut:].strip())
    return passages


NEGATION_RX = re.compile(
    r"\b(?:aucun\w*|pas|jamais|arrêt\w*|suspend\w*|suspens\w*|interromp\w*|"
    r"contre-indiqu\w*|refus\w*|annul\w*|envisag\w*)\b|"
    r"\b(?:sans|absence de|non)\s+(?:traitement|prescription|ordonnance|prescrit\w*)\b|"
    r"\bne\s+(?:plus|rien)\b|\bn['’]\w+\s+plus\b", re.I)
ACTE_FUTUR = re.compile(
    r"\b(?:prévu\w*|programmé\w*|planifié\w*|sera réalisé\w*|à réaliser|à prévoir|"
    r"doit être réalisé\w*|à programmer|demain|sera effectué\w*)\b", re.I)
# « Chirurgie programmée » veut aussi dire « non urgente ». L'opération est déjà faite, ou c'est
# le motif du séjour, si la suite le montre ou si aucune date ni aucun délai ne l'annonce.
PROGRAMMEE = re.compile(r"(?<!nouvelle )(?<!autre )(?<!seconde )(?<!deuxième )"
                        r"\b(?:chirurgie|intervention|opération)s?\s+programmée?s?\b", re.I)
DEJA_OPEREE = re.compile(
    r"^\s*(?:et\s+)?(?:réalisée|effectuée|pratiquée)|"
    r"^[^.]*?(?::|sous anesthésie)[^.]*\bsans (?:aucune? )?(?:complication|difficulté|incident)", re.I)
ANNONCE = re.compile(
    r"\d|\b(?:le|dans|d['’]ici|sous|courant|début|fin|avant|après|janvier|f[ée]vrier|mars|"
    r"avril|mai|juin|juillet|ao[ûu]t|septembre|octobre|novembre|d[ée]cembre|prochain\w*|semaines?|mois|"
    r"ultérieur\w*|distance|demain|lundi|mardi|mercredi|jeudi|vendredi)\b", re.I)


def acte_futur(passage):
    """L'acte est-il à venir ? Sans preuve qu'il est déjà fait, une date le laisse à venir."""
    programmee = PROGRAMMEE.search(passage)
    if programmee:
        suite = passage[programmee.end():]
        if DEJA_OPEREE.search(suite) or not ANNONCE.search(suite):
            passage = passage[:programmee.start()] + suite
    return bool(ACTE_FUTUR.search(passage))


ACTE_ECARTE = re.compile(
    r"\b(?:annulé\w*|reporté\w*|refusé\w*|(?:non|pas) (?:été )?(?:réalisé|effectué|pratiqué)\w*|"
    r"pas (?:été )?fait\w*|pas eu lieu)\b|"
    r"\b(?:pas de |pas d['’]|aucune? |sans )" + INDICES["actes_examens"], re.I)
DIAGNOSTIC_INCERTAIN = re.compile(
    r"\b(?:suspicion|suspect\w*|possible|probable|à confirmer|à exclure|"
    r"absence de|pas de|aucune?)\b", re.I)


CONSIGNE_PRESCRIPTIONS = (
    "Tu relèves les médicaments prescrits pour la sortie dans une phrase médicale. "
    "Crée une entrée par médicament nommé. "
    "Produit = nom seul, sans dosage. Rythme = fréquence de prise. "
    "Voie = voie d'administration. Copie chaque valeur exactement, sans la reformuler. "
    "Une information absente vaut null : ne la déduis jamais. "
    "Ne relève ni les classes sans nom (« antalgiques »), ni les soins, pansements, "
    "dispositifs et rendez-vous, ni un médicament arrêté, refusé ou seulement envisagé."
)


def extraire_prescriptions_libres(passage):
    """Qwen nomme les médicaments ; le code relit les autres informations dans le passage."""
    if NEGATION_RX.search(passage):
        return [], True
    extraction = demander_qwen(CONSIGNE_PRESCRIPTIONS, passage, schema_prescriptions)
    candidats = extraction.get("prescriptions", []) if isinstance(extraction, dict) else []
    if not isinstance(candidats, list):
        candidats = []
    verifies = [rx for rx in (verifier_prescription(c, passage) for c in candidats) if rx]
    retenues, doutes = rattacher(passage, [rx["produit"] for rx in verifies])
    if len(retenues) == len(verifies) == 1 and not doutes:
        # Formulation libre que les règles ne lisent pas, mais citée exactement par Qwen.
        for champ in ("rythme", "voie"):
            valeur = verifies[0][champ]
            if (not retenues[0][champ] and valeur and not re.match(r"si\b|en cas", valeur, re.I)
                    and not lire_attributs(valeur)[0]["dose"]
                    and lire_duree(valeur) == (None, None, None)):
                retenues[0][champ] = valeur
    return retenues, not retenues or bool(doutes) or len(verifies) < len(candidats)


def completer_prescriptions_contextuelles(transcription, resultat):
    """Relier un passage voisin à une prescription, avec preuve textuelle et abstention.

    Le premier passage reste la source du produit ; les suivants ne peuvent fournir que
    ses attributs. Une autre prescription proche ou un lien incertain bloque l'ajout.
    """
    passages = passages_dictee(transcription)
    positions = []
    curseur = 0
    for passage in passages:
        debut = transcription.find(passage, curseur)
        if debut < 0:
            return
        positions.append((debut, debut + len(passage)))
        curseur = debut + len(passage)

    sources_initiales = {id(rx): rx["source"] for rx in resultat["prescriptions"]}
    for rx in resultat["prescriptions"]:
        if all(rx.get(champ) for champ in ("dose", "rythme", "voie", "duree_jours", "condition")):
            continue
        indices = [i for i, passage in enumerate(passages)
                   if passage == sources_initiales[id(rx)]]
        if len(indices) != 1:
            continue
        i = indices[0]
        voisins = []
        for j in range(i + 1, min(i + 4, len(passages))):
            if passages[j] not in resultat["a_relire"]:
                break
            voisins.append(j)
        if not voisins:
            continue
        # Une prescription voisine rend une reprise anaphorique trop incertaine.
        if any(autre is not rx and sources_initiales[id(autre)] in passages[max(0, i - 2):voisins[-1] + 1]
               for autre in resultat["prescriptions"]):
            continue
        debut, fin = positions[i][0], positions[voisins[-1]][1]
        contexte = transcription[debut:fin]
        suite = transcription[positions[voisins[0]][0]:fin]
        if (NEGATION_RX.search(suite) or re.search(INDICE_ALLERGIE, suite, re.I)
                or any(re.search(motif, suite, re.I) for motif in INDICES.values())):
            continue
        # Une phrase réduite à une posologie ne peut viser que l'unique médicament qui précède.
        evident = all(est_posologie(passages[j]) for j in voisins)
        reponse = {"relation": "meme_prescription"} if evident else demander_qwen(
            "Tu vérifies si les phrases APRÈS une prescription décrivent les prises de CE médicament. "
            "Réponds meme_prescription uniquement si le lien est explicite ou non ambigu. "
            "Un pronom comme « le », « en » ou « ce traitement » peut désigner le dernier "
            "médicament prescrit lorsqu'il n'y a qu'un seul candidat. "
            "S'il y a plusieurs médicaments possibles, réponds ambigu. Sinon réponds sans_lien. "
            "Pour meme_prescription, copie exactement les extraits qui donnent dose, rythme et "
            "durée. N'infère rien ; les champs absents valent null.",
            json.dumps({"prescription": rx["source"], "suite": suite}, ensure_ascii=False),
            schema_lien_prescription,
        )
        if not isinstance(reponse, dict) or reponse.get("relation") != "meme_prescription":
            continue
        # Qwen décide du lien ; les valeurs sont relues dans la dictée.
        ajouts, doutes = lire_attributs(suite)
        if doutes or lire_duree(contexte)[2] or not (any(ajouts.values())):
            continue
        for champ, valeur in ajouts.items():
            if champ in ("duree_jours", "duree_texte", "date_fin"):
                if valeur and not a_une_duree(rx):
                    rx[champ] = valeur
            elif valeur and not rx.get(champ):
                rx[champ] = valeur
        rx["source"] = contexte
        for j in voisins:
            if passages[j] in resultat["a_relire"]:
                resultat["a_relire"].remove(passages[j])


HISTORIQUE = re.compile(
    r"\b(?:antécédents?|atcd|ancien(?:ne)?|antérieurement|opéré\w* en (?:19|20)\d{2}|"
    r"il y a (?:\d+|\w+) (?:ans?|années?|mois)|ancienne intervention|histoire familiale)\b", re.I)
CONTEXTE = re.compile(r"\b(?:cancer|carcinome|tumeur|lésion|mastectomie|tumorectomie|chirurgie|biopsie|opération|curage|intervention)\w*\b", re.I)


def antecedent(passage):
    return CONTEXTE.search(passage) and (HISTORIQUE.search(passage) or ANTECEDENT_FAMILIAL.search(passage))


def orientation_prudente(passage):
    """Protéger le sens du passage complet avant que Qwen ne le découpe."""
    if antecedent(passage) or re.search(r"\b(?:mastectomie|tumorectomie|carcinome|cancer)\b.{0,50}\ben (?:19|20)\d{2}\b", passage, re.I):
        return "a_relire"
    if re.search(r"\b(?:ne pas|ne plus|ne jamais|éviter de|interdit de) (?:prendre|reprendre|poursuivre|administrer|prescrire)\b", passage, re.I):
        return "a_relire"
    if re.search(r"\b(?:prescri\w*|traitement|prise de)\b", passage, re.I) and re.search(
            r"\b(?:éventuel\w*|peut-être|à confirmer|pourrait|envisag\w*)\b", passage, re.I):
        return "a_relire"
    if re.search(INDICE_ALLERGIE, passage, re.I) and ANTECEDENT_FAMILIAL.search(passage):
        return "a_relire"
    if CONTEXTE.search(passage) and re.search(
            r"\b(?:non exclu\w*|ne peut (?:pas )?exclure|ne confirme pas|incertain\w*|envisag\w*|pourrait|éventuel\w*|annulé\w*|n'a pas été|ne sera pas)\b", passage, re.I):
        return "a_relire"
    if NEGATION_RX.search(passage) and not re.search(INDICE_ALLERGIE, passage, re.I):
        if re.search(r"\b(?:prescri\w*|ordonnance|traitement de sortie|produit [a-z]\b|"
                     r"prendre|reprendre|poursuivre|prise|arrêt\w*|suspend\w*|interromp\w*)\b",
                     passage, re.I):
            return "a_relire"
    if DIAGNOSTIC_INCERTAIN.search(passage) and re.search(
            r"\b(?:cancer|tumeur|lésion|carcinome|néoplasie|métastase)\w*\b", passage, re.I):
        return "a_relire"
    if re.search(INDICES["actes_examens"], passage, re.I) or re.search(r"\b(?:chirurgie|intervention|opération)\b", passage, re.I):
        if ACTE_ECARTE.search(passage):
            return "a_relire"
        if acte_futur(passage):
            # Un résultat attendu demain peut concerner un acte déjà effectué.
            if re.search(r"\b(?:a été (?!programmé|planifié|prévu)|réalisé\w* hier|effectué\w* hier|prescri\w*|allerg\w*|"
                         r"résultat\w*|pas|jamais|aucune?)\b", passage, re.I):
                return "a_relire"
            return "planification_soins"
    return None


CONSIGNE_CLASSEMENT = (
    "Tu classes les lignes numérotées d'un compte rendu de sortie en sénologie. "
    "Pour chaque numéro, donne une seule rubrique :\n"
    "motif : maladie, lésion ou raison de l'hospitalisation.\n"
    "actes_examens : opération, biopsie, examen, mesure ou résultat.\n"
    "synthese : évolution, suites, douleur, état de la patiente, retour à domicile, "
    "médicament donné pendant le séjour.\n"
    "traitement_habituel : médicament pris avant le séjour.\n"
    "prescription : médicament nommé à prendre après la sortie.\n"
    "planification_soins : pansement, soin ou consultation à venir.\n"
    "surveillance_contacts : consigne ou contact en cas de symptôme.\n"
    "evenement_indesirable : chute, complication ou incident survenu.\n"
    "produits_sanguins : transfusion. portage_bmr_bhre : bactérie résistante. "
    "dispositif_implantable : implant ou prothèse posé.\n"
    "autre : aucune de ces rubriques, ou doute."
)
LIGNES_PAR_APPEL = 12
# Rubriques interdites selon la section : pendant le séjour, un médicament n'est pas
# un traitement habituel ; dans l'histoire de la maladie, il n'y a pas encore d'ordonnance.
EXCLUES = {"evolution": {"motif", "traitement_habituel"}, "histoire": {"prescription"}}
# Un médicament cité pendant le séjour n'est une ordonnance que si la ligne parle de la sortie.
POUR_LA_SORTIE = re.compile(r"\b(?:sortie|ordonnances?|domicile|prescri\w*|RAD)\b", re.I)
# Rubriques rares, acceptées seulement si un mot de la ligne les justifie.
A_JUSTIFIER = ("portage_bmr_bhre", "produits_sanguins", "dispositif_implantable")


def classer_lignes(lignes):
    """Classer plusieurs (section, ligne) en un seul appel, au lieu de deux appels par ligne."""
    def choix(section, ligne):
        permises = [r for r in [*CHAMPS, "synthese", "prescription", "autre"]
                    if r not in EXCLUES[section]
                    and (r != "prescription" or POUR_LA_SORTIE.search(ligne))
                    and (r not in A_JUSTIFIER or re.search(INDICES[r], ligne, re.I))]
        return {"type": "string", "enum": permises}

    rubriques = []
    for i in range(0, len(lignes), LIGNES_PAR_APPEL):
        groupe = lignes[i:i + LIGNES_PAR_APPEL]
        numeros = [str(n) for n in range(1, len(groupe) + 1)]
        reponse = demander_qwen(CONSIGNE_CLASSEMENT,
                                "\n".join(f"{n}. {x}" for n, (_, x) in zip(numeros, groupe)),
                                objet({n: choix(*x) for n, x in zip(numeros, groupe)}))
        reponse = reponse if isinstance(reponse, dict) else {}
        rubriques += [reponse.get(n, "autre") for n in numeros]
    return rubriques


CONSIGNE_MEDICAMENTS = (
    "Voici les lignes numérotées d'une ordonnance de sortie. Relève chaque médicament ou "
    "complément nutritionnel NOMMÉ, avec le numéro de sa ligne. Nom = nom seul, copié "
    "exactement, sans dosage ni fréquence. Une ligne peut en contenir plusieurs. "
    "Si une classe est suivie de noms (« antibiotique : X, Y »), relève X et Y. "
    "Ne relève pas les classes sans nom (« antalgiques », « collyre habituel »), les soins, "
    "les pansements, les dispositifs ni les rendez-vous. Aucun médicament : liste vide."
)


def prescriptions_des_lignes(lignes):
    """Lire une ordonnance : renvoie (prescriptions, lignes à relire)."""
    if not lignes:
        return [], []
    numeros = list(range(1, len(lignes) + 1))
    schema = objet({"medicaments": {"type": "array", "items": objet({
        "ligne": {"type": "integer", "enum": numeros}, "nom": texte})}})
    reponse = demander_qwen(CONSIGNE_MEDICAMENTS,
                            "\n".join(f"{n}. {x}" for n, x in zip(numeros, lignes)), schema)
    trouves = reponse.get("medicaments", []) if isinstance(reponse, dict) else []
    prescriptions, a_relire = [], []
    for numero, ligne in zip(numeros, lignes):
        verifies = [verifier_prescription({"produit": m.get("nom")}, ligne)
                    for m in trouves if m.get("ligne") == numero]
        noms = [rx["produit"] for rx in verifies if rx]
        retenues, doutes = rattacher(ligne, noms)
        prescriptions += retenues
        if not retenues or doutes:
            a_relire.append(ligne)
    return prescriptions, a_relire


# Une intolérance à un produit se déclare comme une allergie ; pas celle au glucose ni à l'effort.
INTOLERANCE = re.compile(r"\bintoléran\w*\b(?!\s+(?:au glucose|aux? hydrates|à l['’]effort|digestive))", re.I)


def structurer_compte_rendu(lignes):
    """Lire un compte rendu écrit avec des titres : la section donne déjà la rubrique."""
    resultat = {"synthese": None, "allergies": [], "prescriptions": [],
                "champs": {}, "a_relire": [], "alertes": []}
    classees = []      # (position, rubrique, ligne), pour garder l'ordre du texte
    a_classer = []     # lignes sans rubrique évidente, confiées à Qwen
    for i, (section, ligne) in enumerate(lignes):
        prevue = bool(RENDEZ_VOUS.search(ligne))
        soin = bool(SOIN.search(ligne)) and not DOSAGE.search(ligne)
        garde = orientation_prudente(ligne)
        if section == "motif" and garde == "planification_soins":
            garde = None  # « Tumorectomie programmée » sous le titre Motif : la raison du séjour
        if antecedent(ligne) or (section in ("motif", "examens", "conclusion", "sortie", "allergies") and garde):
            rubrique = garde
        elif section not in ("sortie", "conclusion", "mode_vie") and (
                re.search(INDICE_ALLERGIE, ligne, re.I) or INTOLERANCE.search(ligne)):
            rubrique = "a_relire" if ANTECEDENT_FAMILIAL.search(ligne) else "allergie"
        elif section == "allergies":
            rubrique = "allergie"
        elif section in ("motif", "traitement_habituel"):
            rubrique = section
        elif section == "sortie":
            rubrique = ("planification_soins" if soin or (prevue and not DOSAGE.search(ligne))
                        else "a_relire" if NEGATION_RX.search(ligne) else "prescription")
        elif section == "conclusion":
            rubrique = "planification_soins" if re.match(
                r"(?:consultation|rendez-vous|rdv|reprise du suivi|suivi)\b", ligne, re.I) else "synthese"
        elif section == "examens":
            rubrique = "actes_examens"
        elif section == "suivi":
            rubrique = "planification_soins"
        elif section == "consignes":
            rubrique = "planification_soins" if prevue else "surveillance_contacts"
        elif section in ("histoire", "evolution"):
            # « Mastectomie sans curage » reste un acte réalisé : juger la phrase sans cette partie.
            sans_partie_niee = re.sub(r"\bsans\s+" + INDICES["actes_examens"], " ", ligne, flags=re.I)
            rubrique = orientation_prudente(sans_partie_niee)
            if not rubrique:
                a_classer.append((i, section, ligne))
                continue
        else:  # en-tête, antécédents, mode de vie, signature : pas de rubrique dans la lettre
            rubrique = "a_relire"
        classees.append((i, rubrique, ligne))
    rubriques = classer_lignes([(section, ligne) for _, section, ligne in a_classer])
    classees += [(i, r, ligne) for (i, _, ligne), r in zip(a_classer, rubriques)]

    synthese, ordonnance = [], []
    for _, rubrique, ligne in sorted(classees):
        if rubrique == "allergie":
            resultat["allergies"].append(ligne)
        elif rubrique == "synthese":
            synthese.append(ligne)
        elif rubrique == "prescription":
            ordonnance.append(ligne)
        elif rubrique in CHAMPS:
            resultat["champs"].setdefault(CHAMPS[rubrique], []).append(ligne)
        else:
            resultat["a_relire"].append(ligne)
    resultat["prescriptions"], a_relire = prescriptions_des_lignes(ordonnance)
    resultat["a_relire"] = list(dict.fromkeys(resultat["a_relire"] + a_relire))
    resultat["synthese"] = "\n".join(synthese) or None
    return resultat


class SourceInvalide(ValueError):
    """Proposition non justifiée par la transcription."""


def verifier_sources(transcription, resultat):
    """Bloquer une proposition sans citation avant tout envoi à la maquette."""
    citations = (resultat["allergies"] + resultat["a_relire"] +
                 (resultat["synthese"] or "").splitlines() +
                 [p for valeurs in resultat["champs"].values() for p in valeurs])
    for rx in resultat["prescriptions"]:
        source = rx["source"]
        citations.append(source)
        if not contient_terme(source, rx["produit"]):
            raise SourceInvalide("Produit absent de la citation. Relire la transcription.")
        # Une durée normalisée peut être écrite en chiffres ou en lettres.
        # Les valeurs sont déjà attribuées par segment dans rattacher().
        tokens = re.findall(r"\w+|[.,/]", source.casefold())
        for etape in [rx, *rx.get("paliers", [])]:
            if etape.get("duree_jours") or etape.get("duree_texte"):
                attendue = (etape.get("duree_jours"), etape.get("duree_texte"))
                preuves = [lire_duree(partie)[:2] for partie in re.split(r"\bpuis\b|[,;\n]|\bet\b", source, flags=re.I)]
                preuves.append(lire_duree(source)[:2])
                if attendue not in preuves:
                    # Plusieurs produits peuvent porter des durées différentes.
                    from regles import DUREE
                    if not any(lire_duree(m.group())[:2] == attendue for m in DUREE.finditer(source)):
                        raise SourceInvalide("Durée non retrouvée dans la dictée.")
            for cle in ("dose", "quantite", "voie", "rythme", "condition", "date_fin"):
                valeur = etape.get(cle)
                if not valeur:
                    continue
                # Le rythme peut être discontinu après retrait de la quantité.
                mots = re.findall(r"\w+|[.,/]", valeur.casefold())
                suite = iter(tokens)
                if not all(m in suite for m in mots):
                    raise SourceInvalide("Valeur de prescription sans passage source. Vérifier la dictée.")
    if any(not c.strip() or c not in transcription for c in citations):
        raise SourceInvalide("Passage absent de la transcription. Vérifier la source avant validation.")


def structurer(transcription):
    """Point d'entrée : compte rendu avec titres, ou dictée libre, puis contrôles communs."""
    lignes = sections(transcription)
    resultat = structurer_compte_rendu(lignes) if lignes else structurer_dictee(transcription)
    verifier_sources(transcription, resultat)
    resultat["statut_allergies"], resultat["allergies_detail"] = bilan_allergies(resultat["allergies"])
    resultat["alertes"] = chercher_alertes(resultat)
    for passage in resultat["a_relire"]:
        if antecedent(passage) or orientation_prudente(passage) == "a_relire":
            resultat["alertes"].append({"type": "incertain", "sources": [passage],
                "message": "Antécédent ou histoire familiale à distinguer du séjour." if antecedent(passage)
                else "Contexte, négation ou incertitude à vérifier avant classement."})
    resultat.update(lire_suivi(resultat))
    if any(not s.get("source") or s["source"] not in transcription for s in resultat["suivi"]):
        raise SourceInvalide("Source du suivi introuvable dans la transcription.")
    resultat["suivi"] = [s for s in resultat["suivi"] if s["source"] in transcription
                          and not any(s["source"] in p and orientation_prudente(p) == "a_relire"
                                      for p in resultat["a_relire"])]
    return resultat


def structurer_dictee(transcription):
    resultat = {"synthese": None, "allergies": [], "prescriptions": [],
                "champs": {}, "a_relire": [], "alertes": []}
    synthese = []
    # Une seule boucle conserve aussi l'ordre des mentions répétées.
    for passage in passages_dictee(transcription):
        orientation = orientation_prudente(passage)
        if orientation == "a_relire":
            resultat["a_relire"].append(passage)
            continue
        if orientation:
            resultat["champs"].setdefault(CHAMPS[orientation], []).append(passage)
            continue
        if est_posologie(passage):
            # Sans nom de médicament : à relire, sauf rattachement par la fonction finale.
            resultat["a_relire"].append(passage)
            continue
        multiples, doutes = prescriptions_demo_multiples(passage)
        if multiples:
            resultat["prescriptions"].extend(multiples)
            if doutes:
                resultat["a_relire"].append(passage)
            continue
        if re.fullmatch(
            r"(?:les )?suites (?:post)?opératoires (?:ont été |sont )?simples"
            r"(?:[, ]+la patiente (?:rentre|retourne) à domicile(?: aujourd['’]hui| ce jour)?)?[.!]?",
            passage, re.I,
        ):
            synthese.append(passage)
            continue
        match = RX_DEMO.fullmatch(passage)
        if match:
            resultat["prescriptions"].append({
                "produit": match["produit"], "dose": None, "quantite": None,
                "rythme": match["rythme"], "voie": None, "condition": None,
                "duree_jours": jours_demo(match), "source": passage,
            })
            continue

        explicite = rubrique_explicite(passage)
        # La virgule de « Pour la sortie, je prescris… » ne sépare pas deux sujets.
        corps = re.sub(r"^\s*(?:à|a|pour) la sortie\s*,", "", passage, flags=re.I)
        melange_possible = bool(re.search(r"[,;]|\b(?:et|puis)\b", corps, re.I))
        # Deux sujets d'une même discussion à venir ne sont pas des actes réalisés.
        if explicite == "prescription" and re.search(r"\bpuis\b", passage, re.I) and not re.search(INDICE_ALLERGIE, passage, re.I):
            # Conserver le changement de dosage dans son contexte, sans tronçon isolé.
            melange_possible = False
        if explicite == "planification_soins" and SUIVI_FUTUR.match(passage):
            melange_possible = bool(re.search(r";|\bpuis\b|\bet\b(?!\s+sur\b)|,\s*(?:je|nous|elle|il)\b",
                                              passage, re.I))
        faits = (extraire_faits(passage) if explicite in (None, "a_relire") or melange_possible
                 else [(explicite, passage)])
        # Une question ciblée repère aussi les réactions exprimées sans le mot « allergie ».
        if explicite in (None, "a_relire") and not any(r == "allergie" for r, _ in faits):
            if INDICE_REACTION.search(passage) and confirmer_allergie(passage):
                # Le passage entier est conservé : ne pas répéter la réaction dans la synthèse.
                faits = [f for f in faits if f[0] not in ("synthese", "motif", "evenement_indesirable")]
                faits.append(("allergie", passage))
        if explicite not in (None, "a_relire") and not any(r == explicite for r, _ in faits):
            faits.append((explicite, passage))
        # Une seule citation partielle ne doit pas faire disparaître le reste du passage.
        if len(faits) == 1:
            faits = [(faits[0][0], passage)]
        elif explicite not in (None, "a_relire"):
            faits = [(rubrique, passage if rubrique == explicite else citation)
                     for rubrique, citation in faits]
            # Trois médicaments dans une phrase donnent trois faits, mais un seul passage à lire.
            faits = list(dict.fromkeys(faits))
        if not faits:
            resultat["a_relire"].append(passage)
            continue
        if explicite == "a_relire" and len({rubrique for rubrique, _ in faits}) < 2:
            resultat["a_relire"].append(passage)
            continue
        for rubrique, citation in faits:
            if (rubrique in ("allergie", "traitement_habituel")
                    and re.search(INDICE_ALLERGIE, citation, re.I)
                    and re.search(r"\btraitement habituel\b", citation, re.I)):
                resultat["a_relire"].append(citation)
                continue
            if (rubrique == "traitement_habituel"
                    and re.search(r"\bprescri\w*|\bà la sortie\b", citation, re.I)
                    and not re.search(r"\b(?:avant|habituel\w*|prenait|prend déjà)\b", citation, re.I)):
                resultat["a_relire"].append(citation)
                continue
            if rubrique == "allergie":
                if confirmer_allergie(citation):
                    resultat["allergies"].append(citation)
                    # Une citation tronquée ne doit pas masquer un doute ou une négation.
                    nuances = r"\b(?:possible|probable|suspect\w*|doute|incertain\w*|aurait|sans certitude|aucun\w*|sans|pas d['’])\b|à confirmer"
                    if re.search(nuances, passage, re.I) and not re.search(nuances, citation, re.I):
                        resultat["a_relire"].append(passage)
                else:
                    resultat["a_relire"].append(citation)
            elif (rubrique == "evenement_indesirable"
                  and any(r == "allergie" for r, _ in faits)
                  and re.search(r"\b(?:rapporte|signale|autrefois|antérieur\w*)\b", citation, re.I)):
                continue
            elif rubrique == "synthese":
                synthese.append(citation)
            elif rubrique in CHAMPS:
                resultat["champs"].setdefault(CHAMPS[rubrique], []).append(citation)
            elif rubrique == "prescription":
                if NEGATION_RX.search(passage):
                    resultat["a_relire"].append(passage)
                    continue
                retenues, a_relire = extraire_prescriptions_libres(citation)
                resultat["prescriptions"].extend(retenues)
                if a_relire:
                    resultat["a_relire"].append(citation)
    resultat["a_relire"] = list(dict.fromkeys(resultat["a_relire"]))
    resultat["synthese"] = "\n".join(synthese) or None
    completer_prescriptions_contextuelles(transcription, resultat)
    return resultat


if __name__ == "__main__":
    print("Extraction de la dictée fictive en cours...", flush=True)
    print(json.dumps(structurer(TEXTE), ensure_ascii=False, indent=2))
