"""Évaluation locale, sans enregistrer le contenu des dossiers dans les résultats."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import urllib.request
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'worker'))
from structuration import structurer

REV = '9872530b0ebdfb56cd4b6a461a190b8d801f14c2'
URL = f'https://huggingface.co/datasets/HealthDataHub/PARHAF-conclusion-annotated/resolve/{REV}/standalone/dev.zip'
DIGEST = '1b12916b9cc89eb1b0615ce392fdb7e6cbabdaa350efdbc406d73f966df3401f'
CACHE = ROOT / 'tests/dictee/dev-partages.zip'


def mots(texte):
    return re.findall(r"[^\W_]+", texte.casefold())


def erreurs(reference, hypothese):
    ligne = list(range(len(hypothese) + 1))
    for i, mot in enumerate(reference, 1):
        precedent, ligne = ligne, [i]
        for j, autre in enumerate(hypothese, 1):
            ligne.append(min(ligne[-1]+1, precedent[j]+1, precedent[j-1]+(mot != autre)))
    return ligne[-1]


def extraits():
    if not CACHE.exists():
        with urllib.request.urlopen(URL, timeout=60) as reponse:
            data = reponse.read()
        if hashlib.sha256(data).hexdigest() != DIGEST:
            raise ValueError('Archive inattendue')
        CACHE.write_bytes(data)
    if hashlib.sha256(CACHE.read_bytes()).hexdigest() != DIGEST:
        raise ValueError('Empreinte du corpus incorrecte')
    with ZipFile(CACHE) as archive:
        for nom in sorted(archive.namelist()):
            if not re.fullmatch(r'CANCERO-ADULTE-\d+_CRH.json', nom):
                continue
            objets = json.loads(archive.read(nom))['%FEATURE_STRUCTURES']
            texte = next(x['sofaString'] for x in objets if 'sofaString' in x)
            spans = [x for x in objets if x.get('Conclusion') == 'Conclusion']
            if len(spans) != 1:
                continue
            span = spans[0]
            ref = texte.encode('utf-16-le')[2*span['begin']:2*span['end']].decode('utf-16-le')
            ref = re.sub(r'^Conclusion(?:\s*/\s*synthèse)?\s*:?\s*', '', ref, flags=re.I)
            extrait = texte[-600:]
            if ref.strip() and ref in extrait:
                yield nom, extrait, ref


def mesurer(proposition, ref):
    cible, sortie = mots(ref), mots(proposition)
    commun = sum((Counter(cible) & Counter(sortie)).values())
    return dict(reference=len(cible), proposes=len(sortie), communs=commun,
                f1=round(2*commun/(len(cible)+len(sortie)), 3), exact=cible == sortie)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--lire', help='Identifiant du cas à lire à voix haute')
    parser.add_argument('--audio', type=Path)
    parser.add_argument('--rapport', type=Path)
    parser.add_argument('--titres', action='store_true', help='Tester le repérage de la maquette sans Ollama')
    args = parser.parse_args()
    cas = list(extraits())
    if args.lire:
        choix = [ref.strip() for n, _, ref in cas if n == args.lire]
        if not choix:
            parser.error('Choisir parmi ' + ', '.join(n for n, _, _ in cas))
        if not args.audio:
            print(choix[0])
            return
        import requests
        with args.audio.open('rb') as fichier:
            r = requests.post('http://127.0.0.1:8001/transcrire', files={'audio': fichier}, timeout=300)
        r.raise_for_status()
        ref = mots(choix[0])
        distance = erreurs(ref, mots(r.json()['texte']))
        resultat = dict(cas=args.lire, mots=len(ref), erreurs=distance, WER=round(distance/len(ref), 4))
    else:
        if args.audio:
            parser.error('--audio nécessite --lire')
        scores = {}
        for nom, texte, ref in cas:
            if args.titres:
                proposition = subprocess.run(['node', str(ROOT/'tests/reperer_conclusion.mjs')],
                                             cwd=ROOT, input=texte, encoding='utf8',
                                             capture_output=True, check=True).stdout
            else:
                proposition = structurer(texte)['synthese'] or ''
            scores[nom] = mesurer(proposition, ref)
            print(nom, scores[nom], flush=True)
        resultat = dict(revision=REV, modele='titres' if args.titres else os.getenv('FYRSTAIN_OLLAMA_MODEL','qwen2.5:7b'),
                        cas=scores, f1_moyen=round(sum(x['f1'] for x in scores.values())/len(scores),3))
    print(resultat)
    if args.rapport:
        args.rapport.write_text(json.dumps(resultat, indent=2)+'\n', encoding='utf8')


if __name__ == '__main__':
    main()
