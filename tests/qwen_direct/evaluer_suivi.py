"""Mesurer le côté opéré, la date de contrôle et le suivi après la sortie.

12 comptes rendus PARHAF de gynécologie mentionnant le sein, tirés au sort (graine 20261216) parmi
ceux jamais utilisés. Les réponses attendues ont été écrites avant le premier essai.
- cote : côté de l'intervention, s'il est écrit dans le motif ou la conclusion ;
- controle : date écrite de la consultation après la sortie ;
- suivi : examens attendus ou à faire, soins et consultations après la sortie.

    python -B -X utf8 tests/qwen_direct/evaluer_suivi.py --nom suivi_1
"""
import argparse
import json
from collections import Counter

from evaluer_worker import RESULTATS, evaluer_worker
from rapport_worker import date_controle
from references import ROOT, documents


def comparer(attendu, obtenu):
    """Compter les réponses correctes, oubliées et ajoutées."""
    a, o = Counter(x for x in attendu if x), Counter(x for x in obtenu if x)
    return Counter(corrects=(a & o).total(), oubliés=(a - o).total(), ajoutés=(o - a).total())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--nom", required=True, help="nom de la mesure, par exemple suivi_1")
    dossier = RESULTATS / parser.parse_args().nom
    refs = json.loads((ROOT / "reference_suivi.json").read_text(encoding="utf8"))
    evaluer_worker(dossier, documents([int(n) for n in refs]))
    totaux = {"cote": Counter(), "controle": Counter(), "suivi": Counter()}
    for n, ref in refs.items():
        sortie = json.loads((dossier / f"{int(n):05d}.json").read_text(encoding="utf8"))["sortie"]
        lu = {"cote": [sortie["lateralite"]["opere"]], "controle": [date_controle(sortie["suivi"])],
              "suivi": [p["type"] for p in sortie["suivi"]]}
        for champ in totaux:
            attendu = ref[champ] if champ == "suivi" else [ref[champ]]
            bilan = comparer(attendu, lu[champ])
            totaux[champ].update(bilan)
            if bilan["oubliés"] or bilan["ajoutés"]:
                print(f"{n} {champ} : attendu {attendu}, obtenu {lu[champ]}")
    (dossier / "scores.json").write_text(json.dumps(totaux, ensure_ascii=False, indent=2), encoding="utf8")
    for champ, t in totaux.items():
        print(f"{champ:9} corrects {t['corrects']}, oubliés {t['oubliés']}, ajoutés {t['ajoutés']}")
