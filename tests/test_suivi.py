"""Suivi après la sortie, côté et délais : règles du worker, sans appel à Qwen."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "worker"))
from suivi import lire_cote, lire_echeance, lire_passage, lire_suivi


def lire(texte, planifie=True):
    return [(p["type"], p["libelle"], p["intervenant"], p["statut"]) for p in lire_passage(texte, planifie)]


class ExamenTests(unittest.TestCase):
    def test_statut_reel(self):
        for texte, statut in [
            ("Le résultat anatomopathologique est en attente.", "Résultat en attente"),
            ("L'analyse de la pièce n'est pas revenue.", "Résultat en attente"),
            ("Le résultat anatomopathologique est attendu demain.", "Résultat en attente"),
            ("Résultat provisoire de l'examen histologique : bénin.", "Résultat partiel"),
        ]:
            self.assertEqual(lire(texte, False), [("examen", "Examen anatomopathologique", None, statut)], texte)
        self.assertEqual(lire("Une biopsie est prévue demain."), [("examen", "Biopsie", None, "À réaliser")])

    def test_rien_en_attente(self):
        for texte in ("Aucun résultat en attente.", "L'examen anatomopathologique retrouve un carcinome.",
                      "Une tumorectomie a été réalisée.", "Elle est en attente d'une place."):
            self.assertEqual(lire(texte, False), [], texte)

    def test_acte_et_examen_separes(self):
        p, = lire_passage("Tumorectomie réalisée, le résultat anatomopathologique est en attente.", False)
        self.assertEqual(p["source"], "le résultat anatomopathologique est en attente.")


class SoinTests(unittest.TestCase):
    def test_soin_professionnel_lieu_delai(self):
        p, = lire_passage("Une infirmière refera le pansement à domicile dans deux jours.", True)
        self.assertEqual((p["libelle"], p["intervenant"], p["lieu"], p["echeance"]["valeur"], p["echeance"]["unite"]),
                         ("Pansement", "infirmière", "Domicile", 2, "jours"))

    def test_frequence_du_bon_soin(self):
        p, = lire_passage("IDE à domicile pour Lovenox tous les jours, et changement de pansement tous les 2 jours", True)
        self.assertEqual(p["frequence"], "tous les 2 jours")

    def test_pas_de_soin(self):
        for texte in ("Pas de pansement à domicile.", "Pansement propre.", "Surveillance du pansement",
                      "Elle retourne à domicile."):
            self.assertEqual(lire(texte), [], texte)


class ConsultationTests(unittest.TestCase):
    def test_conseil_prevision_rendez_vous(self):
        for texte, qui, statut in [
            ("Une consultation de sénologie est prévue dans dix jours.", "sénologie", "Prévue"),
            ("Je recommande une consultation d'oncogénétique.", "oncogénétique", "Recommandée"),
            ("Consultation d'oncologie à prévoir dans un mois.", "oncologie", "Recommandée"),
            ("Rendez-vous confirmé avec le Dr Noé Petit le 8 janvier à 14h30.", "Dr Noé Petit", "Rendez-vous confirmé"),
            ("Rendez-vous à confirmer le 12/01/2027 à 9h.", None, "Prévue"),
        ]:
            (_, _, q, s), = lire(texte)
            self.assertEqual((q, s), (qui, statut), texte)

    def test_pas_de_consultation_future(self):
        for texte in ("La consultation est annulée.", "Consulter si fièvre.", "Elle a été vue en consultation.",
                      "Consignes de reconsultation aux urgences."):
            self.assertEqual(lire(texte), [], texte)

    def test_deux_informations_dans_une_phrase(self):
        texte = "Une infirmière refera le pansement dans deux jours et une consultation de sénologie est prévue dans dix jours."
        propositions = lire_passage(texte, True)
        self.assertEqual([(p["type"], p["echeance"]["valeur"]) for p in propositions], [("soin", 2), ("consultation", 10)])
        self.assertTrue(all(p["source"] in texte for p in propositions))

    def test_conclusion(self):
        r = {"champs": {}, "synthese": "Suites simples. Retour à domicile, consultation prévue dans 15 jours.", "a_relire": []}
        self.assertEqual([p["type"] for p in lire_suivi(r)["suivi"]], ["consultation"])
        r["synthese"] = "Consultation en 2019 pour mastopathie."
        self.assertEqual(lire_suivi(r)["suivi"], [])


class DateTests(unittest.TestCase):
    def test_delais(self):
        for texte, valeur, unite, repere in [
            ("demain", 1, "jours", "dictée"), ("après-demain", 2, "jours", "dictée"), ("ce matin", 0, "jours", "dictée"),
            ("hier", -1, "jours", "dictée"), ("dans trois jours", 3, "jours", None), ("dans 48h", 2, "jours", None),
            ("dans une semaine", 1, "semaines", None), ("10 jours après la sortie", 10, "jours", "sortie"),
            ("dans 1 mois après l'intervention", 1, "mois", "intervention"), ("consultation à J10", 10, "jours", "intervention"),
        ]:
            e = lire_echeance(texte)
            self.assertEqual((e["valeur"], e["unite"], e["repere"]), (valeur, unite, repere), texte)

    def test_dates(self):
        self.assertEqual(lire_echeance("le 03/05/2027")["date"], "2027-05-03")
        self.assertEqual(lire_echeance("le 1er février 2027 à 9h")["heure"], "09:00")
        # L'année absente n'est pas devinée par le worker.
        self.assertEqual(lire_echeance("le 8 janvier")["date"], "--01-08")

    def test_formules_vagues_sans_date(self):
        for texte in ("dans 8 à 10 jours", "sous 4 à 6 semaines", "dans une quinzaine de jours", "la semaine prochaine",
                      "mardi", "dans quelques jours", "le 03/05/2027 ou le 04/05/2027"):
            e = lire_echeance(texte)
            self.assertEqual((e["valeur"], e["date"]), (None, None), texte)
        self.assertIsNone(lire_echeance("tous les deux jours jusqu'à la consultation de J10"))
        self.assertIsNone(lire_echeance("le 45/13/2027"))


class CoteTests(unittest.TestCase):
    def test_cote_explicite(self):
        for texte, cote in [("cancer du sein gauche", "gauche"), ("curage axillaire droits", "droite"),
                            ("réduction mammaire bilatérale", "bilatéral"), ("chirurgie des deux seins", "bilatéral"),
                            ("mastectomie", None), ("sein gauche et sein droit", "à préciser")]:
            self.assertEqual(lire_cote([texte]), cote, texte)

    def test_coherence(self):
        def comparer(motif, acte):
            return lire_suivi({"champs": {"Motif": [motif], "Actes et examens": [acte]}})["lateralite"]
        self.assertTrue(comparer("Cancer du sein gauche", "Tumorectomie du sein gauche")["coherente"])
        contradiction = comparer("Cancer du sein gauche", "Tumorectomie du sein droit")
        self.assertIs(contradiction["coherente"], False)
        self.assertIsNone(contradiction["opere"])
        self.assertIsNone(comparer("Cancer du sein gauche", "Tumorectomie")["coherente"])

    def test_date_de_l_acte(self):
        def acte(*textes):
            return lire_suivi({"champs": {"Actes et examens": list(textes)}})["date_acte"]
        self.assertEqual(acte("Une tumorectomie a été réalisée ce matin.")["valeur"], 0)
        self.assertEqual(acte("Chirurgie le 03/10/2025 : mastectomie droite.")["date"], "2025-10-03")
        self.assertIsNone(acte("Tumorectomie le 03/10/2025.", "Reprise au bloc, exérèse le 05/10/2025."))


if __name__ == "__main__":
    unittest.main()
