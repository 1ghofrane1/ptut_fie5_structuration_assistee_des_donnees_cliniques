import unittest

from comparer_qwen import faits, bilan, comparer


class ComparaisonTests(unittest.TestCase):
    def test_inversion_des_produits(self):
        attendus = faits({}, [dict(produit='A', duree_jours=3), dict(produit='B', duree_jours=7)])
        obtenus = faits({}, [dict(produit='B', duree_jours=3), dict(produit='A', duree_jours=7)])
        self.assertEqual(sum((attendus & obtenus).values()), 2)
        self.assertEqual(sum((attendus - obtenus).values()), 2)

    def test_negation_et_citation(self):
        cas = dict(rubriques={'Allergies': ['Pas de réaction connue.']}, prescriptions=[])
        resultat = dict(champs={}, allergies=['Réaction connue.'], prescriptions=[], a_relire=[], synthese=None)
        score = comparer(cas, resultat)
        self.assertEqual(score['corrects'], 0)
        self.assertEqual(len(score['manquants']), 1)
        self.assertEqual(len(score['inattendus']), 1)

    def test_echec_non_exclu(self):
        lignes = [
            dict(appels=1, json_valides=1, secondes=1, corrects=1, manquants=[], inattendus=[]),
            dict(appels=1, json_valides=0, secondes=3, corrects=0, manquants=[('produit','a')],
                 inattendus=[], erreur='JSON invalide')]
        score = bilan('test', lignes)
        self.assertEqual(score['f1'], 0.667)
        self.assertEqual(score['exacts'], 1)
        self.assertEqual(score['echecs'], 1)
        self.assertEqual(score['mediane_s'], 2)

    def test_doublon(self):
        reference = faits({'Motif':['Texte.']}, [])
        double = faits({'Motif':['texte', 'texte']}, [])
        self.assertEqual(sum((double-reference).values()), 1)
