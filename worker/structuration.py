import json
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
    "duree_jours": {"type": ["integer", "null"]},
    "rythme": {"type": ["string", "null"]},
    "source": texte,
})
schema_classement = objet({
    "rubriques": {
        "type": "array",
        "items": {
            "type": "string",
            "enum": ["synthese", "allergie", "prescription", "a_relire",
                     "motif", "actes_examens", "traitement_habituel",
                     "planification_soins", "surveillance_contacts",
                     "evenement_indesirable", "portage_bmr_bhre",
                     "produits_sanguins", "dispositif_implantable"],
        },
    }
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

# Les indices explicites l'emportent sur le classement du modèle. Une phrase
# qui touche plusieurs rubriques reste à relire au lieu d'être dupliquée.
INDICES = {
    "synthese": r"\b(?:suites (?:post)?opératoires|rentre à domicile|retour à domicile|douleur (?:est )?contrôlée)\b",
    "motif": r"\b(?:motif|lésion|tumeur)\b",
    "actes_examens": r"\b(?:tumorectomie|intervention réalisée|anatomopatholog\w*|examen\w*)\b",
    "traitement_habituel": r"\b(?:habituellement|traitement habituel|traitement de fond)\b",
    "planification_soins": r"\b(?:pansement|consultation|rendez-vous|suivi prévu)\b",
    "surveillance_contacts": r"\b(?:en cas de|joindre|contacter le service|numéro de contact)\b",
    "evenement_indesirable": r"\b(?:événement indésirable|incident)\b",
    "portage_bmr_bhre": r"\b(?:BMR|BHRe|portage)\b",
    "produits_sanguins": r"\b(?:produit\w* sanguin\w*|transfusion)\b",
    "dispositif_implantable": r"\b(?:dispositif implantable|implant\w*|prothèse)\b",
}


def rubrique_explicite(passage):
    if re.match(r"\s*je dicte\b", passage, re.I):
        return "a_relire"
    if re.search(r"\ballerg\w*", passage, re.I):
        return "allergie"
    indices = [nom for nom, motif in INDICES.items()
               if re.search(motif, passage, re.I)]
    if len(indices) > 1:
        return "a_relire"
    return indices[0] if indices else None

schema_prescriptions = objet({
    "prescriptions": {"type": "array", "items": prescription}
})


def demander_qwen(consigne, contenu, format_sortie):
    corps = {
        "model": "qwen2.5:3b",
        "stream": False,
        "format": format_sortie,
        "options": {"temperature": 0, "num_ctx": 2048},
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


JOURS = "un deux trois quatre cinq six sept huit neuf dix".split()
DUREE = r"(?P<nombre>[1-9]\d*|" + "|".join(JOURS) + r")\s+jours?"
RX_DEMO = re.compile(
    r"(?:à la sortie\s*[:,]?\s*)?(?P<produit>produit (?:fictif )?[a-z])"
    r"(?:\s+(?P<rythme>le matin|le soir|à midi))?(?:\s+pendant\s+" + DUREE + r")?[.!]?",
    re.I,
)


def passages_dictee(texte):
    # Conserver les virgules internes, notamment « possible, à confirmer ».
    frontiere = (
        r"(?<=[.!?])\s+|[;\n]+|"
        r"\s+(?=à la sortie\s*[:,]?\s+produit\b)|"
        r"(?:,\s*|\s+et\s+)(?=produit\s+(?:fictif\s+)?[a-z]\b)|"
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
            if re.search(r"\b(allerg\w*|sans|aucun\w*|pas|arrêt\w*|suspend\w*)\b", precedent, re.I):
                continue
            if precedent.strip():
                passages.append(precedent.strip())
            debut = limite.end()
        if phrase[debut:].strip():
            passages.append(phrase[debut:].strip())
    return passages


def structurer(transcription):
    resultat = {"synthese": None, "allergies": [], "prescriptions": [],
                "champs": {}, "a_relire": [], "alertes": []}
    synthese = []
    libres = []
    for passage in passages_dictee(transcription):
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
                "produit": match["produit"], "rythme": match["rythme"],
                "duree_jours": duree, "source": passage,
            })
        else:
            libres.append(passage)

    if libres:
        classement = demander_qwen(
            "Pour chaque extrait, donne une rubrique dans le même ordre. "
            "synthese : suites opératoires ou retour à domicile ; "
            "allergie : mention, doute ou négation d'allergie ; "
            "prescription : traitement prescrit à la sortie. "
            "Les autres rubriques correspondent exactement à leur nom : motif, actes_examens, "
            "traitement_habituel, planification_soins, surveillance_contacts, "
            "evenement_indesirable, portage_bmr_bhre, produits_sanguins, "
            "dispositif_implantable. Utilise a_relire pour une phrase ambiguë, "
            "qui mélange plusieurs rubriques ou ne concerne pas ces rubriques. "
            "N'assimile jamais un traitement habituel à une prescription de sortie.",
            json.dumps(libres, ensure_ascii=False), schema_classement,
        )
        rubriques = classement.get("rubriques", [])
        if len(rubriques) != len(libres):
            rubriques = ["a_relire"] * len(libres)
        for passage, rubrique in zip(libres, rubriques):
            explicite = rubrique_explicite(passage)
            if explicite:
                rubrique = explicite
            allergie = re.search(r"\ballerg\w*", passage, re.I)
            if allergie and re.search(r"\b(prescri\w*|pendant|suites|sortie)\b", passage, re.I):
                rubrique = "a_relire"
            if rubrique == "allergie":
                resultat["allergies"].append(passage)
            elif rubrique == "synthese":
                synthese.append(passage)
            elif rubrique in CHAMPS:
                resultat["champs"].setdefault(CHAMPS[rubrique], []).append(passage)
            elif rubrique == "prescription":
                extraction = demander_qwen(
                    "Extrais uniquement les produits prescrits. Copie leur nom et "
                    "leur citation exacte. Rythme et durée absents valent null.",
                    passage, schema_prescriptions,
                )
                for rx in extraction["prescriptions"]:
                    nom, source = rx["produit"].strip(), rx["source"].strip()
                    if len(nom) > 1 and source in passage and nom.casefold() in source.casefold():
                        resultat["prescriptions"].append(rx)
                # Garder le contexte des posologies libres pour le médecin.
                resultat["a_relire"].append(passage)
            else:
                resultat["a_relire"].append(passage)
    resultat["synthese"] = "\n".join(synthese) or None
    return resultat


if __name__ == "__main__":
    print("Extraction de la dictée fictive en cours...", flush=True)
    print(json.dumps(structurer(TEXTE), ensure_ascii=False, indent=2))
