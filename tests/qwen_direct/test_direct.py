from unittest import TestCase
from unittest.mock import patch
import tempfile
import json
from pathlib import Path
import executer
from noter import noter, decoder, conforme, metriques, CHAMPS, ROOT

REF=json.loads((ROOT/'reference.json').read_text(encoding='utf8'))

def reponse(texte):
    return dict(message=dict(content=texte),done_reason='stop')

class TestDirect(TestCase):
    def test_un_appel_sans_schema(self):
        appels=[]
        def serveur(url,corps=None):
            if url=='tags':
                return {'models':[dict(name='modele',digest='test',details={'quantization_level':'Q4_K_M'})]}
            if url=='version':
                return {'version':'test'}
            if url=='chat':
                appels.append(corps)
                return dict(done=True,message=dict(content='sortie telle quelle'))
        with tempfile.TemporaryDirectory() as d, patch.object(executer,'api',serveur), \
             patch.object(executer,'documents',return_value={47:'Début\ncorps complet\nFin'}):
            executer.tester('modele',Path(d))
            executer.tester('modele',Path(d))
            self.assertEqual(len(appels),1)
            self.assertEqual(set(appels[0]),{'model','messages','options','stream'})
            self.assertEqual(appels[0]['messages'],[{'role':'user','content':executer.prompt('Début\ncorps complet\nFin')}])
            brut=json.loads((Path(d)/'modele/00047.json').read_text(encoding='utf8'))['brut']
            self.assertEqual(brut['message']['content'],'sortie telle quelle')

    def test_donnees_de_reference(self):
        self.assertEqual(len(REF),12)
        for ref in REF.values():
            self.assertTrue(conforme(ref))
            n=noter(ref,reponse(json.dumps(ref)))
            self.assertTrue(n['exact'])
            self.assertEqual(metriques([n],CHAMPS)['f1'],1)

    def test_pas_de_reparation(self):
        ref=REF['113']
        r=reponse(chr(96)*3+'json\n'+json.dumps(ref)+'\n'+chr(96)*3)
        self.assertFalse(noter(ref,r)['conforme'])
        self.assertTrue(noter(ref,r,True)['exact'])
        self.assertIsNone(decoder('{"motif":"x","motif":"y"}'))
        self.assertIsNone(decoder('xxx '+json.dumps(ref)))

    def test_changement_de_cote(self):
        ref=REF['313']
        n=noter(ref,reponse(json.dumps(dict(ref,cote='droite'))))
        self.assertEqual(n['absents'],[('cote','gauche')])
        self.assertEqual(n['ajouts'],[('cote','droite')])

    def test_durees_inversees(self):
        ref=REF['385']
        obj=json.loads(json.dumps(ref))
        a,b=obj['prescriptions']
        a['duree'],b['duree']=b['duree'],a['duree']
        n=noter(ref,reponse(json.dumps(obj)))
        self.assertEqual(len(n['ajouts']),2)
        self.assertEqual(len(n['absents']),2)
        self.assertFalse(n['exact'])

    def test_manquant_ou_tronque(self):
        ref=REF['99']
        obj=dict(ref)
        del obj['controle']
        n=noter(ref,reponse(json.dumps(obj)))
        self.assertTrue(n['json'])
        self.assertFalse(n['conforme'])
        r=reponse(json.dumps(ref))
        r['done_reason']='length'
        self.assertFalse(noter(ref,r)['conforme'])
