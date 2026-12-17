"""Étape 1 : faire lire les 12 comptes rendus PARHAF par Qwen seul, puis par le worker.

Le worker n'est pas modifié. On enregistre ses réponses et ses temps, sans les corriger.
La notation se fait ensuite avec rapport_worker.py.

    python -B -X utf8 tests/qwen_direct/evaluer_worker.py --nom apres
    python -B -X utf8 tests/qwen_direct/evaluer_worker.py --nom apres --jeu nouveaux

Trois jeux de comptes rendus PARHAF :
- depart : les 12 de la comparaison des modèles, qui ont servi à régler le worker ;
- nouveaux : 10 tirés au sort ensuite, qui ont servi à corriger d'autres erreurs ;
- controle : 8 tirés au sort après la dernière correction. C'est le score à retenir.
"""
import argparse
import hashlib
import json
import os
import sys
from pathlib import Path
from time import perf_counter

import executer
from references import ROOT, SHA, documents

MODELE = "qwen2.5:7b"
WORKER = ROOT.parents[1] / "worker"
RESULTATS = ROOT.parent / "resultats_worker"

sys.path.insert(0, str(WORKER))
os.environ["FYRSTAIN_OLLAMA_MODEL"] = MODELE
import structuration  # noqa: E402


def numeros(jeu):
    nom = "reference.json" if jeu == "depart" else f"reference_{jeu}.json"
    return [int(n) for n in json.loads((ROOT / nom).read_text(encoding="utf8"))]


def dossier_resultats(nom, jeu):
    return RESULTATS / nom if jeu == "depart" else RESULTATS / f"{nom}_{jeu}"


def empreinte_worker():
    # Les fins de ligne Windows ou Linux ne doivent pas changer l'empreinte.
    fichiers = [WORKER / nom for nom in ("structuration.py", "regles.py", "suivi.py")]
    code = "".join(f.read_text(encoding="utf8") for f in fichiers if f.exists())
    return hashlib.sha256(code.encode("utf8")).hexdigest()


def lire_avec_worker(texte):
    """Appeler le worker tel quel, en notant la durée de chaque appel à Qwen."""
    appels = []
    original = structuration.demander_qwen

    def demander_chronometre(*arguments):
        debut = perf_counter()
        try:
            return original(*arguments)
        finally:
            appels.append(round(perf_counter() - debut, 3))

    structuration.demander_qwen = demander_chronometre
    sortie, erreur = None, None
    debut = perf_counter()
    try:
        sortie = structuration.structurer(texte)
    except Exception as e:  # une panne du worker est un résultat à enregistrer
        erreur = f"{type(e).__name__}: {e}"
    finally:
        structuration.demander_qwen = original
    return {"secondes": round(perf_counter() - debut, 3), "appels": appels,
            "erreur": erreur, "sortie": sortie}


def evaluer_worker(dossier, textes):
    dossier.mkdir(parents=True, exist_ok=True)
    info = {m["name"]: m for m in executer.api("tags")["models"]}[MODELE]
    config = {"modele": MODELE, "digest": info["digest"], "archive": SHA,
              "ollama": executer.api("version")["version"], "worker": empreinte_worker()}
    charge = False
    for numero, texte in textes.items():
        fichier = dossier / f"{numero:05d}.json"
        entree = executer.sha(texte)
        if fichier.exists():
            ancien = json.loads(fichier.read_text(encoding="utf8"))
            if ancien["config"] != config or ancien["entree"] != entree:
                raise SystemExit("Le worker ou le modèle a changé : choisir un autre --nom "
                                 "pour ne pas écraser les résultats existants.")
            continue
        if not charge:  # le chargement du modèle ne compte pas dans le temps mesuré
            executer.api("generate", {"model": MODELE, "stream": False,
                                      "options": {"num_ctx": 4096}})
            charge = True
        resultat = lire_avec_worker(texte)
        temporaire = fichier.with_suffix(".tmp")
        temporaire.write_text(json.dumps(
            {"config": config, "document": numero, "entree": entree, **resultat},
            ensure_ascii=False, indent=2), encoding="utf8")
        temporaire.replace(fichier)
        print("worker", numero, resultat["secondes"], "s,", len(resultat["appels"]),
              "appels", resultat["erreur"] or "", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--nom", default="avant", help="nom de la mesure, par exemple avant ou apres")
    parser.add_argument("--jeu", choices=("depart", "nouveaux", "controle"), default="depart")
    args = parser.parse_args()
    textes = documents(numeros(args.jeu))
    executer.documents = lambda: textes
    executer.tester(MODELE, dossier_resultats("qwen_seul", args.jeu))
    evaluer_worker(dossier_resultats(args.nom, args.jeu), textes)
