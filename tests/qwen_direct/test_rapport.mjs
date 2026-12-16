// Contrôle hors ligne de la navigation et de la fidélité des réponses affichées.
import { readFileSync } from 'node:fs';
import { runInNewContext } from 'node:vm';
import assert from 'node:assert/strict';

for (const mode of ['sorties','sans_gabarit']) {
  const lire = fichier => readFileSync(new URL(mode+'/'+fichier, import.meta.url),'utf8');
  const html = lire('rapport.html');
  const [donnees, script] = [...html.matchAll(/<script[^>]*>([\s\S]*?)<\/script>/g)].map(m=>m[1]);
  const elements = {};
  for (const [,id] of html.matchAll(/ id="([^"]+)"/g)) {
    elements[id] = {
      options: [], rows: [],
      add(o){ this.options.push(o.value); this.value ??= o.value },
      insertRow(){ const row={cells:[],appendChild(v){this.cells.push(v)}}; this.rows.push(row); return row }
    };
  }
  elements.data.textContent = donnees;
  const document = {getElementById:id=>elements[id], createElement:()=>({style:{},appendChild(){}})};
  class Option {constructor(label,value){this.value=value}}
  runInNewContext(script,{document,Option},{timeout:2000});
  assert.equal(elements.classement.rows.length,6);
  assert.equal(elements.choix.options.length,6);
  assert.equal(elements.cas.options.length,12);
  for(const id of elements.cas.options) for(const modele of elements.choix.options){
    elements.cas.value=id;
    elements.choix.value=modele;
    elements.choix.onchange();
    const chemin=modele.replace(':','-')+(mode==='sorties'?'/':'-')+id.padStart(5,'0')+'.json';
    const {brut}=JSON.parse(lire(chemin));
    assert.equal(elements.reponse.textContent,(brut.response??brut.message.content)||'(réponse vide)');
    assert.ok(elements.original.textContent.length);
    assert.ok(JSON.parse(elements.ref.textContent).prescriptions);
    assert.ok(!elements.etat.textContent.includes('undefined'));
  }
  console.log(mode, '72 réponses vérifiées');
}
