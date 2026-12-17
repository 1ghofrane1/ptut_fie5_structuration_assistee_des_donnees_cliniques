"""Compare le worker d'extraction sur les mêmes dictées fictives, sans serveur Flask ni dépôt."""
import argparse
from collections import Counter
import csv
import hashlib
import json
import os
from pathlib import Path
import statistics
import sys
import time
from unittest.mock import patch
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'worker'))
import structuration as worker

MODELES = ['qwen2.5:7b', 'fyrstain-partages:0.6b', 'fyrstain-partages:1.7b']
CORPUS = ROOT/'tests/dictee/comparaison_qwen.json'
BASE = 'http://127.0.0.1:11434/api/'


def normaliser(valeur):
    return ' '.join(str(valeur).casefold().replace('’', "'").split()).strip(' .,;!')


def faits(rubriques, prescriptions):
    """Les répétitions comptent. La durée reste associée à son produit."""
    valeurs = Counter()
    for nom, passages in rubriques.items():
        for passage in passages:
            valeurs[nom, normaliser(passage)] += 1
    for rx in prescriptions:
        produit = normaliser(rx['produit'])
        valeurs['produit', produit] += 1
        # Les références ne séparaient pas encore « un comprimé » de « 500 mg ».
        rx = {**rx, 'dose': rx.get('dose') or rx.get('quantite')}
        for champ in ('dose','rythme','voie','condition','duree_jours','duree_texte'):
            if rx.get(champ) is not None:
                valeurs[champ, produit, normaliser(rx[champ])] += 1
    return valeurs


def comparer(cas, resultat):
    attendus = faits(cas['rubriques'], cas['prescriptions'])
    rubriques = dict(resultat['champs'])
    rubriques['Allergies'] = resultat['allergies']
    rubriques['Synthèse du séjour'] = (resultat['synthese'] or '').splitlines()
    rubriques['À relire'] = resultat['a_relire']
    obtenus = faits(rubriques, resultat['prescriptions'])
    return dict(corrects=sum((attendus & obtenus).values()),
                manquants=list((attendus-obtenus).elements()),
                inattendus=list((obtenus-attendus).elements()))


def executer(cas):
    # Même schéma, mêmes consignes et même plafond de génération pour tous.
    compte = Counter(appels=0, json_valides=0)
    def requete(req, timeout):
        corps = json.loads(req.data)
        corps['options']['num_predict'] = 384
        req.data = json.dumps(corps).encode()
        compte['appels'] += 1
        return urlopen(req, timeout=timeout)

    demander = worker.demander_qwen
    def mesure(*args):
        objet = demander(*args)
        if isinstance(objet, dict):
            compte['json_valides'] += 1
        return objet

    debut = time.perf_counter()
    ligne = dict(id=cas['id'])
    try:
        with patch.object(worker,'urlopen',requete), patch.object(worker,'demander_qwen',mesure):
            resultat = worker.structurer(cas['texte'])
        ligne.update(comparer(cas,resultat))
        ligne['sortie'] = resultat
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
        ligne.update(corrects=0, manquants=list(faits(cas['rubriques'],cas['prescriptions']).elements()),
                     inattendus=[], erreur=str(exc))
    ligne.update(compte)
    ligne['secondes'] = round(time.perf_counter()-debut, 3)
    return ligne


def bilan(modele, lignes):
    appels = sum(l['appels'] for l in lignes)
    valides = sum(l['json_valides'] for l in lignes)
    vp = sum(l['corrects'] for l in lignes)
    fp = sum(len(l['inattendus']) for l in lignes)
    fn = sum(len(l['manquants']) for l in lignes)
    def ratio(a,b):
        return round(a/b,3) if b else None
    return dict(modele=modele, cas=len(lignes),
                exacts=sum(not(l['manquants'] or l['inattendus'] or 'erreur' in l) for l in lignes),
                appels=appels, json_valides=valides, sans_llm=sum(l['appels']==0 for l in lignes),
                echecs=sum('erreur' in l for l in lignes),
                precision=ratio(vp,vp+fp), rappel=ratio(vp,vp+fn), f1=ratio(2*vp,2*vp+fp+fn),
                mediane_s=round(statistics.median(l['secondes'] for l in lignes),3))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('modeles',nargs='*',default=MODELES)
    parser.add_argument('--sortie',type=Path,default=ROOT/'tests/resultats_qwen')
    parser.add_argument('--reprise',action='store_true',help='Réutiliser les cas déjà terminés de la même version')
    args = parser.parse_args()
    args.sortie.mkdir(parents=True,exist_ok=True)
    corpus = json.loads(CORPUS.read_text(encoding='utf8'))
    with urlopen(BASE+'tags',timeout=10) as r:
        locaux = {m['name']:m for m in json.load(r)['models']}
    absents = set(args.modeles)-locaux.keys()
    if absents:
        parser.error('Modèles absents dans Ollama : '+', '.join(sorted(absents)))
    empreinte = hashlib.sha256(b''.join(p.read_bytes() for p in
                            [Path(__file__),Path(worker.__file__),CORPUS])).hexdigest()
    bilans = []
    for modele in args.modeles:
        meta = locaux[modele]
        fichier = args.sortie/(modele.replace(':','-').replace('/','-')+'.json')
        config = dict(modele=modele,digest=meta['digest'],details=meta['details'],protocole=empreinte)
        lignes = []
        if args.reprise and fichier.exists():
            avant = json.loads(fichier.read_text(encoding='utf8'))
            if avant['config'] != config:
                parser.error('Protocole ou modèle modifié. Relancer sans --reprise dans un autre dossier.')
            lignes = avant['cas']
        if len(lignes)<len(corpus):
            # Charger les poids hors chronométrage.
            with urlopen(BASE+'generate',json.dumps({'model':modele,'stream':False,'options':{'num_ctx':4096}}).encode(),timeout=180) as r:
                json.load(r)
        with patch.dict(os.environ, FYRSTAIN_OLLAMA_MODEL=modele):
            for cas in corpus[len(lignes):]:
                ligne = executer(cas)
                lignes.append(ligne)
                print(modele,cas['id'],ligne['secondes'],'s',ligne.get('erreur',''),flush=True)
                fichier.write_text(json.dumps(dict(config=config,cas=lignes),ensure_ascii=False,indent=2),encoding='utf8')
        bilans.append(bilan(modele,lignes))
        print(bilans[-1],flush=True)
    with (args.sortie/'bilan.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=bilans[0],delimiter=';')
        writer.writeheader()
        writer.writerows(bilans)


if __name__ == '__main__':
    main()
