"""Le relais ne laisse sortir que des codes et répond sans Internet. Aucun appel réseau ici."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "infra/terminologie"))
import serveur_terminologie as relais

CONTROLE = "/r4/CodeSystem/$validate-code"


def demande(**valeurs):
    return json.dumps({"resourceType": "Parameters", "parameter": [
        {"name": nom, "valueString": valeur} for nom, valeur in valeurs.items()]}).encode()


class RelaisTests(unittest.TestCase):
    def setUp(self):
        dossier = tempfile.TemporaryDirectory()
        self.addCleanup(dossier.cleanup)
        for correctif in (patch.object(relais, "CACHE", Path(dossier.name)),
                          patch.object(relais, "print", create=True)):
            correctif.start()
            self.addCleanup(correctif.stop)

    def test_aucune_lettre_ne_sort(self):
        lettre = json.dumps({"resourceType": "Bundle", "type": "document"}).encode()
        patient = json.dumps({"resourceType": "Parameters", "parameter": [
            {"name": "resource", "resource": {"resourceType": "Patient"}}]}).encode()
        texte = json.dumps({"resourceType": "Parameters", "parameter": [
            {"name": "codeableConcept", "valueCodeableConcept": {"text": "Camille Martin"}}]}).encode()
        with patch.object(relais, "interroger", side_effect=AssertionError("sortie interdite")):
            for methode, chemin, corps in [
                ("POST", "/r4/Bundle", lettre), ("POST", CONTROLE, lettre), ("POST", CONTROLE, patient),
                ("POST", CONTROLE, texte), ("GET", "/r4/Patient?name=Martin", b""),
                ("GET", "/r4/ValueSet?name=Martin", b""), ("POST", CONTROLE, b"pas du JSON"),
            ]:
                with self.subTest(chemin=chemin):
                    self.assertEqual(relais.repondre(methode, chemin, corps)[0], 403)

    def test_cache_puis_hors_connexion(self):
        corps = demande(url="http://loinc.org", code="8648-8")
        with patch.object(relais, "interroger", return_value=(200, {"ok": True})):
            self.assertEqual(relais.repondre("POST", CONTROLE, corps), (200, {"ok": True}))
        with patch.object(relais, "interroger", side_effect=OSError):
            self.assertEqual(relais.repondre("POST", CONTROLE, corps), (200, {"ok": True}))
            inconnu = relais.repondre("POST", CONTROLE, demande(url="http://loinc.org", code="autre"))
            self.assertEqual(inconnu[0], 404)
            self.assertEqual(relais.repondre("GET", "/r4/ValueSet?url=x")[1]["total"], 0)

    def test_panne_publique_non_gardee(self):
        with patch.object(relais, "interroger", return_value=(503, {})):
            self.assertEqual(relais.repondre("GET", "/r4/CodeSystem?url=x")[1]["total"], 0)
        with patch.object(relais, "interroger", return_value=(200, {"ok": True})):
            self.assertEqual(relais.repondre("GET", "/r4/CodeSystem?url=x")[1], {"ok": True})

    def test_code_sans_systeme(self):
        liste = "/r4/ValueSet/$validate-code"
        for valeurs, ajoute in (({"code": "MORN"}, True), ({"code": "22253000", "system": "http://snomed.info/sct"}, False)):
            with patch.object(relais, "interroger", return_value=(200, {})) as public:
                relais.repondre("POST", liste, demande(url="http://hl7.org/fhir/ValueSet/event-timing", **valeurs))
            self.assertEqual(b"inferSystem" in public.call_args.args[2], ajoute)

    def test_codes_de_la_demonstration(self):
        with patch.object(relais, "interroger", side_effect=AssertionError("réponse locale attendue")):
            for code, attendu in (("sejour", True), ("invente", False)):
                r = relais.repondre("POST", CONTROLE, demande(url="urn:example:centre-demo:rubriques", code=code))[1]
                self.assertEqual(r["parameter"][0]["valueBoolean"], attendu)


if __name__ == "__main__":
    unittest.main()
