"""Générer le rapport local après la comparaison des trois modèles."""
from html import escape
import csv
import json
from pathlib import Path
import sys
from comparer_qwen import MODELES, ROOT, CORPUS, bilan, faits


def faits_html(liste):
    return '<br>'.join(escape(' · '.join(v)) for v in liste) or '—'


def champs_prescriptions(corpus, resultats, admis):
    indices = [i for i in admis if corpus[i]['prescriptions']]
    champs = {'produit':'Nom', 'dose':'Dose ou volume', 'rythme':'Fréquence',
              'duree_jours':'Durée', 'condition':'Condition', 'voie':'Voie'}
    html = '<h2>Quels champs ont été retrouvés ?</h2>'
    html += f'<p>Sur les {len(indices)} lignes de sortie du classement, chaque attribut doit être relié au bon produit. La correspondance est stricte. Quand le texte contient une marque et une dénomination commune, la référence attend cette dernière. Une marque seule peut donc compter comme un écart.</p>'
    html += '<div class="scroll"><table><tr><th>Modèle</th>'+''.join('<th>'+v+'</th>' for v in champs.values())+'</tr>'
    attendus = [champ[0] for i in indices for champ in faits({},corpus[i]['prescriptions']).elements()]
    for r in resultats:
        manquants = [champ[0] for i in indices for champ in r['cas'][i]['manquants']]
        html += '<tr><td>'+escape(r['config']['modele'])+'</td>'
        for champ in champs:
            total = attendus.count(champ)
            html += f'<td>{total-manquants.count(champ)} / {total}</td>' if total else '<td>—</td>'
        html += '</tr>'
    return html+'</table></div><p>Le tableau compte les éléments attendus retrouvés. Les ajouts incorrects sont visibles dans le détail des écarts et pénalisent la précision globale.</p>'


def page(dossier, chemin=CORPUS):
    corpus = json.loads(chemin.read_text(encoding='utf8'))
    medicaments = all('parhaf' in c for c in corpus)
    resultats = []
    for modele in MODELES:
        p = dossier / (modele.replace(':','-')+'.json')
        resultat = json.loads(p.read_text(encoding='utf8'))
        if [c['id'] for c in resultat['cas']] != [c['id'] for c in corpus]:
            raise ValueError(f'Cas incomplets pour {modele}')
        resultats.append(resultat)
    if len({r['config']['protocole'] for r in resultats}) != 1:
        raise ValueError('Protocoles différents')
    admis = [i for i in range(len(corpus)) if all(r['cas'][i]['appels'] for r in resultats)]
    if not admis:
        raise ValueError('Aucun cas commun avec appel au modèle')
    bilans = [bilan(r['config']['modele'],[r['cas'][i] for i in admis]) for r in resultats]
    with (dossier/'modeles.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f, fieldnames=bilans[0], delimiter=';')
        writer.writeheader()
        writer.writerows(bilans)
    html = """<!doctype html><html lang="fr"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Fyrstain · Comparaison des modèles Qwen</title>
    <style>
    body{font:16px/1.5 system-ui;color:#162f40;max-width:1080px;margin:4% auto;padding:0 20px}
    h1{line-height:1.12;font-size:clamp(28px,4vw,47px);letter-spacing:-.03em}
    h2{margin-top:2em}small,b{color:#006458} small{font-weight:bold;letter-spacing:.08em}
    table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}
    th,td{padding:10px 8px;text-align:left;vertical-align:top;border-bottom:1px solid #dfe7ea}
    th{font-size:.87em;background:#f1f6f7}
    .scroll{overflow-x:auto}meter{display:block;width:88px;accent-color:#077568}
    details{padding:13px 0;border-bottom:1px solid #cddddb}
    summary{cursor:pointer;font-weight:600} summary span{float:right;color:#9e3f18}
    code{overflow-wrap:anywhere} .note{border-left:4px solid #168372;padding-left:14px}
    @media print{body{font-size:11px}details{break-inside:avoid} .scroll{overflow:visible}}
    </style>
    <small>FYRSTAIN &nbsp; / &nbsp; ÉVALUATION LOCALE</small>
    <h1>Quel modèle restitue les informations dictées&nbsp;?</h1>
    <p>Le même worker traite douze textes fictifs avec trois modèles. Chaque cas est exécuté une fois par modèle. La mesure commence après le chargement des poids et couvre toutes les requêtes du cas.</p>
    <div class="scroll"><table><thead><tr><th>Modèle</th><th>Cas exacts</th><th>Précision</th><th>Rappel</th><th>F1</th><th>Objets JSON / appels</th><th>Temps médian</th></tr></thead><tbody>"""
    if medicaments:
        html = html.replace('Quel modèle restitue les informations dictées&nbsp;?',
                            'Traitements d’entrée et de sortie dans PARHAF')
        html = html.replace('Le même worker traite douze textes fictifs avec trois modèles.',
            'Douze extraits adaptés de comptes rendus fictifs, avec des noms de médicaments réels. '
            'Les références sont des annotations techniques du projet. Les extraits ne constituent pas des prescriptions à suivre.')
    for s in bilans:
        precision = '—' if s['precision'] is None else f"{s['precision']:.1%}"
        html += f"""<tr><td>{escape(s['modele'])}</td><td>{s['exacts']} / {s['cas']}</td>
        <td>{precision}</td><td>{s['rappel']:.1%}</td><td><b>{s['f1']:.3f}</b><meter value="{s['f1']}"></meter></td>
        <td>{s['json_valides']} / {s['appels']}</td><td>{s['mediane_s']:.2f} s</td></tr>"""
    html += """</tbody></table></div>
    <p class="note">Seuls les cas ayant sollicité les trois modèles entrent dans le tableau. Un cas exact restitue tous les éléments attendus sans ajout. Un objet JSON lisible peut contenir une erreur clinique. Vérifier en priorité les négations, les allergies et les durées attribuées au mauvais produit.</p>
    <h2>Examiner les écarts</h2><p>Ouvrir un texte pour voir les omissions et les ajouts de chaque modèle. Une formulation différente peut produire les deux à la fois.</p>"""
    if medicaments:
        html = html.replace('<h2>Examiner les écarts</h2>',champs_prescriptions(corpus,resultats,admis)+'<h2>Examiner les écarts</h2>')
    for i,c in enumerate(corpus):
        lignes = [r['cas'][i] for r in resultats]
        n = sum(bool(l['manquants'] or l['inattendus'] or 'erreur' in l) for l in lignes)
        statut = f'{n} / 3 avec écart' if i in admis else 'Hors classement'
        source = ''
        if medicaments:
            source = f"<p>PARHAF · {escape(c['parhaf']['document'])} · ligne {c['parhaf']['ligne']}</p>"
        html += f"""<details><summary><span>{statut}</span>{i+1:02d} &nbsp; {escape(c['id'].replace('_',' '))}</summary>
        <p>{escape(c['texte'])}</p>{source}<div class="scroll"><table><tr><th>Modèle</th><th>Manquants</th><th>Inattendus</th><th>Temps</th></tr>"""
        for modele,l in zip(MODELES,lignes):
            html += f"""<tr><td>{escape(modele)}<br>{escape(l.get('erreur',''))}</td><td>{faits_html(l['manquants'])}</td>
            <td>{faits_html(l['inattendus'])}</td><td>{l['secondes']:.2f} s</td></tr>"""
        html += '</table></div></details>'
    html += """<h2>Comment lire les résultats</h2>
    <p>Un élément correspond à une citation associée à sa rubrique, à un produit ou à un attribut lié à ce produit. Les comparaisons ignorent la casse et la ponctuation finale. La précision mesure la part correcte des éléments proposés. Le rappel mesure la part des éléments attendus retrouvée. Le F1 combine ces deux indicateurs en regroupant les éléments de tous les cas.</p>
    <p>Les erreurs techniques comptent comme des omissions. Le test porte sur le texte et les règles du worker, sans Whisper, HAPI ni relecture médicale. Les références ont été préparées pour le POC. Il faut une évaluation indépendante avant toute conclusion clinique.</p>
    <p>Code et corpus du test &nbsp; <code>""" + escape(resultats[0]['config']['protocole']) + '</code></p></html>'
    if medicaments:
        credits = """<h2>Origine des données</h2>
        <p>Health Data Hub, projet PARTAGES, <a href="https://huggingface.co/datasets/HealthDataHub/PARHAF-conclusion-annotated">PARHAF-conclusion-annotated</a>, dev, <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>. Extraction de lignes, suppression des puces et ajout du titre de rubrique normalisé. Les annotations de conclusion du corpus ne servent pas à noter les prescriptions.</p>
        <p><a href="https://base-donnees-publique.medicaments.gouv.fr/telechargement">Base de données publique des médicaments</a>, fichier des spécialités du 30/11/2026. Vérification lexicale du nom et d’un dosage compatible. Ce contrôle ne détermine ni la spécialité exacte ni la pertinence clinique de la posologie.</p>"""
        html = html.replace('</html>',credits+'</html>')
    return html


if __name__ == '__main__':
    dossier = Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/'tests/resultats_qwen'
    (dossier/'rapport.html').write_text(page(dossier),encoding='utf8')
