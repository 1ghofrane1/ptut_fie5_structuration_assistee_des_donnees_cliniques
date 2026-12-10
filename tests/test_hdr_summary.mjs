import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { webcrypto } from 'node:crypto';
import vm from 'node:vm';

const html = readFileSync('web/Maquette_Fyrstain_V6.html', 'utf8');
const script = html.match(/<script>([\s\S]*?)<\/script>/)?.[1]
  .replace(/\$\('#reset'\)\.onclick=[\s\S]*?;reset\(\);\s*$/, '');
assert.ok(script);

const contexte = vm.createContext({
  crypto: webcrypto,
  location: { protocol: 'http:', hostname: '127.0.0.1' },
  document: { querySelector: () => ({}) },
});
vm.runInContext(script, contexte);

const resultat = await vm.runInContext(`(async () => {
  stay = initialStay();
  transcript = 'Prescription : Produit A ; Durée : 7 jours';
  await preparerLignes();
  const synthese = rows.find(r => r.name === 'Synthèse du séjour');
  const bloqueSansSynthese = !ready() && blockers(synthese).length > 0;
  synthese.value = 'Séjour du cas fictif revu par le médecin.';
  for (const r of rows) r.done = true;
  const pretAvecSynthese = ready();
  const composition = makeBundle().entry[0].resource;
  return { bloqueSansSynthese, pretAvecSynthese, sections: composition.section };
})()`, contexte);

assert.equal(resultat.bloqueSansSynthese, true);
assert.equal(resultat.pretAvecSynthese, true);
assert.ok(resultat.sections.some(section => section.code?.coding?.some(coding =>
  coding.system === 'http://loinc.org' && coding.code === '8648-8')));
console.log('Section HDR obligatoire présente après relecture de la synthèse.');
