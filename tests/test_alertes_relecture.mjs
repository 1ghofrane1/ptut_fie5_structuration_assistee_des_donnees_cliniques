// Alertes du worker visibles à la relecture, et trace « proposition initiale / valeur relue ».
import {readFileSync} from 'node:fs';
import vm from 'node:vm';
import assert from 'node:assert/strict';

const html=readFileSync('web/Maquette_Fyrstain_V6.html','utf8');
const ctx=vm.createContext({document:{querySelector:()=>({})},assert,crypto,fetch,AbortSignal,
  URLSearchParams,structuredClone,location:{protocol:'file:',hostname:''}});
vm.runInContext(html.split('<script>')[1].split("$('#reset').onclick=")[0],ctx);
await vm.runInContext(`(async()=>{
  stay=initialStay();
  transcript='Suites simples. Allergie au tramadol. Tramadol 50 mg pendant 3 jours.';
  proposerPassages=async texte=>repartirPropositions(texte,{synthese:'Suites simples.',champs:{},a_relire:[],
    allergies:['Allergie au tramadol.'],
    prescriptions:[{produit:'Tramadol',dose:'50 mg',rythme:null,voie:null,condition:null,duree_jours:3,source:'Tramadol 50 mg pendant 3 jours.'}],
    alertes:[{type:'contradiction',message:'Tramadol est prescrit <b>malgré</b> une allergie.',sources:['Allergie au tramadol.']}]});
  await preparerLignes();
  const panneau=pointsView();
  assert.match(panneau,/Contradiction/);
  assert.match(panneau,/Tramadol est prescrit &lt;b&gt;/);
  // La contradiction est aussi signalée sur la ligne dont vient la phrase.
  assert.equal(pointsATraiter().filter(p=>p.niveau==='contradiction').length,1);
  assert.equal(niveauLigne(rows.find(r=>r.name==='Allergies')),'contradiction');
  assert.doesNotMatch(panneau,/<b>/);
  const rx=rows.find(r=>r.med);
  rx.value[4]='5 jours'; rx.done=true;
  assert.equal(rx.initial[4],'3 jours');
  assert.equal(rx.source,'Tramadol 50 mg pendant 3 jours.');
  assert.equal(evalRow(rx),'Corrigé');
  // Une nouvelle dictée ne garde pas les alertes de la précédente.
  proposerPassages=async()=>{};
  await preparerLignes();
  assert.deepEqual([...pointsATraiter().filter(p=>p.alerte)],[]);
})()`,ctx);
console.log('Alertes affichées, proposition initiale et correction conservées.');
