import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';

// Cas fictif de recette technique. Les confirmations sont simulées, sans dépôt.
const html=readFileSync('web/Maquette_Fyrstain_V6.html','utf8');
const script=html.split('<script>')[1].split("$('#reset').onclick=")[0];
const elements=new Map();
const document={querySelector(key){
  if(!elements.has(key))elements.set(key,{isConnected:true,replaceChildren(){},focus(){}});
  return elements.get(key);
}};
const libre=process.argv.includes('--libre');
const exemple=readFileSync('tests/dictee/senologie_libre.txt','utf8').trim();
const contexte=vm.createContext({libre,exemple,document,crypto,fetch,AbortSignal,URLSearchParams,structuredClone,
  confirm:()=>true,location:{protocol:'http:',hostname:'127.0.0.1'},assert,console});
vm.runInContext(script,contexte);
await vm.runInContext(`(async()=>{
  render=()=>{};
  stay=initialStay();
  transcript=[
    'Motif : Cancer du sein gauche.',
    'Actes et examens : Tumorectomie du sein gauche réalisée.',
    'Synthèse du séjour : Suites opératoires simples.',
    'Allergies : Allergie possible à la pénicilline.',
    'Prescription : paracétamol ; Durée : 2 semaines',
    'Prescription : Produit B',
    'Prescription : Produit C ; Durée : 1 mois'
  ].join('\\n');
  if(libre){
    assert.equal(exemple,exempleLibre);
    transcript=exempleLibre;
  }
  await preparerLignes();
  reponseSDC=await peupler();
  const meds=rows.filter(r=>r.med);
  if(libre){
    assert.equal(meds.length,1);
    assert.equal(meds[0].value[0],'paracétamol');
    assert.equal(meds[0].value[4],'3 jours');
    assert.ok(rows.find(r=>r.name==='Synthèse du séjour').value.includes('simples'));
    assert.ok(rows.find(r=>r.name==='Planification des soins').value.includes('dix jours'));
  }else{
    assert.equal(meds[1].value[4],'');
    meds[1].value[4]='3';
    assert.ok(blockers(meds[1]).includes('Durée'));
    meds[1].value[4]='3 jours';
  }
  for(const [name,term,code] of [
    ['Motif','breast cancer','254837009'],
    ['Actes et examens','lumpectomy','735085002'],
    ['Allergies','pénicilline','764146007'],
    ['Prescription','paracetamol','777067000']
  ]){
    const i=rows.findIndex(r=>r.name===name),r=rows[i];
    $('#lookup'+i).value=term;
    await searchCode(i);
    const k=suggestionsParLigne.get(r)?.findIndex(o=>o.code===code);
    assert.ok(k>=0,term+' : '+$('#codes'+i).textContent);
    chooseCode(i,k);
    assert.equal(r.coding.code,code);
  }
  for(const r of rows)r.done=true;
  const b=makeBundle(await extraire());
  const resources=b.entry.map(e=>e.resource);
  const c=resources[0];
  assert.equal(c.resourceType,'Composition');
  const expected={Condition:'254837009',Procedure:'735085002',AllergyIntolerance:'764146007',MedicationRequest:'777067000'};
  for(const [type,code] of Object.entries(expected)){
    const e=b.entry.find(x=>x.resource.resourceType===type);
    assert.ok(c.section.some(s=>s.entry?.some(ref=>ref.reference===e.fullUrl)));
    const concept=e.resource.code||e.resource.medicationCodeableConcept;
    assert.equal(concept.coding[0].code,code);
  }
  assert.equal(resources.find(x=>x.resourceType==='AllergyIntolerance').verificationStatus.coding[0].code,'unconfirmed');
  const durations=resources.filter(x=>x.resourceType==='MedicationRequest').map(x=>x.dosageInstruction[0].timing.repeat.boundsDuration);
  assert.equal(durations.map(q=>q.value+q.code).join(','),libre?'3d':'2wk,3d,1mo');
  assert.ok(resources.every(r=>r.text?.div));
  const trace=resources.find(r=>r.resourceType==='QuestionnaireResponse');
  assert.ok(trace.authored);
  assert.equal(trace.item.filter(i=>i.item?.some(j=>j.linkId==='code-relu')).length,4);
  const rapport=await controlerHDR(b);
  assert.equal(rapport.controles.length,2);
  for(const controle of rapport.controles){
    assert.ok(!controle.bloquant);
    assert.ok(!controle.issues.some(i=>i.diagnostics?.includes('dom-6')));
    console.log(controle.type,'HDR 1.0.0 : 0 erreur,',controle.avertissements,'avertissements');
  }
})()`,contexte);
