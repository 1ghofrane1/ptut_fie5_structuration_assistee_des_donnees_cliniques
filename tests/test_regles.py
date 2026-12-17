"""Règles de sécurité du worker, sans appel à Qwen."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "worker"))
import regles
import structuration

COMPTE_RENDU = """Motif d'hospitalisation : mastectomie droite
Antécédents médicaux, chirurgicaux, familiaux, allergies
HTA
Allergie à la pénicilline.
Traitement à l'entrée :
-   LOSARTAN 50 mg/j
Traitement de sortie
-   PARACETAMOL 1g : 1 cp x 4 par jour si douleurs pendant 10 jours
-   Antalgiques de palier 1
-   Pansement par IDE tous les 2 jours
Conclusion : mastectomie droite sans complication.
Consultation post-opératoire le 02/12/2025."""


def medicaments(*noms):
    return {"medicaments": [{"ligne": ligne, "nom": nom} for ligne, nom in noms]}


class PrescriptionTests(unittest.TestCase):
    def lire(self, source, *noms):
        rx, doutes = regles.rattacher(source, noms)
        return [{k: v for k, v in r.items() if v and k != "source"} for r in rx], doutes

    def test_lecture_mot_pour_mot(self):
        for source, attendu in [
            ("PRODUIT 160mg /8h pendant 07 jours", {"dose": "160mg", "rythme": "/8h", "duree_jours": 7}),
            ("PRODUIT 1g : 1 cp x 4 par jour si douleurs pendant 10 jours",
             {"dose": "1g", "quantite": "1 cp", "rythme": "x 4 par jour", "condition": "si douleurs", "duree_jours": 10}),
            ("PRODUIT 80 000 UI/mois", {"dose": "80 000 UI", "rythme": "/mois"}),
            ("PRODUIT pendant quinze jours", {"duree_jours": 15}),
            ("PRODUIT 1 cp/j pendant 3 mois", {"quantite": "1 cp", "rythme": "/j", "duree_texte": "3 mois"}),
            ("PRODUIT jusqu'au 15/09/2025", {"date_fin": "15/09/2025"}),
            ("PRODUIT", {}),
        ]:
            with self.subTest(source=source):
                self.assertEqual(self.lire(source, "PRODUIT"), ([{"produit": "PRODUIT", **attendu}], []))

    def test_duree_imprecise_reste_vide_et_signalee(self):
        for fin in ("pendant 5 à 7 jours", "pendant quelques jours", "3 jours puis 2 semaines"):
            rx, doutes = self.lire("PRODUIT " + fin, "PRODUIT")
            self.assertEqual(rx, [{"produit": "PRODUIT"}])
            self.assertTrue(doutes)
        # « tous les 2 jours » est un rythme, « dans 8 jours » un délai.
        self.assertNotIn("duree_jours", self.lire("PRODUIT tous les 2 jours", "PRODUIT")[0][0])
        self.assertNotIn("duree_jours", self.lire("PRODUIT, à revoir dans 8 jours", "PRODUIT")[0][0])

    def test_chaque_information_au_bon_medicament(self):
        rx, doutes = self.lire("Alpha 1 g trois fois par jour pendant 5 jours et Bravo 400 mg "
                               "matin et soir pendant 3 jours", "Alpha", "Bravo")
        self.assertEqual([(r["dose"], r["duree_jours"]) for r in rx], [("1 g", 5), ("400 mg", 3)])
        self.assertEqual(doutes, [])
        rx, _ = self.lire("1 g d'Alpha et 100 mg de Bravo", "Alpha", "Bravo")
        self.assertEqual([r["dose"] for r in rx], ["1 g", "100 mg"])

    def test_dose_quantite_et_rythme_separes(self):
        for source, dose, quantite, rythme in [
            ("PRODUIT 500 mg, un comprimé trois fois par jour", "500 mg", "un comprimé", "trois fois par jour"),
            ("PRODUIT un comprimé de 500 mg toutes les huit heures", "500 mg", "un comprimé", "toutes les huit heures"),
            ("PRODUIT 80 mg 2 cpr matin midi et soir", "80 mg", "2 cpr", "matin midi et soir"),
            ("PRODUIT 1 g toutes les 6 heures si douleur, maximum 4 g par jour", "1 g", None,
             "toutes les 6 heures, maximum 4 g par jour"),
            ("PRODUIT un à deux comprimés 2 à 3 fois par jour", None, "un à deux comprimés", "2 à 3 fois par jour"),
            ("PRODUIT un demi-comprimé au coucher", None, "un demi-comprimé", "au coucher"),
            ("PRODUIT 3 fois par jour maximum", None, None, "3 fois par jour maximum"),
            ("PRODUIT 1 g par 6h avant les repas", "1 g", None, "par 6h avant les repas"),
            ("PRODUIT vingt-cinq mg l'après-midi", "vingt-cinq mg", None, "l'après-midi"),
            # Lignes réelles d'abord mal lues : chaque nombre doit rester visible.
            ("PRODUIT 400 mg 2 le soir", "400 mg", None, "2 le soir"),
            ("PRODUIT 500 mg : 2 x 3/j", "500 mg", None, "2 x 3/j"),
            ("PRODUIT 0,6 ml x 2", "0,6 ml", None, "x 2"),
            ("PRODUIT 1 g/125 mg x 3 / jour", "1 g/125 mg", None, "x 3 / jour"),
            ("PRODUIT 5 mg maximum toutes les 4 heures", "5 mg", None, "maximum toutes les 4 heures"),
            ("PRODUIT 100 mg 2 comp le matin", "100 mg", "2 comp", "le matin"),
            ("PRODUIT 100 mg 2 pipettes le matin", "100 mg", None, "2 pipettes le matin"),
            ("PRODUIT (Lovenox 2", None, None, None),
            ("PRODUIT 10-8-8 UI", None, None, "10-8-8"),
            # Une boîte n'est pas une prise et « ce matin » n'est pas un rythme.
            ("Je prescris ce matin PRODUIT, une boîte de 8 comprimés", None, None, None),
        ]:
            with self.subTest(source=source):
                (rx,), doutes = regles.rattacher(source, ["PRODUIT"])
                self.assertEqual((rx["dose"], rx["quantite"], rx["rythme"]), (dose, quantite, rythme))
                self.assertEqual(doutes, [])

    def test_quantites_differentes_jamais_choisies(self):
        (rx,), doutes = regles.rattacher("PRODUIT 1 comprimé le matin et 2 comprimés le soir", ["PRODUIT"])
        self.assertEqual((rx["quantite"], rx["rythme"]), (None, "1 comprimé le matin et 2 comprimés le soir"))
        self.assertTrue(doutes)

    def test_seuil_dans_la_condition(self):
        (rx,), _ = regles.rattacher("PRODUIT 10 mg toutes les 4 heures si EN > 3", ["PRODUIT"])
        self.assertEqual(rx["condition"], "si EN > 3")

    def test_nombres_en_lettres(self):
        for texte, valeur in [("vingt-cinq", 25), ("soixante et onze", 71), ("quatre-vingt-dix", 90),
                              ("deux cent cinquante", 250), ("mille", 1000), ("deux trois", None)]:
            self.assertEqual(regles.entier(texte), valeur)

    def test_trois_medicaments_dans_une_phrase(self):
        rx, doutes = self.lire("Alpha 1 g trois fois par jour pendant 5 jours, Bravo 400 mg matin et soir si douleur "
                               "pendant 3 jours et Charlie, un comprimé le matin pendant 2 semaines",
                               "Alpha", "Bravo", "Charlie")
        self.assertEqual(doutes, [])
        self.assertEqual(rx, [
            {"produit": "Alpha", "dose": "1 g", "rythme": "trois fois par jour", "duree_jours": 5},
            {"produit": "Bravo", "dose": "400 mg", "rythme": "matin et soir", "condition": "si douleur", "duree_jours": 3},
            {"produit": "Charlie", "quantite": "un comprimé", "rythme": "le matin", "duree_texte": "2 semaines"}])
        # La dose précède le nom : chaque rythme reste avec son médicament.
        rx, _ = self.lire("1 g d'Alpha trois fois par jour et 100 mg de Bravo le soir", "Alpha", "Bravo")
        self.assertEqual([(r["dose"], r["rythme"]) for r in rx], [("1 g", "trois fois par jour"), ("100 mg", "le soir")])

    def test_consigne_finale_ambigue_non_attribuee(self):
        rx, doutes = self.lire("Alpha et Bravo matin et soir pendant 5 jours", "Alpha", "Bravo")
        self.assertEqual(rx, [{"produit": "Alpha"}, {"produit": "Bravo"}])
        self.assertTrue(doutes)

    def test_noms_refuses(self):
        for nom in ("Antalgiques", "collyre", "pansement compressif", "II", "ibuprofène"):
            passage = "Antalgiques palier II, collyre" if nom != "pansement compressif" else "soins"
            self.assertIsNone(structuration.verifier_prescription({"produit": nom}, passage))


class AllergieTests(unittest.TestCase):
    def test_statuts(self):
        for citation, statut in [
            ("Allergie à la pénicilline.", "confirmée"), ("Possible allergie au latex", "suspectée"),
            ("Allergies : pénicilline ?", "suspectée"), ("Pas d'allergie connue", "absence explicite"),
            ("Allergies : 0", "absence explicite"), ("Allergies : non renseigné", "non renseignée"),
            ("Allergie à l'iode, pas d'allergie au latex", "à vérifier"),
        ]:
            with self.subTest(citation=citation):
                self.assertEqual(regles.statut_allergie(citation), statut)
        self.assertEqual(regles.bilan_allergies([])[0], "non renseignée")

    def alertes(self, allergies=(), prescriptions=(), synthese=None, champs=None):
        r = {"allergies_detail": regles.bilan_allergies(list(allergies))[1], "synthese": synthese,
             "prescriptions": list(prescriptions), "champs": champs or {}}
        return [a["message"] for a in regles.chercher_alertes(r) if a["type"] == "contradiction"]

    def test_contradictions(self):
        self.assertEqual(len(self.alertes(["Pas d'allergie.", "Allergie à l'iode."])), 1)
        self.assertEqual(self.alertes(["Pas d'allergie au latex.", "Allergie à l'iode."]), [])
        rx = regles.rattacher("Tramadol 50 mg", ["Tramadol"])[0]
        self.assertEqual(len(self.alertes(["Allergies : iode et tramadol"], rx)), 1)
        self.assertEqual(self.alertes(["Pas d'allergie au tramadol"], rx), [])
        self.assertEqual(len(self.alertes(synthese="Mastectomie gauche.",
                                          champs={"Motif": ["Tumeur du sein droit"]})), 1)


class CompteRenduTests(unittest.TestCase):
    def test_dictee_sans_titres(self):
        self.assertIsNone(regles.sections("Les suites sont simples. Je prescris du paracétamol."))

    def test_compte_rendu(self):
        # Qwen propose aussi une classe et un médicament d'entrée : le code les refuse.
        reponse = medicaments((1, "PARACETAMOL 1g"), (2, "Antalgiques"), (1, "LOSARTAN"))
        with patch.object(structuration, "demander_qwen", return_value=reponse) as qwen:
            r = structuration.structurer(COMPTE_RENDU)
        self.assertEqual(qwen.call_count, 1)
        self.assertEqual([rx["produit"] for rx in r["prescriptions"]], ["PARACETAMOL"])
        self.assertEqual((r["prescriptions"][0]["quantite"], r["prescriptions"][0]["rythme"]), ("1 cp", "x 4 par jour"))
        self.assertEqual(r["champs"]["Traitement habituel"], ["LOSARTAN 50 mg/j"])
        self.assertEqual(r["allergies"], ["Allergie à la pénicilline."])
        self.assertEqual(r["statut_allergies"], "confirmée")
        self.assertEqual(r["synthese"], "mastectomie droite sans complication.")
        self.assertEqual(len(r["champs"]["Planification des soins"]), 2)
        self.assertIn("Antalgiques de palier 1", r["a_relire"])

    def test_chaque_information_a_sa_source(self):
        with patch.object(structuration, "demander_qwen", return_value=medicaments((1, "PARACETAMOL"))):
            r = structuration.structurer(COMPTE_RENDU)
        citations = (r["synthese"].splitlines() + r["allergies"] + r["a_relire"]
                     + [x for lignes in r["champs"].values() for x in lignes]
                     + [rx["source"] for rx in r["prescriptions"]])
        for citation in citations:
            self.assertIn(citation, COMPTE_RENDU)

    def test_reponse_illisible_ne_perd_rien(self):
        with patch.object(structuration, "demander_qwen", return_value=None):
            r = structuration.structurer(COMPTE_RENDU)
        self.assertEqual(r["prescriptions"], [])
        self.assertTrue(any("PARACETAMOL" in x for x in r["a_relire"]))


if __name__ == "__main__":
    unittest.main()
