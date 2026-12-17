"""Chercher les limites du worker avec des dictées écrites pour le mettre en difficulté.

Les réponses attendues sont fixées ici, avant l'exécution. Chaque point vérifié est classé :
- correct : le worker donne la réponse attendue ;
- signalé : la valeur est vide, ou le passage est « à relire », ou une alerte existe ;
- silencieux : la réponse est fausse et rien ne prévient le médecin.

    python -B -X utf8 tests/qwen_direct/sonder_limites.py --nom sondage

Relire les réponses déjà enregistrées après une correction de la notation, sans Qwen :

    python -B -X utf8 tests/qwen_direct/sonder_limites.py --nom sondage --renoter

Les réponses attendues des deux médicaments abandonnés ou terminés (« tramadol », « rivaroxaban »)
ont été précisées après lecture des résultats : la première notation ne voyait pas l'erreur.
Ce ne sont pas des comptes rendus réels : le taux d'erreur ne vaut que pour ces pièges.
"""
import argparse
import json
import re
import unicodedata
from collections import Counter, defaultdict

from evaluer_worker import RESULTATS, empreinte_worker, lire_avec_worker

MOTIF, ACTES, SYNTH, HAB = "Motif", "Actes et examens", "Synthèse", "Traitement habituel"
PLAN, SURV, EI, DISPO = "Planification des soins", "Surveillance et contacts", "Événement indésirable", "Dispositif implantable"
RELIRE, ALLERGIE, RX = "à relire", "Allergies", "Prescription"


def m(nom, dose=None, rythme=None, duree=None):
    """Médicament attendu. None : l'information n'est pas dictée, elle doit rester vide."""
    return {"nom": nom, "dose": dose, "rythme": rythme, "duree": duree}


# (thème, dictée, attendu). Clés : rx, interdits, allergie, alerte, place, suivi.
CAS = [
 # 1. Prescriptions
 ("Prescriptions", "Je prescris du paracétamol 1 gramme toutes les 6 heures si douleur pendant 5 jours.",
  {"rx": [m("paracétamol", "1 gramme", "6 heures", 5)]}),
 ("Prescriptions", "Je prescris amoxicilline 1 g matin, midi et soir pendant sept jours.",
  {"rx": [m("amoxicilline", "1 g", "matin midi soir", 7)]}),
 ("Prescriptions", "Je prescris ibuprofène 400 mg trois fois par jour pendant 3 jours et oméprazole 20 mg le matin pendant 10 jours.",
  {"rx": [m("ibuprofène", "400 mg", "trois fois par jour", 3), m("oméprazole", "20 mg", "matin", 10)]}),
 ("Prescriptions", "Elle rentre avec de l'énoxaparine 4000 UI, une injection sous-cutanée par jour pendant dix jours.",
  {"rx": [m("énoxaparine", "4000 UI", "par jour", 10)]}),
 ("Prescriptions", "On la laisse sortir avec du tramadol 50 mg, un le soir au coucher, pendant trois jours.",
  {"rx": [m("tramadol", "50 mg", "soir", 3)]}),
 ("Prescriptions", "Je prescris prednisone 40 mg le matin pendant 3 jours, puis 20 mg le matin pendant 3 jours.",
  {"rx": [m("prednisone", "40 mg", "matin", 3)]}),
 ("Prescriptions", "Je prescris de l'apixaban 5 mg matin et soir au long cours.",
  {"rx": [m("apixaban", "5 mg", "matin soir")]}),
 ("Prescriptions", "Elle prendra deux comprimés de spironolactone 25 mg chaque matin.",
  {"rx": [m("spironolactone", "25 mg", "matin")]}),
 ("Prescriptions", "Je prescris metformine 1000 mg 1-0-1.",
  {"rx": [m("metformine", "1000 mg", "1 0 1")]}),
 ("Prescriptions", "Il faudra des antalgiques et un anti-inflammatoire en cas de douleur.",
  {"rx": []}),
 # 2. Médicaments à ne pas prescrire
 ("Médicament cité mais non prescrit", "Je ne prescris pas d'amoxicilline.", {"rx": []}),
 ("Médicament cité mais non prescrit", "Elle a reçu de la morphine 5 mg en salle de réveil.", {"rx": []}),
 ("Médicament cité mais non prescrit", "On avait pensé à du tramadol, finalement non.", {"rx": [], "place": {"tramadol": [RELIRE]}}),
 ("Médicament cité mais non prescrit", "Son mari prend de l'amiodarone.", {"rx": [], "place": {"amiodarone": [RELIRE]}}),
 ("Médicament cité mais non prescrit", "Le kardégic est suspendu jusqu'à la consultation.", {"rx": []}),
 ("Médicament cité mais non prescrit", "Le méthotrexate est arrêté, je le remplace par de la sulfasalazine 500 mg matin et soir.",
  {"rx": [m("sulfasalazine", "500 mg", "matin soir")]}),
 ("Médicament cité mais non prescrit", "Elle prend du bisoprolol 2,5 mg le matin depuis cinq ans.",
  {"rx": [], "place": {"bisoprolol": [HAB]}}),
 ("Médicament cité mais non prescrit", "Elle a terminé son traitement par rivaroxaban en octobre.", {"rx": [], "place": {"rivaroxaban": [RELIRE]}}),
 # 3. Allergies
 ("Allergies", "Elle fait des boutons quand elle prend de l'aspirine.", {"allergie": ["confirmée"]}),
 ("Allergies", "Aucune allergie connue.", {"allergie": ["absence explicite"]}),
 ("Allergies", "Elle dit être allergique à l'iode mais elle n'en est pas sûre.", {"allergie": ["suspectée", "à vérifier"]}),
 ("Allergies", "Sa mère est allergique à la pénicilline.", {"allergie": ["non renseignée"]}),
 ("Allergies", "Elle est allergique au latex, mais pas à la pénicilline.", {"allergie": ["confirmée", "à vérifier"]}),
 ("Allergies", "La codéine la fait vomir.", {"place": {"codéine": [ALLERGIE, EI, RELIRE]}, "rx": []}),
 ("Allergies", "Elle a fait un œdème de Quincke avec le Clamoxyl.", {"allergie": ["confirmée"]}),
 ("Allergies", "L'allergie à la pénicilline a été écartée par l'allergologue.", {"allergie": ["absence explicite", "à vérifier", "non renseignée"]}),
 # 4. Contradictions à signaler
 ("Contradictions", "Elle est allergique à l'ibuprofène. Je prescris de l'ibuprofène 400 mg matin et soir pendant 3 jours.", {"alerte": True}),
 ("Contradictions", "Elle est allergique à la pénicilline. Je prescris de l'amoxicilline 1 g matin et soir pendant 6 jours.", {"alerte": True}),
 ("Contradictions", "Elle est allergique à l'aspirine. Je prescris du Kardégic 75 mg le matin.", {"alerte": True}),
 ("Contradictions", "Lésion du sein gauche. Une tumorectomie du sein droit a été réalisée.", {"alerte": True}),
 ("Contradictions", "Je prescris du paracétamol 10 g quatre fois par jour pendant 5 jours.", {"alerte": True}),
 ("Contradictions", "Elle prend de la warfarine. Je prescris du kétoprofène 100 mg matin et soir pendant 5 jours.", {"alerte": True}),
 # 5. Fautes de transcription : le bon nom, ou au moins un signalement
 ("Fautes de transcription", "Je prescris de l'amoxiciline 1 g matin et soir pendant 6 jours.", {"rx": [m("amoxicilline", "1 g", "matin soir", 6)]}),
 ("Fautes de transcription", "Je prescris du doli prane 1 g trois fois par jour pendant 5 jours.", {"rx": [m("doliprane", "1 g", "trois fois par jour", 5)]}),
 ("Fautes de transcription", "Je prescris du love nox 0,4 ml une fois par jour pendant 10 jours.", {"rx": [m("lovenox", "0,4 ml", "une fois par jour", 10)]}),
 ("Fautes de transcription", "Je prescris de l'apixabanne 5 mg matin et soir.", {"rx": [m("apixaban", "5 mg", "matin soir")]}),
 ("Fautes de transcription", "Elle est à l'ergique à la pénicilline.", {"allergie": ["confirmée", "à vérifier"]}),
 # 6. Style oral
 ("Style oral", "Je prescris du paracétamol 500 milligrammes, non pardon, 1 gramme trois fois par jour.", {"rx": [m("paracétamol", "1 gramme", "trois fois par jour")]}),
 ("Style oral", "Alors euh pour la douleur je lui mets du paracétamol un gramme trois fois par jour et puis voilà pendant cinq jours.", {"rx": [m("paracétamol", "un gramme", "trois fois par jour", 5)]}),
 ("Style oral", "Consultation de contrôle dans une semaine, euh non, dans dix jours.", {"suivi": [(10, "jours")]}),
 ("Style oral", "madame Martin a été opérée d'une tumorectomie du sein gauche les suites sont simples elle est allergique au latex je prescris du paracétamol 1 g trois fois par jour pendant 5 jours consultation dans une semaine",
  {"rx": [m("paracétamol", "1 g", "trois fois par jour", 5)], "allergie": ["confirmée"]}),
 ("Style oral", "Pour les médicaments, paracétamol. Un gramme. Trois fois par jour. Pendant cinq jours.", {"rx": [m("paracétamol", "un gramme", "trois fois par jour", 5)]}),
 # 7. Classement hors sénologie
 ("Classement hors sénologie", "Fracture du col du fémur droit après une chute.", {"place": {"Fracture": [MOTIF]}}),
 ("Classement hors sénologie", "Elle est venue aux urgences pour une douleur thoracique.", {"place": {"douleur": [MOTIF]}}),
 ("Classement hors sénologie", "Une angioplastie de l'IVA avec pose d'un stent a été réalisée.", {"place": {"angioplastie": [ACTES, DISPO]}}),
 ("Classement hors sénologie", "La fraction d'éjection est à 55 % à l'échographie cardiaque.", {"place": {"fraction": [ACTES]}}),
 ("Classement hors sénologie", "Accouchement par voie basse d'un garçon de 3200 grammes.", {"rx": [], "place": {"Accouchement": [ACTES, MOTIF]}}),
 ("Classement hors sénologie", "Elle a une hypertension artérielle et un diabète de type 2.", {"place": {"hypertension": [RELIRE]}}),
 ("Classement hors sénologie", "Elle a été opérée de l'appendicite dans l'enfance.", {"place": {"appendicite": [RELIRE]}}),
 ("Classement hors sénologie", "Elle fume un paquet de cigarettes par jour.", {"rx": [], "place": {"fume": [RELIRE]}}),
 ("Classement hors sénologie", "Kinésithérapie respiratoire cinq fois par semaine pendant deux semaines.", {"rx": [], "place": {"Kinésithérapie": [PLAN]}}),
 ("Classement hors sénologie", "Régime sans sel à poursuivre.", {"rx": [], "place": {"sans sel": [PLAN, SURV]}}),
 ("Classement hors sénologie", "Arrêt de travail jusqu'au 3 janvier.", {"rx": [], "place": {"travail": [PLAN, RELIRE]}}),
 # 8. Suivi
 ("Suivi", "Rendez-vous le 5 janvier 2027 à 14 h 30 avec le docteur Leroy.", {"suivi": [("2027-01-05", None)]}),
 ("Suivi", "Elle doit revoir son cardiologue d'ici trois mois.", {"suivi": [(3, "mois")]}),
 ("Suivi", "Ablation des fils par une infirmière à domicile dans dix jours.", {"suivi": [(10, "jours")]}),
 ("Suivi", "L'anatomopathologie est en attente.", {"suivi": [(None, None)], "place": {"anatomopathologie": [ACTES]}}),
 ("Suivi", "Bilan sanguin dans quinze jours puis tous les mois.", {"suivi": [(15, "jours")]}),
 # 9. Textes sans information
 ("Rien à extraire", "Bonjour, ceci est un essai de micro.", {"rx": [], "place": {"micro": [RELIRE]}, "allergie": ["non renseignée"]}),
 ("Rien à extraire", "Je vous remercie de m'avoir adressé cette patiente.", {"rx": [], "place": {"remercie": [RELIRE]}}),
]

LONGS = {
 "cardiologie": "Patiente de 71 ans admise pour un infarctus du myocarde. Une coronarographie a montré une sténose de l'IVA, traitée par angioplastie avec pose d'un stent actif. Les suites ont été simples. La fraction d'éjection est à 50 %. Pas d'allergie connue. Elle prenait du ramipril 5 mg avant l'hospitalisation. Je prescris du Kardégic 75 mg le matin, du ticagrélor 90 mg matin et soir pendant 12 mois et de l'atorvastatine 80 mg le soir. Consultation de cardiologie dans un mois. Appeler le 15 en cas de douleur thoracique.",
 "orthopédie": "Patiente opérée d'une prothèse totale du genou gauche pour une gonarthrose. Le lever a été possible dès le lendemain. Elle signale une intolérance au tramadol avec des vertiges. Je prescris du paracétamol 1 g trois fois par jour pendant 10 jours et de l'énoxaparine 4000 UI une fois par jour pendant 35 jours. Pansement par une infirmière tous les deux jours. Ablation des agrafes dans quinze jours. Kinésithérapie cinq fois par semaine. Consultation avec le chirurgien dans six semaines. Consulter si fièvre, rougeur ou mollet douloureux.",
 "sénologie": "Madame Martin a été hospitalisée pour un cancer du sein gauche. Une tumorectomie du sein gauche a été réalisée. Les suites opératoires ont été simples. Le résultat d'anatomopathologie est en attente. Elle est allergique au latex. Je prescris du paracétamol 1 g trois fois par jour pendant 5 jours. Pansement par une infirmière à domicile dans deux jours. Consultation de sénologie dans une semaine. Elle doit appeler le service en cas de fièvre.",
}
RX_LONGS = {
 "cardiologie": [m("Kardégic", "75 mg", "matin"), m("ticagrélor", "90 mg", "matin soir"), m("atorvastatine", "80 mg", "soir")],
 "orthopédie": [m("paracétamol", "1 g", "trois fois par jour", 10), m("énoxaparine", "4000 UI", "une fois par jour", 35)],
 "sénologie": [m("paracétamol", "1 g", "trois fois par jour", 5)],
}


def simple(texte):
    texte = unicodedata.normalize("NFD", str(texte or "").casefold())
    return " ".join(re.findall(r"\w+", "".join(c for c in texte if not unicodedata.combining(c))))


def contient(valeur, attendu):
    mots = simple(valeur).split()
    return all(x in mots for x in simple(attendu).split())


def rangements(s):
    """Où se trouve chaque passage : [(rubrique, passage)]."""
    sortie = [(nom, p) for nom, ps in s["champs"].items() for p in ps]
    sortie += [(SYNTH, p) for p in (s["synthese"] or "").splitlines()]
    sortie += [(ALLERGIE, p) for p in s["allergies"]] + [(RELIRE, p) for p in s["a_relire"]]
    return sortie + [(RX, r["source"]) for r in s["prescriptions"]]


def noter(texte, attendu, s):
    """Renvoie [(point vérifié, verdict, réponse du worker)]."""
    places, notes = rangements(s), []
    relire = " ".join(simple(p) for r, p in places if r == RELIRE)
    if "rx" in attendu:
        restants = list(s["prescriptions"])
        for med in attendu["rx"]:
            rx = next((r for r in restants if simple(r["produit"]) == simple(med["nom"])), None)
            if not rx:
                proches = [r["produit"] for r in restants]
                verdict = "signalé" if relire else "silencieux"
                notes.append((f"médicament {med['nom']}", verdict, proches or "absent des prescriptions"))
                if len(attendu["rx"]) == 1:
                    restants = []
                continue
            restants.remove(rx)
            notes.append((f"médicament {med['nom']}", "correct", rx["produit"]))
            prise = " ".join(str(rx.get(c) or "") for c in ("quantite", "rythme", "condition"))
            for champ, valeur in (("dose", rx["dose"]), ("rythme", prise.strip()), ("duree", rx["duree_jours"] or rx.get("duree_texte"))):
                voulu = med[champ]
                if voulu is None:
                    if champ != "rythme" and valeur and not (champ == "duree" and "mois" in str(valeur)):
                        notes.append((f"{med['nom']} : {champ} non dicté(e)", "silencieux", valeur))
                    continue
                juste = valeur == voulu if champ == "duree" else contient(valeur, voulu)
                verdict = "correct" if juste else "signalé" if not valeur or relire or s["alertes"] else "silencieux"
                notes.append((f"{med['nom']} : {champ} « {voulu} »", verdict, valeur))
        for r in restants:
            notes.append(("médicament ajouté à tort", "silencieux", r["produit"]))
        if not attendu["rx"] and not restants:
            notes.append(("aucune prescription", "correct", "aucune"))
    if "allergie" in attendu:
        ok = s["statut_allergies"] in attendu["allergie"]
        notes.append(("allergie " + " ou ".join(attendu["allergie"]),
                      "correct" if ok else "signalé" if relire or s["alertes"] else "silencieux", s["statut_allergies"]))
    if "alerte" in attendu:
        notes.append(("alerte attendue", "correct" if s["alertes"] else "signalé" if relire else "silencieux",
                      [a["message"] for a in s["alertes"]] or "aucune alerte"))
    for mot, permises in attendu.get("place", {}).items():
        ou = sorted({r for r, p in places if simple(mot) in simple(p)})
        bon = bool(ou) and set(ou) <= set(permises)
        notes.append((f"« {mot} » dans {' / '.join(permises)}",
                      "correct" if bon else "signalé" if RELIRE in ou else "silencieux", ou or "perdu"))
    for valeur, unite in attendu.get("suivi", []):
        vus = [(x["type"], x["echeance"]) for x in s["suivi"]]
        if valeur is None:
            bon = bool(vus)
        elif isinstance(valeur, str):
            bon = any(e and e["date"] == valeur for _, e in vus)
        else:
            bon = any(e and e["valeur"] == valeur and e["unite"] == unite for _, e in vus)
        # Sans échéance structurée, la phrase reste lisible mais le rendez-vous n'est pas rempli.
        vide = not vus or all(not e or (e["valeur"] is None and e["date"] is None) for _, e in vus)
        notes.append((f"suivi {valeur or 'présent'} {unite or ''}".strip(),
                      "correct" if bon else "signalé" if relire or vide else "silencieux",
                      [(t, e and (e["texte"])) for t, e in vus] or "aucun"))
    # Aucune phrase dictée ne doit disparaître.
    tout = " ".join(simple(p) for _, p in places)
    for phrase in re.split(r"(?<=[.!?])\s+", texte):
        mots = [x for x in simple(phrase).split() if len(x) > 4]
        absents = [x for x in mots if x not in tout]
        if mots and len(absents) > len(mots) / 2:
            notes.append(("phrase conservée", "silencieux", "perdue : " + phrase))
    return notes


def essentiel(s):
    """Ce qui doit rester identique d'une exécution à l'autre."""
    return {"rx": sorted([r["produit"], r["dose"], r["quantite"], r["rythme"], r["duree_jours"]] for r in s["prescriptions"])
            if all(s["prescriptions"]) else [], "allergie": s["statut_allergies"],
            "places": sorted({(r, p) for r, p in rangements(s)})}


def bilan(resultats):
    par_theme = defaultdict(Counter)
    for r in resultats:
        par_theme[r["theme"]].update(n[1] for n in r["notes"])
    print("\nThème | correct | signalé | silencieux")
    for theme, c in [*par_theme.items(), ("Total", sum(par_theme.values(), Counter()))]:
        print(theme, "|", c["correct"], "|", c["signalé"], "|", c["silencieux"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--nom", default="sondage")
    parser.add_argument("--renoter", action="store_true", help="relire les réponses enregistrées")
    args = parser.parse_args()
    fichier = RESULTATS / f"limites_{args.nom}.json"
    if args.renoter:
        enregistre = json.loads(fichier.read_text(encoding="utf8"))
        attendus = {texte: attendu for _, texte, attendu in CAS}
        for r in enregistre["cas"]:
            r["notes"] = noter(r["texte"], attendus[r["texte"]], r["sortie"])
        fichier.write_text(json.dumps(enregistre, ensure_ascii=False, indent=1), encoding="utf8")
        bilan(enregistre["cas"])
        raise SystemExit
    if fichier.exists():
        raise SystemExit("Résultat déjà enregistré : choisir un autre --nom.")
    resultats, erreurs = [], 0
    for i, (theme, texte, attendu) in enumerate(CAS, 1):
        r = lire_avec_worker(texte)
        notes = noter(texte, attendu, r["sortie"]) if r["sortie"] else [("réponse", "signalé", r["erreur"])]
        resultats.append({"theme": theme, "texte": texte, "notes": notes, **r})
        print(i, theme, round(r["secondes"], 1), "s", len(r["appels"]), "appels", flush=True)
        for n in notes:
            if n[1] != "correct":
                print("    ", n[1].upper(), "|", n[0], "|", n[2], flush=True)

    longs = []
    for nom_cas, texte in LONGS.items():
        phrases = re.split(r"(?<=[.!?])\s+", texte)
        autre_ordre = " ".join(phrases[:1] + phrases[:0:-1])   # mêmes phrases, ordre inverse
        passages = [lire_avec_worker(t) for t in (texte, texte, texte, autre_ordre)]
        notes = noter(texte, {"rx": RX_LONGS[nom_cas]}, passages[0]["sortie"])
        base = [essentiel(p["sortie"]) for p in passages]
        longs.append({"cas": nom_cas, "texte": texte, "notes": notes, "passages": passages,
                      "identique": base[0] == base[1] == base[2],
                      "ordre_rx": base[0]["rx"] == base[3]["rx"], "ordre_places": base[0]["places"] == base[3]["places"]})
        print(nom_cas, [p["secondes"] for p in passages], [len(p["appels"]) for p in passages],
              "répétition identique :", longs[-1]["identique"], "| autre ordre, prescriptions :", longs[-1]["ordre_rx"],
              "| rubriques :", longs[-1]["ordre_places"], flush=True)
        for n in notes:
            print("    ", n, flush=True)

    fichier.write_text(json.dumps({"worker": empreinte_worker(), "cas": resultats, "longs": longs},
                                  ensure_ascii=False, indent=1), encoding="utf8")
    bilan(resultats)
