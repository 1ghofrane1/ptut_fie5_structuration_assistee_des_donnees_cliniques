/* Recette de la transcription de test 5 sur le vrai worker et HAPI local.
   La durée de F est ajoutée ici comme correction fictive du médecin. */
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { spawnSync } from 'node:child_process';
import { webcrypto } from 'node:crypto';
import vm from 'node:vm';

const cas = JSON.parse(readFileSync('tests/dictee/cas_structuration.json', 'utf8'))
  .find(x => x.nom === 'audio_test_5');
assert.ok(cas);
const extraction = spawnSync('python', ['-c',
  "import sys,json; sys.path.insert(0,'worker'); from structuration import structurer; print(json.dumps(structurer(sys.stdin.read()),ensure_ascii=False))"],
  { input: cas.texte, encoding: 'utf8', env: { ...process.env, PYTHONIOENCODING: 'utf-8', PYTHONDONTWRITEBYTECODE: '1' } });
if (extraction.status !== 0) throw Error(extraction.stderr || 'Extraction indisponible');
const resultat = JSON.parse(extraction.stdout);
const html = readFileSync('web/Maquette_Fyrstain_V6.html', 'utf8');
const script = html.match(/<script>([\s\S]*?)<\/script>/)?.[1]
  .replace(/\$\('#reset'\)\.onclick=[\s\S]*?;reset\(\);\s*$/, '');
assert.ok(script);
const contexte = vm.createContext({ crypto: webcrypto,
  location: { protocol: 'http:', hostname: '127.0.0.1' },
  document: { querySelector: () => ({}) } });
vm.runInContext(script, contexte);
contexte.texteTest = cas.texte;
contexte.resultatTest = resultat;
const controle = vm.runInContext(`
  stay = initialStay(); transcript = texteTest; buildRows();
  repartirPropositions(texteTest, resultatTest);
  const prescriptions = rows.filter(r => r.med);
  const dureeFAvant = prescriptions[1].value[4];
  prescriptions[1].value[4] = '3 jours'; // saisie fictive du praticien pour la recette
  for (const r of rows) {
    if (clinical.has(r.name) && r.value.trim())
      r.meaning = unsure(r.value) ? 'Information incertaine' : isNeg(r.value) ? 'Absence explicite' : 'Présence confirmée';
    r.done = true;
  }
  ({ dureeFAvant, libres: rows.filter(r => r.name === 'Passage libre').map(r => r.value),
     bundle: makeBundle() });
`, contexte);
assert.equal(controle.dureeFAvant, '');
assert.equal(controle.libres.length, 0);
const bundle = JSON.parse(JSON.stringify(controle.bundle));
const ressources = bundle.entry.map(e => e.resource);
const allergies = ressources.filter(r => r.resourceType === 'AllergyIntolerance');
const medications = ressources.filter(r => r.resourceType === 'MedicationRequest');
assert.equal(allergies.length, 1);
assert.equal(allergies[0].verificationStatus.coding[0].code, 'unconfirmed');
assert.equal(medications.length, 2);
assert.deepEqual(medications.map(r => r.dosageInstruction[0].timing.repeat.boundsDuration.value), [5, 3]);

for (const [type, profil, ressource] of [
  ['Composition', 'http://hl7.eu/fhir/hdr/StructureDefinition/composition-eu-hdr', ressources[0]],
  ['Bundle', 'http://hl7.eu/fhir/hdr/StructureDefinition/bundle-eu-hdr', bundle],
]) {
  const url = `http://localhost:8090/fhir/${type}/$validate?profile=${encodeURIComponent(profil + '|1.0.0')}`;
  const response = await fetch(url, { method: 'POST', headers: {
    Accept: 'application/fhir+json', 'Content-Type': 'application/fhir+json',
  }, body: JSON.stringify(ressource) });
  const outcome = await response.json();
  const erreurs = (outcome.issue || []).filter(i => ['error', 'fatal'].includes(i.severity));
  const avertissements = (outcome.issue || []).filter(i => i.severity === 'warning');
  contexte.outcomeTest = outcome;
  const bloque = vm.runInContext('validationBloquante(outcomeTest)', contexte);
  console.log(`${type}: HTTP ${response.status}, ${erreurs.length} erreur(s), ${avertissements.length} avertissement(s), dépôt ${bloque ? 'bloqué' : 'autorisé'}`);
  if (!response.ok || bloque) {
    console.error(JSON.stringify(erreurs.length ? erreurs : outcome, null, 2));
    process.exitCode = 1;
  }
}
