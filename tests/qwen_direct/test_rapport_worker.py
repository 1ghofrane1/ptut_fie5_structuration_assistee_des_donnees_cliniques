import json
from unittest import TestCase
from unittest.mock import patch

import evaluer_worker
from noter import CHAMPS, ROOT, metriques
from rapport_worker import (COMMUNS, convertir, erreurs_prescriptions, noter_tolerant,
                            verdict_allergie)

REF = json.loads((ROOT / "reference.json").read_text(encoding="utf8"))


def sortie_worker(**champs):
    base = {"synthese": None, "allergies": [], "prescriptions": [], "champs": {},
            "a_relire": [], "alertes": []}
    return dict(base, **champs)


class TestRapportWorker(TestCase):
    def test_reference_parfaite(self):
        for numero, ref in REF.items():
            self.assertEqual(metriques([noter_tolerant(ref, ref)], CHAMPS)["f1"], 1)
            self.assertEqual(verdict_allergie(numero, ref, ref), "correct")
            self.assertEqual(erreurs_prescriptions(ref, ref)["details"], [])

    def test_conversion(self):
        lu = convertir(sortie_worker(
            synthese="Suites simples.\nConclusion : RMD par prothèse, RAD J2",
            champs={"Motif": ["Motif d'hospitalisation : reconstruction mammaire différée par prothèse"]},
            allergies=["-   Aucune allergie connue"],
            prescriptions=[{"produit": "Paracétamol", "dose": "1 g", "rythme": "/6h", "voie": None,
                            "condition": None, "duree_jours": None, "source": "x"}]))
        n = noter_tolerant(REF["99"], lu)
        self.assertEqual((n["absents"], n["ajouts"]), ([], []))

    def test_durees(self):
        rx = {"produit": "A", "duree_jours": 1}
        self.assertEqual(convertir(sortie_worker(prescriptions=[rx]))["prescriptions"][0]["duree"], "1 jour")
        rx = {"produit": "A", "duree_jours": None, "duree_texte": "3 mois"}
        self.assertEqual(convertir(sortie_worker(prescriptions=[rx]))["prescriptions"][0]["duree"], "3 mois")

    def test_erreurs_prescriptions(self):
        obtenu = {"prescriptions": [{"nom": "DOLIPRANE", "dose": "500 mg", "duree": "4 jours"},
                                    {"nom": "Losartan"}]}
        e = erreurs_prescriptions(REF["113"], obtenu)
        self.assertEqual(e["oublies"], ["LOVENOX", "ACUPAN"])
        self.assertEqual(e["ajoutes"], ["Losartan"])
        self.assertEqual(e["bilan"]["dose"]["différent"], 1)
        self.assertEqual(e["bilan"]["duree"]["ajouté"], 1)
        self.assertEqual(e["bilan"]["rythme"]["oublié"], 1)

    def test_allergies(self):
        def juger(numero, texte):
            return verdict_allergie(numero, REF[numero], {"allergies": texte})
        self.assertEqual(juger("47", "Allergie à l'aspartame"), "substance oubliée")
        self.assertEqual(juger("103", "PÉNICILLINE"), "correct")
        self.assertEqual(juger("54", "Allergie au latex"), "allergie inventée")
        self.assertEqual(juger("99", None), "absence d'allergie non relevée")
        self.assertEqual(juger("382", "0"), "correct")

    def test_champs_sans_equivalent(self):
        self.assertEqual(set(CHAMPS) - set(COMMUNS), {"cote", "controle"})

    def test_worker_chronometre_et_restaure(self):
        original = evaluer_worker.structuration.demander_qwen
        with patch.object(evaluer_worker.structuration, "structurer", side_effect=ValueError("test")):
            r = evaluer_worker.lire_avec_worker("texte")
        self.assertEqual(r["erreur"], "ValueError: test")
        self.assertIs(evaluer_worker.structuration.demander_qwen, original)
