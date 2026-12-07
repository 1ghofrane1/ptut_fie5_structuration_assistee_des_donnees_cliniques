"""Régressions cliniques sur les propositions issues d'une dictée fictive."""

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "worker"))
import structuration


class StructurationTests(unittest.TestCase):
    def test_classement_llm_conserve_la_phrase_originale(self):
        source = "Présentation pour néoplasie mammaire."
        with patch.object(structuration, "demander_qwen",
                          return_value={"faits": [{"rubrique": "motif", "citation": source}]}):
            resultat = structuration.structurer(source)
        self.assertEqual(resultat["champs"]["Motif"], [source])

    def test_classement_llm_incoherent_reste_a_relire(self):
        source = "Présentation pour néoplasie mammaire."
        with patch.object(structuration, "demander_qwen",
                          return_value={"faits": [{"rubrique": "motif", "citation": "texte inventé"}]}):
            resultat = structuration.structurer(source)
        self.assertEqual(resultat["a_relire"], [source])
        self.assertEqual(resultat["champs"], {})

    def test_allergie_inventee_par_classement_rejetee(self):
        source = "Présentation pour néoplasie mammaire."
        with patch.object(structuration, "demander_qwen",
                          return_value={"faits": [{"rubrique": "allergie", "citation": source}]}):
            resultat = structuration.structurer(source)
        self.assertEqual(resultat["allergies"], [])
        self.assertEqual(resultat["a_relire"], [source])

    def test_phrase_mixte_repartie_sans_perdre_la_source(self):
        texte = (
            "Une biopsie du sein a été réalisée, les suites sont simples. "
            "Une infirmière passera demain et la patiente doit appeler si elle a de la fièvre."
        )
        with patch.object(structuration, "demander_qwen", side_effect=AssertionError("LLM inutile")):
            resultat = structuration.structurer(texte)
        self.assertEqual(resultat["champs"]["Actes et examens"],
                         ["Une biopsie du sein a été réalisée"])
        self.assertEqual(resultat["synthese"], "les suites sont simples.")
        self.assertEqual(resultat["champs"]["Planification des soins"],
                         ["Une infirmière passera demain"])
        self.assertEqual(resultat["champs"]["Surveillance et contacts"],
                         ["la patiente doit appeler si elle a de la fièvre."])
        self.assertEqual(resultat["a_relire"], [])

    def test_information_absente_non_inventee(self):
        with patch.object(structuration, "demander_qwen", side_effect=AssertionError("LLM inutile")):
            resultat = structuration.structurer("Les suites opératoires ont été simples. Produit B.")
        self.assertEqual(resultat["allergies"], [])
        self.assertIsNone(resultat["prescriptions"][0]["duree_jours"])

    def test_phrase_allergie_et_traitement_reste_a_relire(self):
        source = "Allergie possible au traitement habituel, à confirmer."
        with patch.object(structuration, "demander_qwen", return_value={"faits": [
            {"rubrique": "allergie", "citation": source},
            {"rubrique": "traitement_habituel", "citation": source},
        ]}):
            resultat = structuration.structurer(source)
        self.assertEqual(resultat["allergies"], [])
        self.assertEqual(resultat["a_relire"], [source])

    def test_prescription_llm_verifiee_contre_la_phrase(self):
        source = "À la sortie, paracétamol 1 g par voie orale trois fois par jour pendant cinq jours."
        proposition = {"prescriptions": [{
            "produit": "paracétamol", "dose": "1 g", "rythme": "trois fois par jour",
            "voie": "intraveineuse", "condition": None, "duree_jours": 99,
            "source": "À la sortie",
        }]}
        with patch.object(structuration, "demander_qwen", return_value=proposition):
            resultat = structuration.structurer(source)
        rx = resultat["prescriptions"][0]
        self.assertEqual(rx["source"], source)
        self.assertEqual(rx["dose"], "1 g")
        self.assertEqual(rx["rythme"], "trois fois par jour")
        self.assertIsNone(rx["voie"])
        self.assertEqual(rx["duree_jours"], 5)

    def test_produit_invente_rejete(self):
        proposition = {"prescriptions": [{
            "produit": "amoxicilline", "dose": None, "rythme": None, "voie": None,
            "condition": None, "duree_jours": 5, "source": "Je prescris du doliprane."
        }]}
        with patch.object(structuration, "demander_qwen", return_value=proposition):
            resultat = structuration.structurer("Je prescris du doliprane.")
        self.assertEqual(resultat["prescriptions"], [])
        self.assertEqual(resultat["a_relire"], ["Je prescris du doliprane."])

    def test_duree_non_attribuee_a_deux_medicaments(self):
        source = "Je prescris paracétamol et ibuprofène pendant cinq jours."
        proposition = {"prescriptions": [
            {"produit": nom, "dose": None, "rythme": None, "voie": None,
             "condition": None, "duree_jours": 5, "source": source}
            for nom in ("paracétamol", "ibuprofène")
        ]}
        with patch.object(structuration, "demander_qwen", return_value=proposition):
            resultat = structuration.structurer(source)
        self.assertEqual(len(resultat["prescriptions"]), 2)
        self.assertTrue(all(rx["duree_jours"] is None for rx in resultat["prescriptions"]))
        self.assertEqual(resultat["a_relire"], [source])

    def test_dictee_audio_deux_produits_et_allergie_incertaine(self):
        texte = (
            "Madame Martin, hospitalisée pour une tumorectomie du sein gauche, "
            "l'intervention s'est déroulée sans difficulté. "
            "Le résultat de l'analyse de la pièce opératoire est encore en attente. "
            "A la sortie, je lui prescrit le produit D le matin pendant 5 jours "
            "et le produit F le soir. "
            "Madame Martin me signale qu'elle aurait déjà présenté une réaction au produit H. "
            "Une allergie est possible, cela reste à confirmer. "
            "Je reverrai Madame Martin en consultation dans une semaine pour contrôler la cicatrice."
        )
        def faits(passage):
            rubrique = "allergie" if "allergie" in passage else "actes_examens"
            return [(rubrique, passage)]
        with patch.object(structuration, "extraire_faits", side_effect=faits):
            resultat = structuration.structurer(texte)
        self.assertEqual([(rx["produit"], rx["duree_jours"])
                          for rx in resultat["prescriptions"]],
                         [("produit D", 5), ("produit F", None)])
        self.assertEqual(len(resultat["allergies"]), 2)
        self.assertIn("pièce opératoire", resultat["champs"]["Actes et examens"][1])
        self.assertIn("Planification des soins", resultat["champs"])
        self.assertEqual(resultat["a_relire"], [])

    def test_duree_finale_ambigue_entre_deux_produits(self):
        texte = "Je prescris produit D et produit F pendant cinq jours."
        with patch.object(structuration, "demander_qwen", side_effect=AssertionError("LLM inutile")):
            resultat = structuration.structurer(texte)
        self.assertEqual(len(resultat["prescriptions"]), 2)
        self.assertTrue(all(rx["duree_jours"] is None for rx in resultat["prescriptions"]))

    def test_doute_allergie_hors_citation_reste_dans_la_proposition(self):
        texte = "Allergie au produit H, cela reste possible."
        with patch.object(structuration, "extraire_faits",
                          return_value=[("allergie", "Allergie au produit H")]):
            resultat = structuration.structurer(texte)
        self.assertEqual(resultat["allergies"], [texte])
        self.assertEqual(resultat["a_relire"], [])

    def test_citation_partielle_conserve_contexte_clinique(self):
        texte = "Ce matin, la cicatrice est propre et la patiente rentre à domicile."
        with patch.object(structuration, "extraire_faits",
                          return_value=[("synthese", "la patiente rentre à domicile")]):
            resultat = structuration.structurer(texte)
        self.assertEqual(resultat["synthese"], texte)


if __name__ == "__main__":
    unittest.main()
