"""Relais terminologique local entre HAPI et https://tx.fhir.org/r4.

- HAPI demande ici si un code LOINC ou SNOMED CT existe. La réponse du serveur public est
  gardée sur disque : les contrôles suivants sont rapides et fonctionnent sans Internet.
- Seules des requêtes de terminologie sortent : un code, son système, sa version, son libellé.
  Toute autre demande est refusée, donc aucune lettre ne peut être envoyée par ce relais.
- Les codes propres à la démonstration (dossier codes/) sont fournis directement.

Bibliothèque standard uniquement. Lancé par infra/compose.yaml.
"""
import hashlib
import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit
from urllib.request import Request, urlopen

# Remplaçable par un serveur terminologique national ou celui du client.
PUBLIC = os.environ.get("TERMINOLOGIE_PUBLIQUE") or "https://tx.fhir.org"
ICI = Path(__file__).resolve().parent
CACHE = ICI / "cache"
LOCAUX = {c["url"]: c for c in (json.loads(f.read_text(encoding="utf8"))
                                for f in sorted((ICI / "codes").glob("*.json")))}

LECTURES = {"/r4/ValueSet", "/r4/CodeSystem", "/r4/metadata"}
CONTROLES = {"/r4/ValueSet/$validate-code", "/r4/CodeSystem/$validate-code", "/r4/CodeSystem/$lookup"}
PARAMETRES = {"url", "code", "system", "display", "version", "valueSetVersion", "systemVersion",
              "displayLanguage", "property", "_summary", "_count", "_format"}


def autorisee(methode, chemin, corps):
    """Ne laisser sortir que des questions sur des codes."""
    partie = urlsplit(chemin)
    if not set(parse_qs(partie.query, keep_blank_values=True)) <= PARAMETRES:
        return False
    if methode == "GET":
        return partie.path in LECTURES | CONTROLES and not corps
    try:
        demande = json.loads(corps)
        noms = {p["name"] for p in demande["parameter"]}
        simples = all(isinstance(v, (str, bool)) for p in demande["parameter"] for v in p.values())
    except (ValueError, KeyError, TypeError, AttributeError):
        return False
    return (partie.path in CONTROLES and set(demande) == {"resourceType", "parameter"}
            and noms <= PARAMETRES and simples)


def recherche(ressources):
    return {"resourceType": "Bundle", "type": "searchset", "total": len(ressources),
            "entry": [{"resource": r} for r in ressources]}


def refus(message, code="not-found"):
    return {"resourceType": "OperationOutcome",
            "issue": [{"severity": "error", "code": code, "diagnostics": message}]}


def interroger(methode, chemin, corps):
    """Appeler le serveur public. Renvoie (statut, réponse)."""
    requete = Request(PUBLIC + chemin, method=methode, data=corps or None, headers={
        "Accept": "application/fhir+json", "Content-Type": "application/fhir+json",
        "User-Agent": "relais-terminologie-demo"})
    try:
        with urlopen(requete, timeout=30) as r:
            return r.status, json.load(r)
    except HTTPError as e:
        return e.code, json.load(e)


def controler_local(corps):
    """Vérifier un code de la démonstration ; None si le système n'est pas local."""
    demande = {p["name"]: next(v for k, v in p.items() if k != "name")
               for p in json.loads(corps)["parameter"]}
    systeme = LOCAUX.get(demande.get("url"))
    if not systeme:
        return None
    libelle = next((c["display"] for c in systeme["concept"] if c["code"] == demande.get("code")), None)
    reponse = [{"name": "result", "valueBoolean": libelle is not None}]
    reponse.append({"name": "display", "valueString": libelle} if libelle else
                   {"name": "message", "valueString": f"Code inconnu : {demande.get('code')}"})
    return {"resourceType": "Parameters", "parameter": reponse}


def deduire_systeme(corps):
    """HAPI vérifie « MORN » sans donner son système : demander au serveur de le déduire de la liste."""
    demande = json.loads(corps)
    noms = {p["name"] for p in demande["parameter"]}
    if "code" not in noms or noms & {"system", "inferSystem"}:
        return corps
    demande["parameter"].append({"name": "inferSystem", "valueBoolean": True})
    return json.dumps(demande).encode()


def repondre(methode, chemin, corps=b""):
    if not autorisee(methode, chemin, corps):
        return 403, refus("Requête refusée : seuls des codes peuvent être vérifiés.", "forbidden")
    partie = urlsplit(chemin)
    url = parse_qs(partie.query).get("url", [""])[0]
    if methode == "GET" and url in LOCAUX:
        return 200, recherche([LOCAUX[url]] if partie.path == "/r4/CodeSystem" else [])
    if url.startswith("urn:example:"):
        return 200, recherche([])
    if methode == "POST" and partie.path == "/r4/CodeSystem/$validate-code":
        local = controler_local(corps)
        if local:
            return 200, local

    if methode == "POST" and partie.path == "/r4/ValueSet/$validate-code":
        corps = deduire_systeme(corps)
    cle = hashlib.sha256(f"{methode} {chemin}\n".encode() + corps).hexdigest()
    fichier = CACHE / f"{cle}.json"
    if fichier.exists():
        garde = json.loads(fichier.read_text(encoding="utf8"))
        return garde["statut"], garde["reponse"]
    try:
        statut, reponse = interroger(methode, chemin, corps)
    except (OSError, ValueError):
        statut, reponse = 503, None
    if statut < 500 and statut != 429:
        CACHE.mkdir(exist_ok=True)
        temporaire = fichier.with_suffix(f".{id(reponse)}.tmp")
        temporaire.write_text(json.dumps({"demande": f"{methode} {chemin}", "corps": corps.decode("utf8"),
                                          "statut": statut, "reponse": reponse},
                                         ensure_ascii=False), encoding="utf8")
        temporaire.replace(fichier)
        return statut, reponse
    # Hors connexion et jamais demandé : « inconnu », HAPI garde alors un avertissement.
    print("Serveur public indisponible :", methode, chemin, corps.decode("utf8"), flush=True)
    if methode == "GET" and partie.path in LECTURES:
        return 200, recherche([])
    return 404, refus("Serveur terminologique public indisponible.")


class Relais(BaseHTTPRequestHandler):
    def traiter(self):
        taille = int(self.headers.get("Content-Length") or 0)
        statut, reponse = repondre(self.command, self.path, self.rfile.read(taille) if taille else b"")
        contenu = json.dumps(reponse, ensure_ascii=False).encode("utf8")
        self.send_response(statut)
        self.send_header("Content-Type", "application/fhir+json; charset=utf-8")
        self.send_header("Content-Length", str(len(contenu)))
        self.end_headers()
        self.wfile.write(contenu)

    do_GET = do_POST = traiter

    def log_message(self, *_):
        pass


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8010
    print(f"Relais terminologique prêt sur le port {port}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", port), Relais).serve_forever()
