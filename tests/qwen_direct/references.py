"""Annotations techniques figées avant inférence. Les numéros de ligne partent de zéro."""
import json
from pathlib import Path
import hashlib
from urllib.request import urlopen
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
REV = '60426ccdbbbb335e0281f2e5c236b89100ffbd42'
ARCHIVE = Path('D:/Fyrstain-modeles/PARHAF-60426ccd.zip')
SHA = '1bed89e97af8377d4ed1f6c047eb7f95db3f3e02de640fdcb8d7b619dd53e496'
def rx(nom,dose=None,rythme=None,duree=None,condition=None):
    return dict(nom=nom,dose=dose,rythme=rythme,duree=duree,condition=condition)

# Côté, index de la ligne allergie, index de la conclusion, date de contrôle, produits.
CAS = {
    47: ('droite',22,64,'03/05/2023',[rx('PARACETAMOL')]),
    54: ('bilatéral',None,52,'16/09/2020',[rx('PARACETAMOL')]),
    99: (None,14,55,None,[rx('PARACETAMOL','1g','/6h')]),
    103: ('gauche',14,48,'21/11/2025',[]),
    113: ('droite',16,50,'14/10/2025',[rx('LOVENOX','4000 UI','1 injection par jour','15/09/2025'),
        rx('DOLIPRANE','1g','1 toutes les 6h',None,'si douleurs'),
        rx('ACUPAN','30 mg','1 toutes les 6h',None,'si douleurs')]),
    165: ('gauche',14,66,None,[rx('PARACETAMOL','1g','/6h')]),
    183: ('droite',14,110,'03/03/2026',[rx('Paracétamol','1 g','× 3/j'),
        rx('Tramadol','50 mg','maximum 3/j',None,'si douleurs intenses')]),
    313: ('gauche',14,154,'11/12/2025',[rx('PARACÉTAMOL','1 g','×3/j',None,'si douleur'),
        rx('AMLODIPINE','5 mg','/j'),rx('PERINDOPRIL','4 mg','/j')]),
    316: ('droite',16,48,None,[]),
    321: ('gauche',14,201,'15/10/2025',[rx('Paracétamol','1 g','×3/j','5 jours','si douleur'),
        rx('Renutryl','2 flacons','/j','1 mois'),rx('Alendronate','70 mg','/sem'),
        rx('Vitamine D3','80 000 UI','/mois'),rx('Tardyferon','50 mg','1 cp/j','3 mois')]),
    382: ('gauche',12,72,'10/11/2025',[rx('doliprane'),rx('ketoprofene'),rx('acupan')]),
    385: ('droite',18,52,None,[rx('PARACETAMOL','1g','x 4 / jour','10 jours','si douleur'),
        rx('ACUPAN','30 mg','x 3 / jour','5 jours','si douleurs persistantes')])
}

def documents(numeros=CAS):
    if not ARCHIVE.exists():
        url = f'https://huggingface.co/datasets/HealthDataHub/PARHAF/resolve/{REV}/standalone/data.zip'
        with urlopen(url,timeout=120) as r:
            data = r.read()
        if hashlib.sha256(data).hexdigest()!=SHA:
            raise ValueError('Archive inattendue')
        ARCHIVE.parent.mkdir(parents=True,exist_ok=True)
        ARCHIVE.write_bytes(data)
    if hashlib.sha256(ARCHIVE.read_bytes()).hexdigest()!=SHA:
        raise ValueError('Empreinte PARHAF incorrecte')
    with ZipFile(ARCHIVE) as z:
        return {i:z.read(f'GYNECOLOGIE/GYNECOLOGIE-{i:05d}_CRH.txt').decode('utf-8-sig') for i in numeros}

def annoter():
    refs={}
    for i, t in documents().items():
        lignes=t.splitlines()
        cote,a,c,date,produits=CAS[i]
        assert 'Motif' in lignes[4] and (not date or date in t)
        conclusion=lignes[c].strip()
        if conclusion.startswith('Conclusion'):
            conclusion=conclusion.split(':',1)[1].strip()
        for produit in produits:
            assert all(v is None or v in t for v in produit.values()), (i,produit)
        refs[str(i)] = dict(motif=lignes[4].split(':',1)[1].strip(),cote=cote,
            allergies=lignes[a].lstrip('- ') if a else None,conclusion=conclusion,
            controle=date,prescriptions=produits)
    return refs

if __name__=='__main__':
    (ROOT/'reference.json').write_text(json.dumps(annoter(),ensure_ascii=False,indent=2)+'\n',encoding='utf8')
