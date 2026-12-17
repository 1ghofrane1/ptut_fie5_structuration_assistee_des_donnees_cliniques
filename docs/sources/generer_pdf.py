"""Produit les PDF du projet à partir des sources Markdown de ce dossier.

Usage : python -X utf8 docs/sources/generer_pdf.py [nom ...]
Demande le module « markdown » (pip install markdown) et Microsoft Edge.
"""
import pathlib
import re
import subprocess
import sys
import tempfile

import markdown

ICI = pathlib.Path(__file__).resolve().parent
RACINE = ICI.parents[1]
EDGE = next((p for p in (
    pathlib.Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    pathlib.Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
) if p.exists()), None)

# source : (titre, version, fichier PDF)
DOCUMENTS = {
    "note_de_cadrage": ("Note de cadrage", "Version 5 · 17 décembre 2026", RACINE / "00_note_de_cadrage_v5.pdf"),
    "etat_de_l_art": ("État de l’art", "Version 7 · 17 décembre 2026", RACINE / "01_etat_de_l_art_v7.pdf"),
    "analyse_de_l_existant": ("Analyse de l’existant", "Version 7 · 17 décembre 2026", RACINE / "02_analyse_de_l_existant_v7.pdf"),
    "document_technique": ("Document technique", "Version 7 · 17 décembre 2026", RACINE / "03_document_technique_v7.pdf"),
}
COUVERTURE = """<section class="couv"><div class="haut">Projet tutoré FIE5 · ISIS</div>
<h1>{titre}</h1><p class="sous">Structuration assistée des données cliniques : de la voix ou du document au FHIR validé par le praticien</p>
<p class="version">{version}</p><dl><dt>Commanditaire</dt><dd>Luc Chatty, Fyrstain</dd><dt>Tutrice académique</dt><dd>Imen Meghdiche, ISIS</dd>
<dt>Chef de projet</dt><dd>Antonio Fauci</dd><dt>Référente fonctionnelle</dt><dd>Yasmine Belarbi</dd>
<dt>Référente technique</dt><dd>Ghofrane Bouallegue</dd><dt>Année universitaire</dt><dd>2026-2027</dd></dl></section>"""


def imprimer(html, sortie):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        page = pathlib.Path(d, "page.html")
        page.write_text(html, encoding="utf-8")
        subprocess.run([str(EDGE), "--headless", "--disable-gpu", "--no-first-run", f"--user-data-dir={d}/profil",
                        "--virtual-time-budget=4000", "--no-pdf-header-footer", f"--print-to-pdf={sortie}", page.as_uri()],
                       check=True, capture_output=True, timeout=120)


def figure(m):
    svg = (ICI / "figures" / f"{m[1]}.svg").read_text(encoding="utf-8")
    return f"<figure>{svg}<figcaption>{markdown.markdown(m[2])[3:-4]}</figcaption></figure>"


def document(nom):
    titre, version, sortie = DOCUMENTS[nom]
    texte = (ICI / f"{nom}.md").read_text(encoding="utf-8")
    texte = re.sub(r"(?<![(<`\"])(https?://[^\s;]+[^\s;.,)])", r"<\1>", texte)
    corps = markdown.markdown(texte, extensions=["tables", "fenced_code", "sane_lists"])
    corps = re.sub(r"<p>\[figure ([\w-]+)\] (.*?)</p>", figure, corps, flags=re.S)
    corps = re.sub(r" ([;:!?»])", "\u00a0\\1", corps).replace("« ", "«\u00a0")
    style = (ICI / "polices.css").read_text(encoding="utf-8") + (ICI / "style.css").read_text(encoding="utf-8")
    imprimer(f'<!doctype html><html lang="fr"><meta charset="utf-8"><title>{titre} - Fyrstain</title><style>{style}</style>'
             f"<body>{COUVERTURE.format(titre=titre, version=version)}{corps}</body></html>", sortie)
    print(sortie.name)


def poster():
    html = (ICI / "poster.html").read_text(encoding="utf-8")
    html = html.replace("/*POLICES*/", (ICI / "polices.css").read_text(encoding="utf-8"))
    html = html.replace("<!--LOGO-->", re.sub(r"<\?xml.*?\?>", "", (ICI / "figures/logo_fyrstain.svg").read_text(encoding="utf-8")))
    html = html.replace('src="figures/', f'src="{(ICI / "figures").as_uri()}/')
    imprimer(html, RACINE / "docs/poster_fyrstain_A2.pdf")
    print("poster_fyrstain_A2.pdf")


if __name__ == "__main__":
    if not EDGE:
        sys.exit("Microsoft Edge est introuvable.")
    for choix in sys.argv[1:] or [*DOCUMENTS, "poster"]:
        poster() if choix == "poster" else document(choix)
