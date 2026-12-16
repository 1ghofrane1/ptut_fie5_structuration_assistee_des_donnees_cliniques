"""Contrôle secondaire. Même texte en mode raw pour les six variantes, sans gabarit de dialogue."""
from executer import api, sha, MODELES, ROOT, OPTIONS, prompt, documents
from noter import noter, metriques, CHAMPS, ATTRIBUTS
from time import perf_counter
from pathlib import Path
import json
import argparse
import csv

from references import CAS
CHOIX = list(CAS)

def executer(modeles):
    DOSSIER.mkdir(exist_ok=True,parents=True)
    textes=documents()
    ids={m['name']:m['digest'] for m in api('tags')['models']}
    for modele in modeles:
        charge=False
        for i in CHOIX:
            if modele not in MODELES:
                raise ValueError(modele)
            fichier=DOSSIER/(modele.replace(':','-')+f'-{i:05d}.json')
            entree=prompt(textes[i])
            if fichier.exists():
                ancien=json.loads(fichier.read_text(encoding='utf8'))
                if (ancien['digest']!=ids[modele] or ancien['options']!=OPTIONS or
                    ancien['entree']!=sha(entree) or ancien['document']!=i or ancien['brut']['model']!=modele):
                    raise ValueError('Protocole modifié, utiliser un nouveau dossier.')
                continue
            if not charge:
                api('generate',dict(model=modele,stream=False,options=OPTIONS))
                charge=True
            debut=perf_counter()
            resultat=api('generate',dict(model=modele,stream=False,options=OPTIONS,
                                         raw=True,prompt=entree))
            if not resultat.get('done') or 'response' not in resultat:
                raise ValueError('Réponse incomplète')
            ligne=dict(document=i,entree=sha(entree),options=OPTIONS,digest=ids[modele],
                       secondes=round(perf_counter()-debut,2),brut=resultat)
            temporaire=fichier.with_suffix('.tmp')
            temporaire.write_text(json.dumps(ligne,ensure_ascii=False,indent=2),encoding='utf8')
            temporaire.replace(fichier)
            print(modele,i,ligne['secondes'],resultat['done_reason'],flush=True)
        if charge:
            api('generate',dict(model=modele,stream=False,keep_alive=0))

def bilan(modeles):
    refs=json.loads((ROOT/'reference.json').read_text(encoding='utf8'))
    textes=documents()
    lignes=[]
    for modele in modeles:
        nom=modele.replace(':','-')
        for mode in ('chat','raw'):
            notes=[]
            for i in CHOIX:
                d=json.loads((DOSSIER/f'{nom}-{i:05d}.json').read_text(encoding='utf8'))
                normal=json.loads((DOSSIER.parent/'sorties'/nom/f'{i:05d}.json').read_text(encoding='utf8'))
                if not (normal['entree']==d['entree']==sha(prompt(textes[i])) and
                        normal['config']['digest']==d['digest'] and d['options']==normal['config']['options']):
                    raise ValueError('Essais non comparables')
                resp=d['brut']
                obj=normal['brut'] if mode=='chat' else dict(message={'content':resp['response']},done_reason=resp['done_reason'])
                notes.append(noter(refs[str(i)],obj))
            lignes.append([modele,mode,len(notes),sum(n['conforme'] for n in notes),
                           sum(n['tronque'] for n in notes),metriques(notes,CHAMPS)['f1'],
                           metriques(notes,ATTRIBUTS)['f1']])
    with (DOSSIER/'controle.csv').open('w',encoding='utf-8-sig',newline='') as f:
        csvout=csv.writer(f,delimiter=';')
        csvout.writerow(['modele','mode','cas','conformes','limite','f1','f1_rx'])
        csvout.writerows(lignes)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('modeles',nargs='*',default=MODELES)
    parser.add_argument('--campagne',type=Path,default=ROOT)
    args=parser.parse_args()
    DOSSIER=args.campagne/'sans_gabarit'
    modeles=args.modeles
    executer(modeles)
    if set(modeles)==set(MODELES):
        bilan(modeles)
