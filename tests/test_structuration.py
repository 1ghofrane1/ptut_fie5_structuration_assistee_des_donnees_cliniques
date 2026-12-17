"""Régressions cliniques sur les propositions issues d'une dictée fictive."""

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "worker"))
import structuration


class StructurationTests(unittest.TestCase):
    def test_revue_avant_sortie_et_suivi_futur(self):
        revue = "Je l'ai revue ce matin avant sa sortie."
        suivi = "Nous ferons le point sur la cicatrice et sur le résultat de l'analyse."
        with patch.object(structuration, "demander_qwen", side_effect=AssertionError("LLM inutile")):
            resultat = structuration.structurer(revue + " " + suivi)
        self.assertEqual(resultat["synthese"], revue)
        self.assertEqual(resultat["champs"], {"Planification des soins": [suivi]})

    def test_sortie_whisper_sans_pendant(self):
        with patch.object(structuration, "demander_qwen", side_effect=AssertionError("LLM inutile")):
            for texte in ("produit A, 7 jours, produit B", "Produit A, sept jours, produit B."):
                lignes = structuration.structurer(texte)["prescriptions"]
                self.assertEqual([(r["produit"].lower(), r["duree_jours"]) for r in lignes],
                                 [("produit a", 7), ("produit b", None)])

    def test_prescriptions_dans_l_ordre_de_la_dictee(self):
        texte = "Je prescris du paracétamol pendant trois jours. Produit B."
        with patch.object(structuration, "demander_qwen",
                          return_value={"prescriptions": [{"produit": "paracétamol"}]}):
            lignes = structuration.structurer(texte)["prescriptions"]
        self.assertEqual([r["produit"] for r in lignes], ["paracétamol", "Produit B"])

    def test_prescription_niee_ou_arretee(self):
        for phrase in ("Je ne prescris pas le produit A.",
                       "Je prescris pas le produit A et le produit B pendant 3 jours.",
                       "Ne plus prendre le produit A.",
                       "Aucun traitement prescrit à la sortie.",
                       "Arrêt du produit A."):
            with self.subTest(phrase=phrase), patch.object(
                    structuration, "demander_qwen", side_effect=AssertionError("LLM inutile")):
                resultat = structuration.structurer(phrase)
                self.assertEqual(resultat["prescriptions"], [])
                self.assertEqual(resultat["a_relire"], [phrase])

    def test_negation_non_rattachee_a_la_prise(self):
        texte = "Produit A pendant trois jours. Pas de prise le soir."
        with patch.object(structuration, "demander_qwen", side_effect=AssertionError("LLM inutile")):
            resultat = structuration.structurer(texte)
        self.assertIsNone(resultat["prescriptions"][0]["rythme"])
        self.assertEqual(resultat["a_relire"], ["Pas de prise le soir."])

    def test_acte_futur_distingue_de_l_acte_realise(self):
        fait = "La tumorectomie a été réalisée sans difficulté."
        futur = "Une biopsie est prévue demain."
        resultat = structuration.structurer(fait + " " + futur)
        self.assertEqual(resultat["champs"], {
            "Actes et examens": [fait], "Planification des soins": [futur]})

    def test_actes_ecartes_et_diagnostics_incertain_a_relire(self):
        for phrase in ("La mastectomie n'a pas été réalisée.", "Biopsie annulée.",
                       "Pas de biopsie.", "Suspicion de cancer du sein gauche.",
                       "La lésion reste à confirmer."):
            with self.subTest(phrase=phrase), patch.object(
                    structuration, "demander_qwen", side_effect=AssertionError("LLM inutile")):
                resultat = structuration.structurer(phrase)
                self.assertEqual(resultat["champs"], {})
                self.assertEqual(resultat["a_relire"], [phrase])

    def test_dose_et_produit_ne_sont_pas_des_sous_chaines(self):
        passage = "Je prescris le produit Alpha 15 mg."
        verifier = structuration.verifier_prescription
        self.assertIsNone(verifier({"produit": "produit A"}, passage))
        # La dose proposée par Qwen n'est jamais reprise : elle est relue dans le passage.
        with patch.object(structuration, "demander_qwen",
                          return_value={"prescriptions": [{"produit": "produit Alpha", "dose": "5 mg"}]}):
            lignes, _ = structuration.extraire_prescriptions_libres(passage)
        self.assertEqual(lignes[0]["dose"], "15 mg")
        self.assertFalse(structuration.contient_terme("1,5 mg", "5 mg"))

    def test_resultat_prevu_ne_devient_pas_une_biopsie_future(self):
        phrase = "Le résultat de la biopsie est prévu demain."
        resultat = structuration.structurer(phrase)
        self.assertEqual(resultat["a_relire"], [phrase])
        self.assertFalse(resultat["champs"])

    def test_duree_de_suivi_non_rattachee_au_produit(self):
        phrase = "Consultation pendant trois jours."
        resultat = {"prescriptions": [{"source": "Produit B.", "duree_jours": None}],
                    "a_relire": [phrase]}
        with patch.object(structuration, "demander_qwen", side_effect=AssertionError("LLM inutile")):
            structuration.completer_prescriptions_contextuelles("Produit B. " + phrase, resultat)
        self.assertIsNone(resultat["prescriptions"][0]["duree_jours"])
        self.assertEqual(resultat["a_relire"], [phrase])

    def test_duree_et_dose_dans_une_phrase(self):
        for indication, jours, autre in [
            ("encore trois jours", 3, None), ("deux semaines", None, "2 semaines"),
            ("un mois", None, "1 mois"), ("3", None, None),
            ("3 jours puis 2 semaines", None, None),
        ]:
            with self.subTest(indication=indication):
                phrase = f"Produit A pendant {indication}, à raison d'un comprimé matin et soir."
                sortie = {"prescriptions": [{"produit": "Produit A", "source": phrase}]}
                with patch.object(structuration, "demander_qwen", return_value=sortie):
                    lignes, revoir = structuration.extraire_prescriptions_libres(phrase)
                self.assertIsNone(lignes[0]["dose"])
                self.assertEqual(lignes[0]["quantite"], "un comprimé")
                self.assertEqual(lignes[0]["duree_jours"], jours)
                self.assertEqual(lignes[0].get("duree_texte"), autre)
                self.assertEqual(revoir, jours is None and autre is None)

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
        # La voie inventée est remplacée par celle qui est écrite dans la phrase.
        self.assertEqual(rx["voie"], "orale")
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

    def test_lien_entre_phrases_avec_preuves(self):
        texte = "Je prescris le produit A. Un comprimé le soir pendant trois jours."
        resultat = {"prescriptions": [{"produit": "produit A", "source": "Je prescris le produit A.",
                                      "dose": None, "rythme": None, "voie": None,
                                      "duree_jours": None, "condition": None}],
                    "a_relire": ["Un comprimé le soir pendant trois jours."]}
        reponse = {"relation": "meme_prescription", "dose": "Un comprimé",
                   "rythme": "le soir", "voie": None, "duree": "pendant trois jours",
                   "condition": None}
        with patch.object(structuration, "demander_qwen", return_value=reponse):
            structuration.completer_prescriptions_contextuelles(texte, resultat)
        rx = resultat["prescriptions"][0]
        self.assertEqual((rx["quantite"], rx["rythme"], rx["duree_jours"]),
                         ("Un comprimé", "le soir", 3))
        self.assertEqual(rx["source"], texte)
        self.assertEqual(resultat["a_relire"], [])

    def test_lien_ambigu_reste_a_relire(self):
        texte = "Je prescris le produit A et le produit B. Deux comprimés le soir pendant trois jours."
        resultat = {"prescriptions": [
            {"produit": nom, "source": "Je prescris le produit A et le produit B.",
             "dose": None, "rythme": None, "voie": None, "duree_jours": None,
             "condition": None} for nom in ("produit A", "produit B")],
            "a_relire": ["Deux comprimés le soir pendant trois jours."]}
        with patch.object(structuration, "demander_qwen", side_effect=AssertionError("Lien ambigu")):
            structuration.completer_prescriptions_contextuelles(texte, resultat)
        self.assertTrue(all(rx["duree_jours"] is None for rx in resultat["prescriptions"]))
        self.assertEqual(resultat["a_relire"], ["Deux comprimés le soir pendant trois jours."])

    def test_preuve_inventee_ne_complete_pas_la_prescription(self):
        texte = "Je prescris le produit A. Un comprimé le soir."
        resultat = {"prescriptions": [{"produit": "produit A", "source": "Je prescris le produit A.",
                                      "dose": None, "rythme": None, "voie": None,
                                      "duree_jours": None, "condition": None}],
                    "a_relire": ["Un comprimé le soir."]}
        reponse = {"relation": "meme_prescription", "dose": "deux comprimés",
                   "rythme": None, "voie": None, "duree": "pendant cinq jours",
                   "condition": None}
        with patch.object(structuration, "demander_qwen", return_value=reponse):
            structuration.completer_prescriptions_contextuelles(texte, resultat)
        self.assertIsNone(resultat["prescriptions"][0]["duree_jours"])
        self.assertEqual(resultat["prescriptions"][0]["quantite"], "Un comprimé")
        self.assertEqual(resultat["a_relire"], [])


if __name__ == "__main__":
    unittest.main()
