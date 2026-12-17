import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'worker'))
import regles as r
import structuration as w


class Fiabilite(unittest.TestCase):
    def test_passe_futur(self):
        for phrase in ("Ancien cancer du sein gauche.", "Sa mère a eu une mastectomie.",
                       "La biopsie n'a pas été réalisée.", "On ne peut exclure un cancer.",
                       "Ne jamais reprendre le traitement."):
            with self.subTest(phrase=phrase):
                self.assertEqual(w.structurer(phrase)['a_relire'], [phrase])
        for phrase in ("Biopsie programmée demain.", "Une mastectomie est prévue."):
            self.assertEqual(w.structurer(phrase)['champs'], {'Planification des soins': [phrase]})

    def test_chirurgie_programmee(self):
        # « Programmée » peut vouloir dire « non urgente » : l'opération est alors déjà faite.
        faites = ("Chirurgie programmée le 08/11/2025 sous anesthésie générale : mastectomie totale droite, sans complication.",
                  "Chirurgie programmée réalisée le 03/10/2025, sous anesthésie générale : mastectomie partielle droite.")
        a_venir = ("Chirurgie programmée le 12 janvier.", "Chirurgie programmée demain.",
                   "Chirurgie programmée dans trois semaines.", "Une nouvelle chirurgie programmée.",
                   "Chirurgie programmée le 12/01/2027 sous anesthésie générale : mastectomie droite.",
                   "Une intervention est programmée le 12 janvier.", "Mastectomie programmée en mars.")
        for phrase in faites:
            with self.subTest(phrase=phrase):
                self.assertFalse(w.acte_futur(phrase))
                self.assertNotEqual(w.orientation_prudente(phrase), "planification_soins")
        for phrase in a_venir:
            with self.subTest(phrase=phrase):
                self.assertEqual(w.orientation_prudente(phrase), "planification_soins")
        with patch.object(w, "demander_qwen", return_value={}):
            for motif in ("chirurgie programmée", "Foyer de CCIS du sein gauche. Tumorectomie programmée."):
                d = w.structurer_compte_rendu([("motif", motif)])
                self.assertEqual(d["champs"], {"Motif": [motif]})

    def test_rubriques(self):
        with patch.object(w,"demander_qwen",return_value={}):
            d=w.structurer_compte_rendu([('motif','Ancien cancer du sein gauche.'),
                ('examens','Une biopsie est prévue demain.'),('examens','Tumorectomie réalisée ce matin.')])
        self.assertNotIn('Motif', d['champs'])
        self.assertEqual(d['champs']['Actes et examens'],['Tumorectomie réalisée ce matin.'])
        self.assertIn('Planification des soins',d['champs'])

    def test_negations(self):
        for phrase in ("Elle nie toute allergie.","Elle n'a jamais été allergique au latex."):
            self.assertEqual(r.statut_allergie(phrase),'absence explicite')
        for phrase in ("On ne peut pas exclure une allergie au latex.",
                       "Pas d'allergie sauf au latex.", "Allergie non confirmée."):
            self.assertEqual(r.statut_allergie(phrase),'à vérifier')

    def test_alertes(self):
        def alertes(allergies, produits):
            rx=[r.rattacher(n,[n])[0][0] for n in produits]
            return r.chercher_alertes(dict(allergies_detail=r.bilan_allergies(allergies)[1],
                prescriptions=rx,synthese=None,champs={}))
        self.assertTrue(alertes(['Allergies : latex et paracétamol'],['Doliprane']))
        self.assertTrue(alertes([],['Efferalgan','paracétamol']))
        self.assertTrue(alertes(['Allergie au latex, pas d’allergie au latex'],[]))
        self.assertFalse(alertes(['Allergie au latex, pas d’allergie au paracétamol'],['Doliprane']))
        self.assertFalse(alertes(["Pas d'allergie au paracétamol"],['Doliprane']))

    def test_source(self):
        with patch.object(w,'structurer_dictee',return_value=dict(synthese='Inventé',a_relire=[],
                allergies=[],champs={},prescriptions=[])):
            with self.assertRaises(ValueError):
                w.structurer("Texte original.")

    def test_source_chiffres(self):
        for champ,valeur in (("dose","5 mg"),("duree_jours",12)):
            source="Alpha 15 mg pendant 2 jours"
            with self.assertRaises(w.SourceInvalide):
                w.verifier_sources(source,dict(synthese=None,allergies=[],a_relire=[],champs={},
                    prescriptions=[{"produit":"Alpha","source":source,champ:valeur}]))

    def test_prise_abregee(self):
        a,d=r.lire_attributs("1 comprimé le matin et 2 le soir pendant 3 jours")
        self.assertIsNone(a["quantite"])
        self.assertTrue(d)
        self.assertIn("2 le soir",a["rythme"])

    def test_paliers(self):
        rx,d=r.rattacher('Alpha 40 mg 1 cp par jour 2 mois puis 20 mg 1 cp par jour pendant 3 jours',['Alpha'])
        self.assertFalse(d)
        self.assertEqual(rx[0]['paliers'][0]['dose'],'20 mg')
        self.assertFalse(r.rattacher('Alpha 40 mg 1 cp par jour 2 mois puis 20 mg 1 cp par jour',['Alpha'])[0])
        self.assertEqual(r.lire_attributs("jusqu'au 12/06/2027")[0]['date_fin'],'12/06/2027')
        self.assertEqual(r.lire_attributs("le soir un comprimé par jour")[0]['rythme'],'le soir')
