"""Une requête Ollama par compte rendu intégral. Aucune dépendance au worker."""
import argparse
import hashlib
import json
from pathlib import Path
from time import perf_counter
from urllib.request import Request, urlopen
from references import ROOT, documents, SHA

MODELES=['qwen2.5:7b','qwen2.5:3b']+[f'fyrstain-partages:{t}b' for t in ['0.6','1.7','4','8']]
OPTIONS={'temperature':0,'num_ctx':4096,'num_predict':768,'seed':42}
BASE='http://127.0.0.1:11434/api/'
CONSIGNE=(ROOT/'consigne.txt').read_text(encoding='utf8').strip()
def sha(s):
    return hashlib.sha256(s.encode('utf8')).hexdigest()

def api(route,data=None):
    req=Request(BASE+route, data=json.dumps(data).encode() if data else None,
                headers={'Content-Type':'application/json'})
    with urlopen(req,timeout=420) as r:
        return json.load(r)

def prompt(texte):
    return CONSIGNE+'\n<compte_rendu>\n'+texte+'\n</compte_rendu>'

def tester(modele,dossier):
    tags={x['name']:x for x in api('tags')['models']}
    if modele not in tags:
        raise ValueError('Modèle absent localement : '+modele)
    info=tags[modele]
    conf={'modele':modele,'digest':info['digest'],'quantification':info['details']['quantization_level'],
          'ollama':api('version')['version'],'options':OPTIONS,'archive':SHA,'consigne':sha(CONSIGNE),
          'reference':sha((ROOT/'reference.json').read_text(encoding='utf8'))}
    repertoire=dossier/modele.replace(':','-')
    repertoire.mkdir(exist_ok=True,parents=True)
    charge=False
    for i,texte in documents().items():
        fichier=repertoire/f'{i:05d}.json'
        message=prompt(texte)
        if fichier.exists():
            ancien=json.loads(fichier.read_text(encoding='utf8'))
            if ancien['config']!=conf or ancien['entree']!=sha(message):
                raise ValueError('Protocole modifié, utiliser un nouveau dossier.')
            continue
        if not charge:
            api('generate',dict(model=modele,stream=False,options=OPTIONS))
            charge=True
        debut=perf_counter()
        resultat=api('chat',dict(model=modele,stream=False,options=OPTIONS,
                     messages=[dict(role='user',content=message)]))
        secondes=round(perf_counter()-debut,3)
        if not resultat.get('done') or 'message' not in resultat:
            raise ValueError('Réponse incomplète du serveur')
        ligne=dict(config=conf,document=i,entree=sha(message),secondes=secondes,brut=resultat)
        temporaire=fichier.with_suffix('.tmp')
        temporaire.write_text(json.dumps(ligne,ensure_ascii=False,indent=2),encoding='utf8')
        temporaire.replace(fichier)
        print(modele,i,secondes,resultat.get('prompt_eval_count'),resultat.get('eval_count'),
              resultat.get('done_reason'),flush=True)
    if charge:
        api('generate',dict(model=modele,stream=False,keep_alive=0))

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('modeles',nargs='*',default=MODELES)
    parser.add_argument('--sortie',type=Path,default=ROOT/'sorties')
    args=parser.parse_args()
    for model in args.modeles:
        if model not in MODELES:
            parser.error('Modèle hors protocole')
        tester(model,args.sortie)
