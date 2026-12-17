"""Étape 2 : noter les réponses enregistrées et écrire le rapport comparatif.

Aucun modèle n'est appelé ici. Les références et le calcul du F1 sont ceux de noter.py.

    python -B -X utf8 tests/qwen_direct/rapport_worker.py
"""
import argparse
import json
import re
import statistics
import unicodedata
from collections import Counter
from html import escape
from pathlib import Path

from noter import ATTRIBUTS, CHAMPS, SCALAIRES, conforme, decoder, metriques, noter, normaliser
from references import ROOT, documents

RESULTATS = ROOT.parent / "resultats_worker"
# Périmètre des premières mesures, gardé pour comparer : le worker n'avait alors ni côté ni contrôle.
COMMUNS = tuple(c for c in CHAMPS if c not in ("cote", "controle"))
TEXTES = ("motif", "allergies", "conclusion")
GROUPES = {"Champs communs": COMMUNS, "Prescriptions": ATTRIBUTS,
           "Motif": ("motif",), "Allergies": ("allergies",), "Conclusion": ("conclusion",),
           "Côté opéré": ("cote",), "Date de contrôle": ("controle",),
           "Les 10 champs de la référence": CHAMPS}
SUBSTANCES = {"47": ("aspartame", "rovamycine"), "103": ("penicilline",), "337": ("bactrim",),
              "45": ("iode", "augmentin", "tramadol")}
NEGATION = re.compile(r"\b(aucune?|pas|sans|absence|non connue?s?|0)\b")
VERDICTS_RX = ("correct", "oublié", "différent", "ajouté")


# --- Mise au même format -------------------------------------------------------------

def ligne_propre(texte):
    return re.sub(r"^[\s\-•]+", "", texte or "").strip()


def sans_etiquette(texte, mot):
    """« Motif d'hospitalisation : X » devient « X »."""
    return re.sub(rf"^{mot}[^:\n]*:\s*", "", ligne_propre(texte), flags=re.I)


def duree(rx):
    if rx.get("duree_texte") or rx.get("date_fin"):
        return rx.get("duree_texte") or rx["date_fin"]
    jours = rx.get("duree_jours")
    return None if jours is None else f"{jours} jour{'s' if jours > 1 else ''}"


def date_controle(suivi):
    """Première consultation datée après la sortie, au format JJ/MM/AAAA de la référence."""
    for p in suivi:
        jour = (p["echeance"] or {}).get("date") if p["type"] == "consultation" else None
        if jour and not jour.startswith("-"):
            return "/".join(reversed(jour.split("-")))
    return None


def dose_et_rythme(rx):
    """Les références datent d'avant la séparation : « 1 cp x 4 par jour » était un seul rythme."""
    dose, quantite, rythme = rx.get("dose"), rx.get("quantite"), rx.get("rythme")
    if quantite and not dose:
        return {"dose": quantite, "rythme": rythme}
    return {"dose": dose, "rythme": " ".join(filter(None, (quantite, rythme))) or None}


def convertir(sortie):
    """Ranger la sortie du worker dans le format de la référence, sans rien corriger."""
    sortie = sortie or {}
    motifs = [sans_etiquette(x, "motif") for x in sortie.get("champs", {}).get("Motif", [])]
    return {
        "motif": "\n".join(motifs) or None,
        "cote": (sortie.get("lateralite") or {}).get("opere"),
        "allergies": "\n".join(map(ligne_propre, sortie.get("allergies", []))) or None,
        "conclusion": "\n".join(sans_etiquette(x, "conclusion")
                                for x in (sortie.get("synthese") or "").splitlines()) or None,
        "controle": date_controle(sortie.get("suivi") or []),
        "prescriptions": [{"nom": rx["produit"], **dose_et_rythme(rx),
                           "duree": duree(rx), "condition": rx.get("condition")}
                          for rx in sortie.get("prescriptions", [])],
    }


def compact(texte):
    """Lecture tolérante : ignorer accents, casse, espaces et libellé « Allergies : »."""
    texte = unicodedata.normalize("NFD", normaliser(texte))
    texte = "".join(c for c in texte if not unicodedata.combining(c))
    return re.sub(r"\s+", "", re.sub(r"^allergies?\s*:\s*", "", texte))


# --- Lecture tolérante et erreurs ----------------------------------------------------

def noter_tolerant(ref, sortie):
    """Un texte est trouvé si la phrase attendue figure dans la réponse, même entourée d'autres."""
    n = {"corrects": [], "absents": [], "ajouts": []}
    for champ in SCALAIRES:
        attendu, propose = compact(ref[champ]), compact(sortie.get(champ))
        trouve = bool(attendu) and (attendu in propose if champ in TEXTES else attendu == propose)
        if trouve:
            n["corrects"].append((champ, attendu))
        else:
            if attendu:
                n["absents"].append((champ, attendu))
            if propose:
                n["ajouts"].append((champ, propose))

    def compter(produits):
        c = Counter()
        for rx in lire_produits(produits):
            nom = compact(rx.get("nom"))
            c[("nom", nom)] += 1
            for champ in ATTRIBUTS[1:]:
                if compact(rx.get(champ)):
                    c[(champ, nom, compact(rx[champ]))] += 1
        return c
    attendus, proposes = compter(ref["prescriptions"]), compter(sortie.get("prescriptions"))
    n["corrects"] += (attendus & proposes).elements()
    n["absents"] += (attendus - proposes).elements()
    n["ajouts"] += (proposes - attendus).elements()
    return n


def lire_produits(produits):
    return [rx for rx in produits or [] if isinstance(rx, dict) and compact(rx.get("nom"))]


def erreurs_prescriptions(ref, sortie):
    """Associer les produits par leur nom, puis comparer chaque information."""
    restants = lire_produits(sortie.get("prescriptions"))
    bilan = {champ: Counter() for champ in ATTRIBUTS}
    oublies, details = [], []
    for attendu in ref["prescriptions"]:
        rx = next((r for r in restants if compact(r["nom"]) == compact(attendu["nom"])), None)
        if rx is None:
            oublies.append(attendu["nom"])
            bilan["nom"]["oublié"] += 1
            continue
        restants.remove(rx)
        bilan["nom"]["correct"] += 1
        for champ in ATTRIBUTS[1:]:
            a, p = compact(attendu[champ]), compact(rx.get(champ))
            if a or p:
                verdict = ("correct" if a == p else "oublié" if not p
                           else "ajouté" if not a else "différent")
                bilan[champ][verdict] += 1
                if verdict != "correct":
                    details.append(f"{attendu['nom']}, {champ} : attendu « {attendu[champ] or 'rien'} », "
                                   f"obtenu « {rx.get(champ) or 'rien'} »")
    bilan["nom"]["ajouté"] += len(restants)
    return {"bilan": bilan, "oublies": oublies, "ajoutes": [r["nom"] for r in restants],
            "details": details}


def verdict_allergie(numero, ref, sortie):
    """Juger le sens, pas la copie exacte de la ligne."""
    texte = sortie.get("allergies") or ""
    nu = unicodedata.normalize("NFD", normaliser(texte))
    nu = "".join(c for c in nu if not unicodedata.combining(c))
    if numero in SUBSTANCES:
        presentes = [s in nu for s in SUBSTANCES[numero]]
        return "correct" if all(presentes) else "substance oubliée"
    if ref["allergies"] is None:
        return "allergie inventée" if nu else "correct"
    if not nu:
        return "absence d'allergie non relevée"
    return "correct" if NEGATION.search(nu) else "allergie inventée"


def ou_est(mot, sortie):
    """Un produit oublié est-il au moins proposé à la relecture ou classé ailleurs ?"""
    def contient(lignes):
        return any(compact(mot) in compact(x) for x in lignes)
    if contient(sortie["a_relire"]):
        return "à relire"
    autres = [x for citations in sortie["champs"].values() for x in citations]
    if contient(autres + (sortie["synthese"] or "").splitlines() + sortie["allergies"]):
        return "autre rubrique"
    return "absent"


# --- Assemblage ----------------------------------------------------------------------

def charger(dossier, refs):
    return {n: json.loads((dossier / f"{int(n):05d}.json").read_text(encoding="utf8")) for n in refs}


def lire_texte_brut():
    """Réponses déjà publiées de Qwen seul en texte brut, pour rappel."""
    dossier = ROOT / "sans_gabarit"
    res = {}
    for n in documents():
        brut = json.loads((dossier / f"qwen2.5-7b-{n:05d}.json").read_text(encoding="utf8"))
        res[str(n)] = dict(brut, brut=dict(brut["brut"], message={"content": brut["brut"]["response"]}))
    return res


def evaluer(essais, type_essai, refs):
    stricts, tolerants, cas = [], [], {}
    for numero, ref in refs.items():
        essai = essais[numero]
        if type_essai == "worker":
            lu = convertir(essai["sortie"])
            brut = {"message": {"content": json.dumps(lu, ensure_ascii=False)}}
            if essai["erreur"]:
                brut["message"]["content"] = ""
        else:
            brut = essai["brut"]
            # Une réponse mal formée compte zéro en lecture stricte, mais on lit son contenu ici.
            lu = decoder(brut["message"]["content"], True) or {}
        strict = noter(ref, brut)
        stricts.append(strict)
        tolerants.append(noter_tolerant(ref, lu))
        rx = erreurs_prescriptions(ref, lu)
        cas[numero] = {"reponse": lu, "secondes": essai["secondes"], "conforme": strict["conforme"],
                       "prescriptions": rx, "allergie": verdict_allergie(numero, ref, lu)}
        if type_essai == "worker":
            sortie = essai["sortie"]
            cas[numero].update(appels=len(essai["appels"]), erreur=essai["erreur"])
            if sortie:
                cas[numero]["a_relire"] = sortie["a_relire"]
                cas[numero]["oublies_ou"] = {p: ou_est(p, sortie) for p in rx["oublies"]}
                cas[numero]["sources"] = {r["produit"]: r["source"] for r in sortie["prescriptions"]}
    temps = [c["secondes"] for c in cas.values()]
    return {
        "conformes": sum(c["conforme"] for c in cas.values()),
        "strict": {g: metriques(stricts, champs) for g, champs in GROUPES.items()},
        "tolerant": {g: metriques(tolerants, champs) for g, champs in GROUPES.items()},
        "prescriptions": {champ: {v: sum(c["prescriptions"]["bilan"][champ][v] for c in cas.values())
                                  for v in VERDICTS_RX} for champ in ATTRIBUTS},
        "allergies": dict(Counter(c["allergie"] for c in cas.values())),
        "temps": {"mediane": round(statistics.median(temps), 2), "min": round(min(temps), 2),
                  "max": round(max(temps), 2), "total": round(sum(temps), 1)},
        "cas": cas,
    }


# --- Page HTML -----------------------------------------------------------------------

def pct(x):
    return "–" if x is None else f"{100 * x:.1f} %".replace(".", ",")


def sec(x):
    return f"{x:.1f} s".replace(".", ",")


def tableau(entetes, lignes):
    tete = "".join(f"<th>{escape(str(x))}</th>" for x in entetes)
    corps = "".join("<tr>" + "".join(f"<td>{escape(str(x))}</td>" for x in ligne) + "</tr>"
                    for ligne in lignes)
    return f'<div class="scroll"><table><tr>{tete}</tr>{corps}</table></div>'


def page(seul, worker, refs, config):
    def scores(lecture):
        lignes = []
        for g in GROUPES:
            for nom, r in (("Qwen seul", seul), ("Qwen avec worker", worker)):
                m = r[lecture][g]
                lignes.append([g, nom, pct(m["precision"]), pct(m["rappel"]), pct(m["f1"]),
                               m["vp"], m["fn"], m["fp"]])
        return tableau(["Périmètre", "Système", "Précision", "Rappel", "F1",
                        "Corrects", "Oubliés", "Ajoutés"], lignes)

    rx = tableau(["Information", "Système", "Correct", "Oublié", "Différent", "Ajouté à tort"],
                 [[{"nom": "produit"}.get(champ, champ), nom, *r["prescriptions"][champ].values()]
                  for champ in ATTRIBUTS for nom, r in (("Qwen seul", seul), ("Qwen avec worker", worker))])
    verdicts = list(dict.fromkeys([*seul["allergies"], *worker["allergies"]]))
    allergies = tableau(["Nombre de dossiers", "Qwen seul", "Qwen avec worker"],
                        [[v, seul["allergies"].get(v, 0), worker["allergies"].get(v, 0)] for v in verdicts])
    temps = tableau(["Système", "Médiane par dossier", "Minimum", "Maximum", "Total", "Appels à Qwen"],
                    [["Qwen seul", *(sec(seul["temps"][k]) for k in ("mediane", "min", "max", "total")), len(refs)],
                     ["Qwen avec worker", *(sec(worker["temps"][k]) for k in ("mediane", "min", "max", "total")),
                      sum(c["appels"] for c in worker["cas"].values())]])

    fiches = []
    for n, ref in refs.items():
        a, b = seul["cas"][n], worker["cas"][n]
        lignes = [[c, ref[c] or "–", a["reponse"].get(c) or "–", b["reponse"][c] or "–"] for c in SCALAIRES]

        def ecrire(produits):
            return "\n".join(" | ".join(str(r.get(k) or "–") for k in ATTRIBUTS)
                             for r in lire_produits(produits)) or "–"
        lignes.append(["prescriptions\n(nom | dose | rythme | durée | condition)",
                       *(ecrire(d.get("prescriptions")) for d in (ref, a["reponse"], b["reponse"]))])
        relire = "".join(f"<li>{escape(x)}</li>" for x in b.get("a_relire", []))
        fiches.append(
            f"<details><summary>GYNECOLOGIE-{int(n):05d} · Qwen seul {sec(a['secondes'])} · "
            f"worker {sec(b['secondes'])} ({b['appels']} appels)</summary>"
            + tableau(["Champ", "Référence", "Qwen seul", "Qwen avec worker"], lignes)
            + (f"<p>Passages que le worker envoie à la relecture :</p><ul>{relire}</ul>" if relire else "")
            + (f"<p>Erreur du worker : {escape(b['erreur'])}</p>" if b["erreur"] else "") + "</details>")

    return f"""<!doctype html>
<html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Qwen seul et Qwen avec le worker</title>
<style>
body{{margin:0;background:#f4f6f7;color:#152e43;font:16px/1.5 system-ui,sans-serif}}
main{{max-width:1180px;margin:auto;padding:28px 4%}}h1{{line-height:1.2}}h2{{margin-top:36px}}
table{{border-collapse:collapse;width:100%;background:#fff;font-size:.92rem;font-variant-numeric:tabular-nums}}
th,td{{border:1px solid #dbe3e7;padding:8px 10px;text-align:left;vertical-align:top;white-space:pre-line}}
th{{background:#e6eeef}}.scroll{{overflow:auto}}details{{background:#fff;border:1px solid #dbe3e7;
border-radius:8px;padding:12px;margin:10px 0}}summary{{cursor:pointer;font-weight:600}}
</style><main>
<h1>Qwen seul et Qwen avec le worker, sur {len(refs)} comptes rendus PARHAF</h1>
<p>Mêmes {len(refs)} comptes rendus fictifs, mêmes références, même modèle ({escape(config['modele'])}), même poste.
Worker mesuré : empreinte <code>{config['worker'][:12]}</code>.</p>
<h2>Précision, rappel et F1, lecture tolérante</h2>
<p>On ignore les accents, les espaces et les libellés. Un motif, une allergie ou une conclusion est trouvé
si la phrase attendue figure dans la réponse, même entourée d'autres phrases. « Champs communs » exclut le
côté opéré et la date de contrôle, pour rester comparable aux premières mesures du worker.</p>
{scores("tolerant")}
<h2>Précision, rappel et F1, lecture stricte</h2>
<p>Règle de la comparaison des modèles : copie exacte, et une réponse mal formée compte comme vide.
Réponses bien formées : Qwen seul {seul['conformes']}/{len(refs)}, worker {worker['conformes']}/{len(refs)}.</p>
{scores("strict")}
<h2>Erreurs sur les prescriptions</h2>
<p>La dose, le rythme, la durée et la condition sont comparés pour les produits retrouvés.</p>
{rx}
<h2>Erreurs sur les allergies</h2>
<p>On juge ici le sens : substance retrouvée, ou absence d'allergie bien conservée.</p>
{allergies}
<h2>Temps de traitement</h2>
{temps}
<h2>Détail par compte rendu</h2>
{''.join(fiches)}
<p>Source des textes : Health Data Hub, PARHAF, licence CC BY 4.0. Patients fictifs.</p>
</main></html>"""


def construire(nom="avant", jeu="depart"):
    fichier = "reference.json" if jeu == "depart" else f"reference_{jeu}.json"
    suffixe = "" if jeu == "depart" else f"_{jeu}"
    refs = json.loads((ROOT / fichier).read_text(encoding="utf8"))
    assert all(conforme(r) for r in refs.values())
    essais = charger(RESULTATS / (nom + suffixe), refs)
    seul = charger(RESULTATS / ("qwen_seul" + suffixe) / "qwen2.5-7b", refs)
    scores = {"qwen_seul": evaluer(seul, "direct", refs), "worker": evaluer(essais, "worker", refs)}
    if jeu == "depart":
        scores["rappel_texte_brut"] = evaluer(lire_texte_brut(), "direct", refs)
    config = next(iter(essais.values()))["config"]
    dossier = RESULTATS / (nom + suffixe)
    (dossier / "scores.json").write_text(
        json.dumps({"config": config, **scores}, ensure_ascii=False, indent=2), encoding="utf8")
    (dossier / "rapport.html").write_text(
        page(scores["qwen_seul"], scores["worker"], refs, config), encoding="utf8")
    return scores


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--nom", default="avant")
    parser.add_argument("--jeu", choices=("depart", "nouveaux", "controle"), default="depart")
    args = parser.parse_args()
    for systeme, r in construire(args.nom, args.jeu).items():
        print(f"\n{systeme} : médiane {r['temps']['mediane']} s, conformes {r['conformes']}/{len(r['cas'])}, "
              f"allergies {r['allergies']}")
        for lecture in ("tolerant", "strict"):
            for g in ("Champs communs", "Prescriptions", "Côté opéré", "Date de contrôle"):
                m = r[lecture][g]
                print(f"  {lecture:9} {g:15} P {pct(m['precision'])}  R {pct(m['rappel'])}  F1 {pct(m['f1'])}")
    print("\nRapport :", RESULTATS / (args.nom + ("" if args.jeu == "depart" else f"_{args.jeu}")) / "rapport.html")
