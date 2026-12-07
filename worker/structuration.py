import json
import os
import re
from urllib.request import Request, urlopen

TEXTE = (
    "Les suites opératoires ont été simples. "
    "La patiente signale une possible allergie au produit C, à confirmer. "
    "À la sortie, produit A pendant 7 jours."
)
def objet(champs):
    return {"type": "object", "properties": champs, "required": list(champs),
            "additionalProperties": False}

texte = {"type": "string"}
prescription = objet({
    "produit": texte,
    "dose": {"type": ["string", "null"]},
    "duree_jours": {"type": ["integer", "null"]},
    "rythme": {"type": ["string", "null"]},
    "voie": {"type": ["string", "null"]},
    "condition": {"type": ["string", "null"]},
    "source": texte,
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


def rubrique_explicite(passage):
    if re.match(r"\s*je dicte\b", passage, re.I):
        return "a_relire"
    allergie = bool(re.search(INDICE_ALLERGIE, passage, re.I))
    indices = [nom for nom, motif in INDICES.items()
               if re.search(motif, passage, re.I)]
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
    "dose": {"type": ["string", "null"]},
    "rythme": {"type": ["string", "null"]},
    "voie": {"type": ["string", "null"]},
    "duree": {"type": ["string", "null"]},
    "condition": {"type": ["string", "null"]},
})


def demander_qwen(consigne, contenu, format_sortie):
    corps = {
        "model": os.environ.get("FYRSTAIN_OLLAMA_MODEL", "qwen2.5:7b"),
        "stream": False,
        "format": format_sortie,
        "options": {"temperature": 0, "num_ctx": 4096},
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
        return json.loads(json.load(reponse)["message"]["content"])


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
    'Ne crée aucun fait absent. Une phrase purement introductive donne faits=[].'
)


def extraire_faits(passage):
    """Propositions libres du modèle, conservées seulement avec une citation exacte."""
    reponse = demander_qwen(CONSIGNE_FAITS, passage, "json")
    faits = reponse.get("faits", []) if isinstance(reponse, dict) else []
    valides = []
    for fait in faits if isinstance(faits, list) else []:
        if not isinstance(fait, dict):
            continue
        rubrique, citation = fait.get("rubrique"), fait.get("citation")
        if (isinstance(rubrique, str)
                and rubrique in {*CHAMPS, "synthese", "allergie", "prescription"}
                and isinstance(citation, str) and citation.strip()
                and citation.strip() in passage):
            proposition = (rubrique, citation.strip())
            if proposition not in valides:
                valides.append(proposition)
    return valides


def confirmer_allergie(citation):
    if re.search(INDICE_ALLERGIE, citation, re.I):
        return True
    reponse = demander_qwen(
        'La phrase exprime-t-elle explicitement une allergie, intolérance ou réaction '
        'possiblement due à une substance ? Réponds uniquement en JSON {"oui": true/false}. '
        'Une lésion mammaire ou un traitement sans réaction ne sont pas une allergie. '
        'Un doute sur le lien avec un produit compte comme oui.',
        citation, 'json',
    )
    return isinstance(reponse, dict) and reponse.get('oui') is True


JOURS = "un deux trois quatre cinq six sept huit neuf dix".split()
DUREE = r"(?P<nombre>[1-9]\d*|" + "|".join(JOURS) + r")\s+jours?"
DOSE = re.compile(
    r"\b(?:\d+(?:[,.]\d+)?|un|une|deux|trois|quatre|cinq)\s+"
    r"(?:comprimés?|gélules?|sachets?|ampoules?|grammes?|milligrammes?|mg|g|ml)\b",
    re.I,
)
RX_DEMO = re.compile(
    r"(?:[àa] la sortie\s*[:,]?\s*)?(?:le\s+)?(?P<produit>produit (?:fictif )?[a-z])"
    r"(?:\s*,?\s*(?P<rythme>le matin|le soir|à midi))?"
    r"(?:\s*,?\s*pendant\s+" + DUREE + r")?[.!]?",
    re.I,
)


def prescriptions_demo_multiples(passage):
    """Séparer les produits fictifs coordonnés sans partager leurs durées."""
    if rubrique_explicite(passage) != "prescription":
        return None
    morceaux = re.split(r"\s+et\s+(?=(?:le\s+)?produit\s+(?:fictif\s+)?[a-z]\b)",
                        passage, flags=re.I)
    if len(morceaux) < 2:
        return None
    propositions = []
    for morceau in morceaux:
        source = morceau.strip(" ,")
        match = RX_DEMO.search(source)
        if not match:
            return None
        propositions.append({
            "produit": match["produit"], "dose": None,
            "rythme": match["rythme"], "voie": None, "condition": None,
            "duree_jours": duree_dictee(source), "source": source,
        })
    # Une durée placée après le dernier produit peut qualifier toute la liste.
    if any(rx["duree_jours"] is None for rx in propositions[:-1]):
        if propositions[-1]["duree_jours"] is not None:
            for rx in propositions:
                rx["duree_jours"] = None
    return propositions


def duree_dictee(source):
    match = re.search(r"\b(?:pendant|durant|pour|sur|durée\s*(?:de|:)?)\s*" + DUREE, source, re.I)
    if not match:
        return None
    nombre = match["nombre"].lower()
    jours = int(nombre) if nombre.isdigit() else JOURS.index(nombre) + 1
    return jours if jours <= 2147483647 else None


def verifier_prescription(proposition, passage, source_complete=False):
    """Ne garder que les champs appuyés par la citation dictée."""
    if not isinstance(proposition, dict):
        return None
    source = proposition.get("source")
    produit = proposition.get("produit")
    if not isinstance(produit, str):
        return None
    produit = produit.strip()
    if len(produit) == 1:
        nom_fictif = re.search(r"\bproduit\s+(?:fictif\s+)?" + re.escape(produit) + r"\b",
                                passage, re.I)
        if nom_fictif:
            produit = nom_fictif.group()
    if len(produit) < 2 or produit.casefold() not in passage.casefold():
        return None
    # Une citation tronquée par le modèle est remplacée par le passage original.
    source = source.strip() if isinstance(source, str) else ""
    if source_complete or not source or source not in passage or produit.casefold() not in source.casefold():
        source = passage
    prescription_verifiee = {"source": source, "produit": produit,
                              "duree_jours": duree_dictee(source)}
    for champ in ("dose", "rythme", "voie", "condition"):
        valeur = proposition.get(champ)
        prescription_verifiee[champ] = (valeur.strip() if isinstance(valeur, str)
                                        and valeur.strip().casefold() in source.casefold() else None)
    return prescription_verifiee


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


def extraire_prescriptions_libres(passage):
    extraction = demander_qwen(
        "Extrais uniquement les médicaments prescrits à la sortie. "
        "Pour chaque prescription, source = citation originale exacte. "
        "Chaque autre champ texte doit être copié exactement de la phrase, sans paraphrase. "
        "Produit = nom seul ; dose = quantité et unité ; rythme = fréquence ; "
        "voie = voie d'administration ; condition = indication 'si besoin'. "
        "Toute information absente vaut null. Durée en jours absente vaut null. "
        "Ne déduis jamais une durée d'une autre prescription ni du contexte.",
        passage, schema_prescriptions,
    )
    candidats = extraction.get("prescriptions", []) if isinstance(extraction, dict) else []
    if not isinstance(candidats, list):
        candidats = []
    retenues = [verifier_prescription(rx, passage, len(candidats) == 1)
                for rx in candidats]
    retenues = [rx for rx in retenues if rx]
    if re.search(r"\bet\b", passage, re.I):
        for rx in retenues:
            rx["duree_jours"] = None
    if len(retenues) > 1:
        for rx in retenues:
            if sum(autre["produit"].casefold() in rx["source"].casefold()
                   for autre in retenues) > 1:
                rx["duree_jours"] = None
    a_relire = (not retenues or len(retenues) > 1
                or bool(re.search(r"\bet\b", passage, re.I))
                or any(rx["duree_jours"] is None
                       and re.search(r"\b(?:pendant|durée)\b", rx["source"], re.I)
                       for rx in retenues))
    return retenues, a_relire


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
        reponse = demander_qwen(
            "Tu vérifies si les phrases APRÈS une prescription décrivent les prises de CE médicament. "
            "Réponds meme_prescription uniquement si le lien est explicite ou non ambigu. "
            "Un pronom comme « le », « en » ou « ce traitement » peut désigner le dernier "
            "médicament prescrit lorsqu'il n'y a qu'un seul candidat. "
            "S'il y a plusieurs médicaments possibles, réponds ambigu. Sinon réponds sans_lien. "
            "Pour meme_prescription, copie exactement les extraits qui donnent dose, rythme, "
            "voie, durée et condition. N'infère rien ; les champs absents valent null. "
            "La durée doit citer aussi son unité et son éventuelle préposition. "
            "N'extrais aucun attribut d'un autre médicament ou d'une autre rubrique.",
            json.dumps({"prescription": rx["source"], "suite": suite}, ensure_ascii=False),
            schema_lien_prescription,
        )
        if not isinstance(reponse, dict) or reponse.get("relation") != "meme_prescription":
            continue
        preuves = {}
        for champ in ("dose", "rythme", "voie", "duree", "condition"):
            valeur = reponse.get(champ)
            if isinstance(valeur, str) and valeur.strip() and valeur.strip() in suite:
                preuves[champ] = valeur.strip()
        # Le modèle décide du rattachement ; les valeurs explicites se relisent dans
        # la dictée, même si sa citation JSON omet « pendant » ou la dose.
        dose = DOSE.search(suite)
        if dose and "dose" not in preuves:
            preuves["dose"] = dose.group()
        rythme = re.search(r"\b(?:chaque matin|chaque soir|le matin|le soir|à midi|"
                           r"\w+ fois par jour|matin et soir)\b", suite, re.I)
        if rythme and "rythme" not in preuves:
            preuves["rythme"] = rythme.group()
        duree = duree_dictee(suite)
        if re.search(DUREE, suite, re.I) and duree is None:
            continue
        if not preuves and duree is None:
            continue
        for champ in ("dose", "rythme", "voie", "condition"):
            if champ in preuves and not rx.get(champ):
                rx[champ] = preuves[champ]
        if duree is not None and rx["duree_jours"] is None:
            rx["duree_jours"] = duree
        rx["source"] = contexte
        autre_rubrique = (re.search(INDICE_ALLERGIE, suite, re.I)
                          or any(re.search(motif, suite, re.I) for motif in INDICES.values()))
        if not autre_rubrique:
            for j in voisins:
                if passages[j] in resultat["a_relire"]:
                    resultat["a_relire"].remove(passages[j])


def structurer(transcription):
    resultat = {"synthese": None, "allergies": [], "prescriptions": [],
                "champs": {}, "a_relire": [], "alertes": []}
    synthese = []
    libres = []
    for passage in passages_dictee(transcription):
        multiples = prescriptions_demo_multiples(passage)
        if multiples:
            resultat["prescriptions"].extend(multiples)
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
            nombre = match["nombre"]
            duree = None
            if nombre:
                duree = int(nombre) if nombre.isdigit() else JOURS.index(nombre.lower()) + 1
            resultat["prescriptions"].append({
                "produit": match["produit"], "dose": None,
                "rythme": match["rythme"], "voie": None, "condition": None,
                "duree_jours": duree, "source": passage,
            })
        else:
            libres.append(passage)

    for passage in libres:
        explicite = rubrique_explicite(passage)
        melange_possible = bool(re.search(r"[,;]|\b(?:et|puis)\b", passage, re.I))
        faits = (extraire_faits(passage) if explicite in (None, "a_relire") or melange_possible
                 else [(explicite, passage)])
        # Une question ciblée repère aussi les réactions exprimées sans le mot « allergie ».
        if explicite in (None, "a_relire") and not any(r == "allergie" for r, _ in faits):
            if confirmer_allergie(passage):
                faits.append(("allergie", passage))
        if explicite not in (None, "a_relire") and not any(r == explicite for r, _ in faits):
            faits.append((explicite, passage))
        # Une seule citation partielle ne doit pas faire disparaître le reste du passage.
        if len(faits) == 1:
            faits = [(faits[0][0], passage)]
        elif explicite not in (None, "a_relire"):
            faits = [(rubrique, passage if rubrique == explicite else citation)
                     for rubrique, citation in faits]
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
