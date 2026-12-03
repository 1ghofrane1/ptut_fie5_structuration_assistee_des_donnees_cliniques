"""Transforme les deux phrases du cas fictif en brouillon pour le moteur SDC."""
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4


RACINE = Path(__file__).resolve().parents[1]
MODELE = RACINE / "tests/populate/brouillon.json"
SORTIE = RACINE / "tests/dictee/brouillon-genere.json"
PHRASE = re.compile(r"Produit ([AB])(?: pendant ([1-9][0-9]*) jours?)?", re.I)


def lire_dictee(texte):
    durees = {}
    for phrase in re.split(r"[.\n]+", texte):
        phrase = " ".join(phrase.split())
        if not phrase:
            continue
        resultat = PHRASE.fullmatch(phrase)
        if not resultat:
            raise ValueError(f"Phrase non reconnue dans ce scénario : {phrase}")
        lettre, jours = resultat.groups()
        produit = "Produit " + lettre.upper()
        if produit in durees:
            raise ValueError(f"{produit} figure deux fois dans la dictée.")
        valeur = int(jours) if jours else None
        if valeur is not None and valeur > 2147483647:
            raise ValueError("Durée hors limite pour le formulaire.")
        durees[produit] = valeur
    if set(durees) != {"Produit A", "Produit B"}:
        raise ValueError("Ce scénario attend une phrase pour le produit A et une pour le produit B.")
    return durees


def creer_brouillon(texte):
    durees = lire_dictee(texte)
    document = json.loads(MODELE.read_text(encoding="utf-8-sig"))
    maintenant = datetime.now(timezone.utc).isoformat(timespec="seconds")
    document["timestamp"] = maintenant
    document["identifier"]["value"] = "dictee-" + str(uuid4())
    composition = document["entry"][0]["resource"]
    composition["date"] = maintenant
    for entree in document["entry"]:
        rx = entree["resource"]
        if rx["resourceType"] != "MedicationRequest":
            continue
        # Le modèle fournit les identités fictives. Seule la dictée fournit les durées.
        rx.pop("dosageInstruction", None)
        jours = durees[rx["medicationCodeableConcept"]["text"]]
        if jours is not None:
            duree = {"value": jours, "unit": "jours", "system": "http://unitsofmeasure.org", "code": "d"}
            rx["dosageInstruction"] = [{"timing": {"repeat": {"boundsDuration": duree}}}]
    return document


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage : python worker/dictee_texte.py tests/dictee/dictee.txt")
    try:
        texte = Path(sys.argv[1]).read_text(encoding="utf-8-sig")
        brouillon = creer_brouillon(texte)
        temporaire = SORTIE.with_suffix(".tmp-" + str(uuid4()))
        temporaire.write_text(json.dumps(brouillon, ensure_ascii=False, indent=2), encoding="utf-8")
        temporaire.replace(SORTIE)
    except (OSError, ValueError) as erreur:
        sys.exit(f"Aucun nouveau brouillon généré. {erreur}")
    print(f"Brouillon généré : {SORTIE}")
