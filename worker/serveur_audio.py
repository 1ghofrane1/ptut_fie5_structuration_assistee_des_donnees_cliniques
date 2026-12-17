import json

from flask import Flask, jsonify, request
from faster_whisper import WhisperModel

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 25 * 1024 * 1024

# Le modèle est chargé une seule fois au démarrage.
modele = WhisperModel("small", device="cpu", compute_type="int8")

@app.after_request
def autoriser_maquette(reponse):
    reponse.headers["Access-Control-Allow-Origin"] = "http://127.0.0.1:8000"
    return reponse

@app.post("/transcrire")
def transcrire():
    audio = request.files.get("audio")
    if audio is None or not audio.filename:
        return jsonify(erreur="Aucun fichier audio reçu."), 400

    try:
        segments, _ = modele.transcribe(
            audio.stream, language="fr",
            initial_prompt="Vocabulaire de sénologie : tumorectomie, anatomopathologie, pansement, cicatrice, consultation.",
        )
        texte = " ".join(segment.text.strip() for segment in segments)
    except Exception:
        app.logger.exception("Échec de la transcription")
        return jsonify(erreur="Impossible de transcrire ce fichier audio."), 422

    return jsonify(texte=texte)


@app.post("/structurer")
def proposer_rubriques():
    from structuration import structurer, SourceInvalide
    texte = request.form.get("texte", "").strip()
    if not texte:
        return jsonify(erreur="La transcription est vide."), 400
    try:
        return jsonify(structurer(texte))
    except SourceInvalide as erreur:
        return jsonify(erreur=str(erreur)), 422
    except (OSError, ValueError, KeyError, TypeError) as erreur:
        app.logger.warning("Extraction indisponible : %s", type(erreur).__name__)
        return jsonify(erreur="Extraction indisponible. Vérifiez que Qwen est lancé dans Ollama."), 503


@app.post("/suivi")
def proposer_suivi():
    """Examens en attente, soins, consultations et côté opéré. Sans appel à Qwen."""
    from suivi import lire_suivi
    try:
        return jsonify(lire_suivi(json.loads(request.form.get("rubriques", ""))))
    except (ValueError, TypeError, AttributeError):
        return jsonify(erreur="Les rubriques reçues sont illisibles."), 400


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8001)
