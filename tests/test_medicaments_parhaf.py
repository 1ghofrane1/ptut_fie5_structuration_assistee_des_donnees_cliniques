"""Contrôles du corpus local, sans Ollama ni accès à Internet."""
import json
import unittest

from medicaments_parhaf import CORPUS, REV
from comparer_qwen import comparer


class CorpusMedicaments(unittest.TestCase):
    def setUp(self):
        self.cas = json.loads(CORPUS.read_text(encoding='utf8'))

    def test_origine_et_structure(self):
        self.assertEqual(len(self.cas), 12)
        self.assertEqual(len({c['id'] for c in self.cas}),12)
        self.assertEqual(len({c['parhaf']['document'] for c in self.cas}),7)
        for c in self.cas:
            self.assertEqual(c['parhaf']['revision'],REV)
            self.assertGreater(c['bdpm']['denominations_compatibles'],0)
            self.assertNotIn('produit ', c['texte'].lower())

    def test_entree_et_sortie(self):
        self.assertEqual(sum(bool(c['prescriptions']) for c in self.cas),10)
        for c in self.cas:
            if c['prescriptions']:
                self.assertTrue(c['texte'].startswith('Traitement de sortie'))
                for rx in c['prescriptions']:
                    for champ in ('produit','dose','rythme','condition','voie'):
                        if champ in rx:
                            self.assertIn(rx[champ],c['texte'])
            else:
                self.assertTrue(c['texte'].startswith("Traitement à l'entrée"))
                self.assertTrue(c['rubriques'])

    def test_duree_ajoutee_compte_comme_ecart(self):
        cas = next(c for c in self.cas if c['id']=='condition_seule')
        rx = dict(cas['prescriptions'][0], duree_jours=3)
        score = comparer(cas, dict(champs={}, allergies=[],synthese=None,
                                   prescriptions=[rx],a_relire=[]))
        self.assertEqual(score['inattendus'],[('duree_jours','paracétamol','3')])
        self.assertEqual(score['manquants'],[])
