"""Préparation Windows x64, isolée du worker audio. Requiert Python 3.11+, requests, torch, tokenizers et numpy."""
import hashlib
from io import BytesIO
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

import requests

OUTILS = Path('D:/Fyrstain-modeles/outils')
ARCHIVES = {
    'https://github.com/ggml-org/llama.cpp/releases/download/b6990/llama-b6990-bin-win-cpu-x64.zip':
        '6631ebc6e20efc27c5d144824e9edabac4fd888c47091878712261ccac1e2959',
    'https://codeload.github.com/ggml-org/llama.cpp/zip/refs/tags/b6990':
        'ac80720f14330831f3e2208c4558c4a83255df0c31610a6dbb5cdee81fcc7ef5',
}


def main():
    OUTILS.mkdir(exist_ok=True,parents=True)
    for url, empreinte in ARCHIVES.items():
        r = requests.get(url,timeout=90)
        r.raise_for_status()
        if hashlib.sha256(r.content).hexdigest() != empreinte:
            raise ValueError('Empreinte invalide pour '+url)
        with ZipFile(BytesIO(r.content)) as archive:
            for nom in archive.namelist():
                if 'gguf-py/gguf/' in nom or nom.endswith(('convert_hf_to_gguf.py','.dll','llama-quantize.exe')):
                    archive.extract(nom,OUTILS)
    subprocess.run([sys.executable,'-m','pip','install','--target',str(OUTILS/'packages'),
                    '--no-deps','sentencepiece==0.2.1','transformers==4.53.3',
                    'huggingface_hub==0.33.4'],check=True)


if __name__ == '__main__':
    main()
