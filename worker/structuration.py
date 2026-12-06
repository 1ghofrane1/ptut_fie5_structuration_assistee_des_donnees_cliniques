import json
from urllib.request import Request, urlopen

TEXTE = "Les suites opératoires ont été simples, la patiente rentre à domicile aujourd'hui à la sortie produit A pendant 7 jours et produit B le soir."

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
schema = objet({
    "synthese": {"type": ["string", "null"]},
    "prescriptions": {"type": "array", "items": prescription},
})

def structurer(transcription):
    consigne = (
        "Extrais uniquement les faits explicites de la dictée. "
        "Dans synthese, recopie les propositions sur les suites opératoires et le retour à domicile, même sans intitulé. Utilise null seulement si aucun élément de séjour. "
        "Pour chaque prescription, copie le produit, son rythme si indiqué et "
        "dans source uniquement le court extrait continu consacré à ce produit, du nom du produit à sa dernière précision. Convertis les jours en entier. "
        "Une durée ou un rythme non dicté vaut null. Ne transfère aucune valeur "
        "entre produits. Sans prescription, renvoie une liste vide."
    )
    corps = {
        "model": "qwen2.5:3b", "stream": False, "format": schema,
        "options": {"temperature": 0, "num_ctx": 2048},
        "messages": [
            {"role": "system", "content": consigne},
            {"role": "user", "content": transcription},
        ],
    }
    requete = Request("http://127.0.0.1:11434/api/chat",
                      data=json.dumps(corps).encode(),
                      headers={"Content-Type": "application/json"})
    with urlopen(requete, timeout=180) as reponse:
        proposition = json.loads(json.load(reponse)["message"]["content"])
    alertes = []
    if not proposition["synthese"] or proposition["synthese"] not in transcription:
        alertes.append("Synthèse absente ou reformulée : relire la dictée.")
    for ligne in proposition["prescriptions"]:
        if not ligne["source"] or ligne["source"] not in transcription:
            alertes.append(f"{ligne['produit']} : citation source à vérifier.")
    proposition["alertes"] = alertes
    return proposition

if __name__ == "__main__":
    print("Extraction de la dictée fictive en cours...", flush=True)
    print(json.dumps(structurer(TEXTE), ensure_ascii=False, indent=2))
