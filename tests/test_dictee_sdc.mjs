// Worker local et vrai moteur SDC, sans modifier la lettre stockée dans HAPI.
import {readFileSync} from 'node:fs';
import {execFileSync} from 'node:child_process';
import vm from 'node:vm';
import assert from 'node:assert/strict';

const html=readFileSync('web/Maquette_Fyrstain_V6.html','utf8');
const dicteeTest='Une tumorectomie a été réalisée sans difficulté. Une biopsie est prévue demain. Les suites opératoires ont été simples. Produit A, 7 jours, produit B.';
const python=`
import sys,json
sys.path.insert(0,'worker')
from structuration import structurer
print(json.dumps(structurer(sys.stdin.read())))
`;
const resultatTest=JSON.parse(execFileSync('python',['-B','-X','utf8','-c',python],
  {input:dicteeTest,encoding:'utf8'}));
const ctx=vm.createContext({document:{querySelector:()=>({})},assert,crypto,fetch,AbortSignal,
  URLSearchParams,structuredClone,location:{protocol:'http:',hostname:'127.0.0.1'},dicteeTest,resultatTest});
vm.runInContext(html.split('<script>')[1].split("$('#reset').onclick=")[0],ctx);
await vm.runInContext(`(async()=>{
  stay=initialStay();
  transcript=dicteeTest;
  // Utiliser directement le module Python modifié, même si Flask charge encore une ancienne version.
  proposerPassages=async texte=>repartirPropositions(texte,resultatTest);
  await preparerLignes();
  reponseSDC=await peupler();
  const meds=rows.filter(r=>r.med);
  assert.equal(meds.length,2);
  assert.equal(meds[0].value[0],'Produit A');
  assert.equal(meds[0].value[4],'7 jours');
  assert.equal(meds[1].value[0],'produit B');
  assert.equal(meds[1].value[4],'');
  meds[1].value[4]='3 jours';
  const b=makeBundle(await extraire());
  const rx=b.entry.map(e=>e.resource).filter(r=>r.resourceType==='MedicationRequest');
  assert.equal(rx.map(r=>r.dosageInstruction[0].timing.repeat.boundsDuration.value).join(','),'7,3');
})()`,ctx);
console.log('Worker et HAPI SDC vérifiés. A conserve 7 jours et B reçoit 3 jours.');
