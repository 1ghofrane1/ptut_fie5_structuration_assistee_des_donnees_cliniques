"""Télécharge les poids publics de PARTAGES, puis les importe dans Ollama sous un nom distinct."""
import argparse
import hashlib
import os
import sys
from pathlib import Path
import subprocess
import time
import tempfile
from concurrent.futures import ThreadPoolExecutor
import requests

REVISIONS = {'0.6': 'b15c8e26b3843bcbcd4801d3e692ee99ff101f1b',
             '1.7': '6321f47be25ff41753e89fbe7fefb8b602c747b9',
             '4': '87c5d15aad03cfc7d9c38b7a090e4bc3c4ea3c7a',
             '8': 'a0ce6f44bf923631c83eb0a562b83d819dae7aff'}
TEMPLATE = '''FROM ./partages-Q4_K_M.gguf
TEMPLATE """{{ range .Messages }}<|im_start|>{{ .Role }}
{{ .Content }}<|im_end|>
{{ end }}<|im_start|>assistant
{{ .Response }}"""
PARAMETER stop <|im_end|>
PARAMETER stop <|endoftext|>
PARAMETER stop <|im_start|>
'''


def valide(path, item):
    if not path.exists() or path.stat().st_size != item['size']:
        return False
    if 'lfs' in item:
        with path.open('rb') as f:
            return hashlib.file_digest(f, 'sha256').hexdigest() == item['lfs']['sha256']
    return hashlib.sha1(b'blob '+str(item['size']).encode()+b'\0'+path.read_bytes()).hexdigest() == item['blobId']


def telecharger(url, fichier, item):
    if valide(fichier, item):
        return
    temporaire = fichier.with_suffix(fichier.suffix+'.part')
    for essai in range(3):
        try:
            taille = temporaire.stat().st_size if temporaire.exists() else 0
            if taille >= item['size']:
                taille = 0
            headers = {'Range': f'bytes={taille}-'} if taille else {}
            with requests.get(url, headers=headers, stream=True, timeout=(15, 90)) as r:
                r.raise_for_status()
                with temporaire.open('ab' if r.status_code == 206 else 'wb') as f:
                    for bloc in r.iter_content(1024**2):
                        f.write(bloc)
            if valide(temporaire, item):
                temporaire.replace(fichier)
                return
            raise ValueError('Empreinte incorrecte')
        except (requests.RequestException, ValueError) as exc:
            print(fichier.name, type(exc).__name__, getattr(getattr(exc,'response',None),'status_code',None),flush=True)
            time.sleep(2)
    raise RuntimeError('Téléchargement incomplet : '+fichier.name)


def installer(taille, racine, telechargement_seul=False):
    nom = f'fyrstain-partages:{taille}b'
    repo = f'HealthDataHub/PARTAGES-Qwen3-{taille}B-PDAPT-SLERP'
    revision = REVISIONS[taille]
    dossier = racine / (repo.split('/')[1]+'-'+revision[:8])
    dossier.mkdir(exist_ok=True, parents=True)
    rep = requests.get(f'https://huggingface.co/api/models/{repo}/revision/{revision}?blobs=true', timeout=30)
    rep.raise_for_status()
    infos = rep.json()
    assert infos['sha'] == revision
    def recuperer(item):
        fichier = item['rfilename']
        if fichier not in ['config.json','tokenizer_config.json','tokenizer.json','merges.txt','model.safetensors.index.json'] and not fichier.endswith('.safetensors'):
            return
        if Path(fichier).name != fichier:
            raise ValueError(fichier)
        print(nom, fichier, item['size'],flush=True)
        telecharger(f'https://huggingface.co/{repo}/resolve/{revision}/{fichier}',dossier/fichier,item)
    with ThreadPoolExecutor(max_workers=5) as pool:
        list(pool.map(recuperer, infos['siblings']))
    if telechargement_seul:
        return
    outils = racine.resolve()/'outils'
    conversion = outils/'llama.cpp-b6990'/'convert_hf_to_gguf.py'
    env = dict(os.environ, PYTHONPATH=str(outils/'packages'), HF_HUB_OFFLINE='1', PYTHONUTF8='1')
    poids = dossier/'partages-Q4_K_M.gguf'
    if not poids.exists():
        with tempfile.TemporaryDirectory(prefix='fyrstain-') as tmp:
            brut = str(Path(tmp)/'partages-F16.gguf')
            subprocess.run([sys.executable,'-B',str(conversion),'.','--outfile',brut,
                            '--outtype','f16'],cwd=dossier,check=True,env=env)
            import shutil
            destination = dossier/'temp.gguf'
            autre_disque = Path(os.environ.get('LOCALAPPDATA',tmp))/'Temp'
            if shutil.disk_usage(dossier).free < Path(brut).stat().st_size*0.4:
                destination = autre_disque / (dossier.name+'.gguf.part')
            subprocess.run([str(outils/'llama-quantize.exe'),brut,str(destination),'Q4_K_M'],
                           cwd=dossier,check=True)
        if destination != dossier/'temp.gguf':
            shutil.move(str(destination),str(dossier/'temp.gguf'))
        (dossier/'temp.gguf').replace(poids)
    (dossier/'Modelfile').write_text(TEMPLATE,encoding='utf8')
    subprocess.run(['ollama','create',nom,'-f','Modelfile'],cwd=dossier,check=True)
    print(nom,'installé',flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('tailles', nargs='+', choices=REVISIONS)
    parser.add_argument('--telecharger', action='store_true')
    parser.add_argument('--dossier',type=Path, default=Path('D:/Fyrstain-modeles'))
    args = parser.parse_args()
    for taille in args.tailles:
        installer(taille,args.dossier,args.telecharger)
