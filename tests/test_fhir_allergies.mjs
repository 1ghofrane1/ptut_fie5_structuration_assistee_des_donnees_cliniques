import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { webcrypto } from 'node:crypto';
import vm from 'node:vm';

const html = readFileSync('web/Maquette_Fyrstain_V6.html', 'utf8');
const script = html.match(/<script>([\s\S]*?)<\/script>/)?.[1]
  .replace(/\$\('#reset'\)\.onclick=[\s\S]*?;reset\(\);\s*$/, '');
assert.ok(script, 'Script de la maquette introuvable');

function generer(texte, interpretation) {
  const contexte = vm.createContext({
    crypto: webcrypto,
    location: { protocol: 'http:', hostname: '127.0.0.1' },
    document: { querySelector: () => ({}) },
  });
  vm.runInContext(script, contexte);
  contexte.texteTest = texte;
  contexte.interpretationTest = interpretation;
  return vm.runInContext(`
    stay = initialStay();
    transcript = texteTest;
    buildRows();
    rows.find(r => r.name === 'Allergies').meaning = interpretationTest;
    makeBundle();
  `, contexte);
}

const allergie = bundle => bundle.entry.map(e => e.resource)
  .filter(r => r.resourceType === 'AllergyIntolerance');

const nonConnue = allergie(generer('Allergies : Aucune allergie connue.', 'Absence explicite'));
assert.equal(nonConnue.length, 1);
assert.equal(nonConnue[0].code.coding[0].code, '716186003');
assert.equal(nonConnue[0].clinicalStatus.coding[0].code, 'active');
assert.equal(nonConnue[0].verificationStatus.coding[0].code, 'confirmed');

const probable = allergie(generer(
  'Allergies : Une allergie probable au produit C.', 'Information incertaine'));
assert.equal(probable.length, 1);
assert.equal(probable[0].verificationStatus.coding[0].code, 'unconfirmed');

const sansCertitude = allergie(generer(
  'Allergies : Éruption après le produit Z, sans certitude sur le lien.',
  'Information incertaine'));
assert.equal(sansCertitude[0].verificationStatus.coding[0].code, 'unconfirmed');

assert.equal(allergie(generer('', '')).length, 0);
assert.equal(allergie(generer(
  "Allergies : Pas d'allergie au produit C.", 'Absence explicite')).length, 0);

const contexte = vm.createContext({
  crypto: webcrypto,
  location: { protocol: 'http:', hostname: '127.0.0.1' },
  document: { querySelector: () => ({}) },
});
vm.runInContext(script, contexte);
contexte.propositions = {
  synthese: null, champs: {}, a_relire: [], alertes: [],
  allergies: [
    "Madame Martin me signale qu'elle aurait déjà présenté une réaction au produit H.",
    'Une allergie est possible, cela reste à confirmer.',
  ],
  prescriptions: [
    { produit: 'produit D', dose: null, rythme: 'le matin', voie: null,
      duree_jours: 5, condition: null, source: 'produit D le matin pendant 5 jours' },
    { produit: 'produit F', dose: null, rythme: 'le soir', voie: null,
      duree_jours: null, condition: null, source: 'produit F le soir' },
  ],
};
const controle = vm.runInContext(`
  stay = initialStay(); transcript = '';
  buildRows(); repartirPropositions([...propositions.allergies,...propositions.prescriptions.map(p=>p.source)].join(' '), propositions);
  const a = rows.find(r => r.name === 'Allergies');
  a.meaning = unsure(a.value) ? 'Information incertaine' : 'Présence confirmée';
  ({ allergie: a.value, statut: a.meaning,
     durees: rows.filter(r => r.med).map(r => r.value[4]),
     dureeFBloquee: blockers(rows.filter(r => r.med)[1]).includes('Durée'),
     libreBloque: blockers({name:'Passage libre',value:'Une allergie est possible.',deleted:false}).length > 0,
     introBloquee: blockers({name:'Passage libre',value:'Je dicte la lettre de sortie.',deleted:false}).length > 0,
     bundle: makeBundle() });
`, contexte);
assert.match(controle.allergie, /produit H/);
assert.match(controle.allergie, /à confirmer/);
assert.equal(controle.statut, 'Information incertaine');
assert.deepEqual(Array.from(controle.durees), ['5 jours', '']);
assert.equal(controle.dureeFBloquee, true);
assert.equal(controle.libreBloque, true);
assert.equal(controle.introBloquee, false);
const ressources = controle.bundle.entry.map(e => e.resource);
const allergies = ressources.filter(r => r.resourceType === 'AllergyIntolerance');
assert.equal(allergies[0].verificationStatus.coding[0].code, 'unconfirmed');
assert.equal(allergies[0].code.text, 'produit H');
assert.equal(ressources.filter(r => r.resourceType === 'MedicationRequest').length, 2);
assert.equal(vm.runInContext("validationBloquante({resourceType:'OperationOutcome',issue:[{severity:'error',code:'processing'}]})", contexte), true);
assert.equal(vm.runInContext("validationBloquante({resourceType:'OperationOutcome',issue:[{severity:'warning',code:'processing'}]})", contexte), false);

const multiples=allergie(generer("Allergies : pénicilline et latex.", "Présence confirmée"));
assert.equal(multiples.length,2);
assert.equal(multiples[0].code.text,'pénicilline');
assert.equal(multiples[1].code.text,'latex');
assert.ok(vm.runInContext("blockers({name:'Allergies',value:'Aucune allergie sauf au latex',meaning:'Absence explicite'}).length",contexte));
assert.ok(vm.runInContext("blockers({name:'Actes et examens',value:'Biopsie prévue demain'}).length",contexte));
console.log('Allergies multiples, négations, relecture et actes futurs vérifiés.');
