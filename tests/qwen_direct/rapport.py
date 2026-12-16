"""Rapport autonome. Les extraits et réponses sont affichés comme texte, sans exécuter le contenu."""
import json
from pathlib import Path
import sys
from executer import MODELES, ROOT, CONSIGNE, documents
from references import REV
from noter import evaluer, publier, CHAMPS


def construire(dossier,modeles,raw=False):
    scores=evaluer(dossier,modeles,raw)
    publier(dossier,scores)
    docs=documents()
    contenu={'consigne':CONSIGNE,'documents':docs,'revision':REV,
             'references':json.loads((ROOT/'reference.json').read_text(encoding='utf8')),
             'scores':scores,'bruts':{},'champs':CHAMPS,'raw':raw}
    for model in modeles:
        rep=dossier/model.replace(':','-')
        contenu['bruts'][model]={}
        for i in docs:
            p=dossier/(rep.name+f'-{i:05d}.json') if raw else rep/f'{i:05d}.json'
            reponse=json.loads(p.read_text(encoding='utf8'))['brut']
            if raw:
                reponse['message']={'content':reponse['response']}
            contenu['bruts'][model][str(i)]=reponse
    donnees=json.dumps(contenu,ensure_ascii=False).replace('<',r'\u003c').replace('>',r'\u003e')
    html=(ROOT/'modele.html').read_text(encoding='utf8').replace('%%DONNEES%%',donnees)
    (dossier/'rapport.html').write_text(html,encoding='utf8')


if __name__=='__main__':
    dossier=Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/'sorties'
    construire(dossier,MODELES,dossier.name=='sans_gabarit')
