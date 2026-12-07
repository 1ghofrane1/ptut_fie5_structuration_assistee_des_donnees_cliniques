"""Recette reproductible de la structuration avec le vrai modèle Ollama local.

Lancement depuis la racine : python tests/evaluer_structuration_ollama.py
"""

import json
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE / "worker"))
from structuration import structurer


def verifier(cas, resultat):
    erreurs = []
    texte = cas["texte"]
    champs = resultat["champs"]
    if set(champs) != set(cas["champs"]):
        erreurs.append(f"rubriques : {list(champs)}")
    if bool(resultat["synthese"]) != cas["synthese"]:
        erreurs.append("synthèse présente/absente")
    if len(resultat["allergies"]) != cas["allergies"]:
        erreurs.append(f"allergies : {len(resultat['allergies'])}")
    prescriptions = [(rx["produit"].casefold(), rx["duree_jours"])
                     for rx in resultat["prescriptions"]]
    attendues = [(nom.casefold(), jours) for nom, jours in cas["prescriptions"]]
    if prescriptions != attendues:
        erreurs.append(f"prescriptions : {prescriptions}")
    for rx, details in zip(resultat["prescriptions"], cas.get("details_prescriptions", [])):
        for champ, attendu in details.items():
            if rx.get(champ) != attendu:
                erreurs.append(f"{rx['produit']} : {champ}={rx.get(champ)!r}, attendu {attendu!r}")
    if len(resultat["a_relire"]) != cas["a_relire"]:
        erreurs.append(f"à relire : {len(resultat['a_relire'])}")
    sources = (resultat["allergies"] + resultat["a_relire"]
               + [p for passages in champs.values() for p in passages]
               + [rx["source"] for rx in resultat["prescriptions"]])
    if resultat["synthese"]:
        sources.extend(resultat["synthese"].split("\n"))
    if any(source not in texte for source in sources):
        erreurs.append("proposition sans citation exacte dans la dictée")
    return erreurs


def main():
    chemin = Path(sys.argv[1]) if len(sys.argv) > 1 else RACINE / "tests/dictee/cas_structuration.json"
    corpus = json.loads(chemin
                        .read_text(encoding="utf-8"))
    echecs = 0
    for cas in corpus:
        try:
            erreurs = verifier(cas, structurer(cas["texte"]))
        except Exception as exc:
            erreurs = [f"exception : {exc}"]
        if erreurs:
            echecs += 1
        print(f"{'ECHEC' if erreurs else 'OK'} {cas['nom']}"
              + (" — " + "; ".join(erreurs) if erreurs else ""), flush=True)
    print(f"Résultat : {len(corpus) - echecs}/{len(corpus)} cas conformes aux attentes")
    return 1 if echecs else 0


if __name__ == "__main__":
    raise SystemExit(main())
