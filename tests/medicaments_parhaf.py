"""Reconstitue les exemples de transcription. Ne jamais utiliser comme ordonnance."""
import hashlib
import json
from pathlib import Path
import re
import sys
import unicodedata
from urllib.request import urlopen
from zipfile import ZipFile

import comparer_qwen as comparaison
from rapport_qwen import page
from evaluer_partages import CACHE, DIGEST, REV, URL

RACINE = Path(__file__).resolve().parent
CORPUS = RACINE/'dictee/medicaments_parhaf.json'
RESULTATS = RACINE/'resultats_medicaments'
BDPM = 'https://base-donnees-publique.medicaments.gouv.fr/download/file/CIS_bdpm.txt'
EMPREINTE = '2e520bd856ff7bc849028ef8f6248b1fc9414d01cd97efced58f659a234b9904'
BDPM_CACHE = Path('D:/Fyrstain-modeles/CIS_bdpm.txt')

# Références techniques préparées avant l'essai. Indices de ligne à partir de zéro.
# La BDPM sert de contrôle lexical, jamais à remplir une dose ou une durée.
CARDIO = 'CARDIOLOGIE-00128_CRH'
ONCO = 'CANCERO-ADULTE-00217_CRH'
ORTHO = 'CHIR-ORTHO-ET-TRAUMATO-00092_CRH'
OBST = 'OBSTETRIQUE-00066_CRH'
CAS = [
    ('frequence_condition', 'PNEUMOLOGIE-00017_CRH', 32, 'Paracétamol', '1 g',
     dict(rythme='trois fois par jour',condition='si besoin'), ['1000 mg']),
    ('intervalle_duree', 'UROLOGIE-00116_CRH', 27, 'PARACETAMOL', '1g',
     dict(rythme='toutes les 8 h',condition='si douleurs',duree_jours=7), ['1000 mg']),
    ('marque_duree', OBST, 72, 'AUGMENTIN', '1g',
     dict(rythme='3 fois par jour',duree_jours=10), ['1 g/125 mg']),
    ('intervalle_abrege', OBST, 74, 'SPASFON', '160mg',
     dict(rythme='/8h',duree_jours=7), ['160 mg']),
    ('zero_initial', ORTHO, 24, 'Paracétamol', '1000mg',
     dict(rythme='*3/j',duree_jours=7), ['1000 mg']),
    ('voie_volume', 'CHIR-ORTHO-ET-TRAUMATO-00117_CRH', 45, 'LOVENOX', '0,4 mL',
     dict(rythme='par jour',voie='sous-cutanée',duree_jours=15), ['0,4 ml']),
    ('indication', CARDIO, 101, 'Pantoprazole', '20 mg',dict(rythme='Matin'), ['20 mg']),
    ('dci_marque', CARDIO, 104, 'Atorvastatine', '20 mg',dict(rythme='Soir'), ['20 mg','TAHOR']),
    ('condition_seule', CARDIO, 106, 'Paracétamol', '1000 mg',dict(condition='si besoin'), ['1000 mg','DOLIPRANE']),
    ('decimale', CARDIO, 111, 'Apixaban', '2,5 mg',dict(rythme='Matin, Soir'), ['2,5 mg','ELIQUIS']),
    ('entree', ONCO, 14, 'BISOPROLOL', '2,5 mg',None, ['2,5 mg']),
    ('suspension', ONCO, 15, 'RAMIPRIL', '5 mg',None, ['5 mg']),
]


def fichier(path, url, empreinte):
    if not path.exists():
        with urlopen(url, timeout=90) as r:
            data = r.read()
        if hashlib.sha256(data).hexdigest() != empreinte:
            raise ValueError('Version mise à jour. Réexaminer la source avant de renouveler le corpus.')
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(data)
    if hashlib.sha256(path.read_bytes()).hexdigest() != empreinte:
        raise ValueError('Version inattendue : '+str(path))
    return path


def cle(texte):
    return unicodedata.normalize('NFKD',texte).encode('ascii','ignore').decode().upper()


def construire():
    fichier(BDPM_CACHE, BDPM, EMPREINTE)
    noms = [champs[1] for l in BDPM_CACHE.read_text(encoding='cp1252').splitlines()
            if len(champs := l.split('\t')) > 6 and champs[4]=='Autorisation active'
            and champs[6]=='Commercialisée']
    exemples = []
    with ZipFile(fichier(CACHE,URL,DIGEST)) as archive:
        for ident,doc,index,produit,dose,attributs,bdpm in CAS:
            objets = json.loads(archive.read(doc+'.json'))['%FEATURE_STRUCTURES']
            lignes = next(x['sofaString'] for x in objets if 'sofaString' in x).splitlines()
            extrait = lignes[index].strip().removeprefix('-').strip()
            titre = next(l for l in reversed(lignes[:index]) if l.startswith('Traitement '))
            if produit not in extrait or dose not in extrait:
                raise ValueError(ident)
            dosage, *marque = bdpm
            prefixe = cle(marque[0] if marque else produit)
            correspondances = [n for n in noms if cle(n).startswith(prefixe+' ') and
                               re.search(r'(?<![\d,])'+re.escape(dosage)+r'\b',n,re.I)]
            if not correspondances:
                raise ValueError('Dénomination ou dosage à vérifier : '+ident)
            if attributs is None:
                assert "à l'entrée" in titre
                texte = "Traitement à l'entrée : "+extrait
                rubriques = {'À relire' if ident=='suspension' else 'Traitement habituel':[texte]}
                prescriptions = []
            else:
                assert 'sortie' in titre
                texte = 'Traitement de sortie : '+extrait
                rubriques = {}
                prescriptions = [dict(produit=produit,dose=dose,**attributs)]
            exemples.append(dict(id=ident,texte=texte,rubriques=rubriques,prescriptions=prescriptions,
                parhaf=dict(document=doc,ligne=index+1,revision=REV),
                bdpm=dict(maj='2026-11-30',prefixe=prefixe,dosage_recherche=dosage,
                          denominations_compatibles=len(correspondances))))
    CORPUS.write_text(json.dumps(exemples,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
    print(len(exemples),'extraits vérifiés dans PARHAF et contrôlés sur le fichier CIS de la BDPM.')


if __name__ == '__main__':
    if sys.argv[1:] == ['--sources']:
        construire()
    elif sys.argv[1:] == ['--rapport']:
        (RESULTATS/'rapport.html').write_text(page(RESULTATS,CORPUS),encoding='utf8')
    else:
        if '--sortie' in sys.argv or any(a.startswith('--sortie=') for a in sys.argv):
            raise SystemExit('Les résultats de ce protocole sont réservés au dossier resultats_medicaments.')
        comparaison.CORPUS = CORPUS
        sys.argv[1:1] = ['--sortie',str(RESULTATS)]
        comparaison.main()
        if all((RESULTATS/(nom.replace(':','-')+'.json')).exists() for nom in comparaison.MODELES):
            (RESULTATS/'rapport.html').write_text(page(RESULTATS,CORPUS),encoding='utf8')
