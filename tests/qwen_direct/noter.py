"""Notation après inférence. N'appelle aucun modèle et ne modifie aucune réponse."""
from collections import Counter
import csv
import json
import re
import statistics
import unicodedata
from pathlib import Path
from executer import MODELES, ROOT, CONSIGNE, OPTIONS, SHA, sha, prompt, documents

SCALAIRES = ('motif','cote','allergies','conclusion','controle')
ATTRIBUTS = ('nom','dose','rythme','duree','condition')
CHAMPS = SCALAIRES+ATTRIBUTS
GROUPES = {'ensemble':CHAMPS,'medicaments':ATTRIBUTS,'autres':SCALAIRES}

def normaliser(x):
    # Ne pas supprimer les signes de comparaison, décimales, chiffres ou négations.
    if not isinstance(x,str):
        return ''
    s=unicodedata.normalize('NFC',x.casefold()).replace('’',"'").replace('×','x')
    s=' '.join(s.split()).strip(' .')
    return re.sub(r'\s*([/])\s*',r'\1',s)

def unique(paires):
    objet=dict(paires)
    if len(objet)!=len(paires):
        raise ValueError('Clé dupliquée')
    return objet

def decoder(texte,balises=False):
    if balises:
        m=re.fullmatch(r'\s*'+chr(96)*3+r'(?:json)?\s*(.*?)\s*'+chr(96)*3+r'\s*',texte,re.S|re.I)
        if m:
            texte=m[1]
    try:
        objet=json.loads(texte,object_pairs_hook=unique,parse_constant=lambda x: int(x))
    except (ValueError,TypeError,RecursionError):
        return None
    return objet if isinstance(objet,dict) else None

def conforme(d):
    if d is None or set(d)!=set(SCALAIRES)|{'prescriptions'}:
        return False
    def chaines(obj):
        return all(v is None or (isinstance(v,str) and v.strip()) for v in obj)
    return (chaines(d[k] for k in SCALAIRES)
            and d['cote'] in (None,'gauche','droite','bilatéral')
            and isinstance(d['prescriptions'],list)
            and all(isinstance(rx,dict) and set(rx)==set(ATTRIBUTS) and
                    rx['nom'] and chaines(rx.values()) for rx in d['prescriptions']))

def elements(d):
    c=Counter()
    for cle in SCALAIRES:
        v=normaliser(d.get(cle))
        if v:
            c[(cle,v)]+=1
    produits=d.get('prescriptions',[])
    if not isinstance(produits,list):
        return c
    for rx in produits:
        if not isinstance(rx,dict):
            continue
        nom=normaliser(rx.get('nom'))
        if nom:
            c[('nom',nom)]+=1
        for cle in ATTRIBUTS[1:]:
            v=normaliser(rx.get(cle))
            if v:
                c[(cle,nom,v)]+=1
    return c

def noter(ref,brut,balises=False,partiel=False):
    sortie=decoder(brut['message']['content'],balises)
    # Le score principal évalue les sorties directement utilisables sans réparation.
    ok=conforme(sortie) and brut.get('done_reason')!='length'
    attendus=elements(ref)
    proposes=elements(sortie) if ok or (partiel and sortie is not None) else Counter()
    return dict(json=sortie is not None,conforme=ok,
                exact=ok and attendus==proposes,
                tronque=brut.get('done_reason')=='length',
                corrects=list((attendus & proposes).elements()),
                absents=list((attendus-proposes).elements()),
                ajouts=list((proposes-attendus).elements()))

def metriques(notes,champs):
    vp,fn,fp=[sum(e[0] in champs for n in notes for e in n[k])
              for k in ('corrects','absents','ajouts')]
    return dict(vp=vp,fn=fn,fp=fp,precision=round(vp/(vp+fp),4) if vp+fp else None,
                rappel=round(vp/(vp+fn),4) if vp+fn else None,
                f1=round(2*vp/(2*vp+fp+fn),4) if 2*vp+fp+fn else None)

def evaluer(dossier,modeles,raw=False):
    texte_ref=(ROOT/'reference.json').read_text(encoding='utf8')
    refs=json.loads(texte_ref)
    docs=documents()
    if any(not conforme(r) for r in refs.values()) or set(refs)!=set(map(str,docs)):
        raise ValueError('Références invalides')
    res={}
    for modele in modeles:
        rep=(dossier.parent/'sorties' if raw else dossier)/modele.replace(':','-')
        scores=[]; souples=[]; partiels=[]; configurations=set()
        for i,texte in docs.items():
            ligne=json.loads((rep/f'{i:05d}.json').read_text(encoding='utf8'))
            c=ligne['config']
            if (c['modele']!=modele or c['consigne']!=sha(CONSIGNE) or c['reference']!=sha(texte_ref)
                or c['archive']!=SHA or c['options']!=OPTIONS or ligne['document']!=i
                or ligne['entree']!=sha(prompt(texte)) or ligne['brut']['model']!=modele):
                raise ValueError(f'Protocole non comparable {modele} {i}')
            configurations.add(c['digest'])
            b=ligne['brut']
            if raw:
                nom=modele.replace(':','-')
                autre=json.loads((dossier/f'{nom}-{i:05d}.json').read_text(encoding='utf8'))
                if (autre['entree']!=ligne['entree'] or autre['digest']!=c['digest'] or
                    autre['options']!=OPTIONS or autre['brut']['model']!=modele or autre['document']!=i):
                    raise ValueError(f'Essai texte brut non comparable : {modele} {i}')
                b=dict(autre['brut'],message={'content':autre['brut']['response']})
                ligne=autre
            if b.get('prompt_eval_count',0)+OPTIONS['num_predict']>OPTIONS['num_ctx']:
                raise ValueError('Fenêtre de contexte à vérifier')
            n=noter(refs[str(i)],b)
            n.update(document=i,secondes=ligne['secondes'])
            scores.append(n)
            souples.append(noter(refs[str(i)],b,True))
            partiels.append(noter(refs[str(i)],b,True,True))
        if len(configurations)!=1:
            raise ValueError('Modèle modifié pendant le test')
        tab={k:metriques(scores,v) for k,v in GROUPES.items()}
        for k in CHAMPS:
            tab[k]=metriques(scores,[k])
        tab['sans_balises']=metriques(souples,CHAMPS)
        tab['sans_balises_rx']=metriques(souples,ATTRIBUTS)
        tab['partiel']=metriques(partiels,CHAMPS)
        tab['partiel_rx']=metriques(partiels,ATTRIBUTS)
        tab['partiel_noms']=metriques(partiels,['nom'])
        resume={k:sum(n[k] for n in scores) for k in ('json','conforme','exact','tronque')}
        resume.update(cas=len(scores),f1=tab['ensemble']['f1'],f1_rx=tab['medicaments']['f1'],
                      f1_hors_rx=tab['autres']['f1'],f1_sans_balises=tab['sans_balises']['f1'],
                      f1_sans_balises_rx=tab['sans_balises_rx']['f1'],
                      f1_partiel=tab['partiel']['f1'],f1_partiel_rx=tab['partiel_rx']['f1'],
                      mediane_s=round(statistics.median(n['secondes'] for n in scores),2),
                      rx_ajoutees=tab['nom']['fp'],durees_ajoutees=tab['duree']['fp'])
        resume['conforme_sans_balises']=sum(n['conforme'] for n in souples)
        resume['exact_sans_balises']=sum(n['exact'] for n in souples)
        res[modele]=dict(resume=resume,metriques=tab,cas=scores)
    # Stabilité descriptive sur ce petit panel, sans réentraînement ni nouvelle inférence.
    for resultat in res.values():
        resultat['resume']['premier_sur_11']=0
    for i in docs:
        valeurs={m:metriques([n for n in v['cas'] if n['document']!=i],CHAMPS)['f1']
                 for m,v in res.items()}
        for modele,score in valeurs.items():
            if score==max(valeurs.values()):
                res[modele]['resume']['premier_sur_11']+=1
    return res

def publier(dossier,res):
    (dossier/'scores.json').write_text(json.dumps(res,ensure_ascii=False,indent=2),encoding='utf8')
    with (dossier/'bilan.csv').open('w',encoding='utf-8-sig',newline='') as f:
        csvout=csv.writer(f,delimiter=';')
        csvout.writerow(['modele',*next(iter(res.values()))['resume']])
        for nom,item in res.items():
            csvout.writerow([nom,*item['resume'].values()])
            print(nom,item['resume'])

if __name__=='__main__':
    import sys
    dossier=Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/'sorties'
    publier(dossier,evaluer(dossier,MODELES,dossier.name=='sans_gabarit'))
