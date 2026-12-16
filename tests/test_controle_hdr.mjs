import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';

const script=readFileSync('web/Maquette_Fyrstain_V6.html','utf8').split('<script>')[1].split("$('#reset').onclick=")[0];
const elements=new Map();
const document={querySelector(c){
  if(!elements.has(c))elements.set(c,{replaceChildren(){},focus(){}});
  return elements.get(c);
}};
const ctx=vm.createContext({document,assert,crypto,structuredClone,AbortSignal,Response,
  location:{protocol:'http:',hostname:'127.0.0.1'}});
vm.runInContext(script,ctx);
await vm.runInContext(`(async()=>{
  render=()=>{};
  stay=initialStay();
  transcript=initialText;
  assert.ok(showDictation().includes('Charger une dictée libre fictive'));
  transcript='Conclusion : <texte à relire>';
  assert.ok(aideSynthese().includes('&lt;texte à relire&gt;'));
  transcript="Synthèse du séjour : L'acte <fictif> & le suivi.\\nAllergies : Produit B";
  await preparerLignes();
  const r=rows.find(x=>x.name==='Allergies');
  r.meaning='Présence confirmée';
  rows.forEach(x=>x.done=true);
  assert.ok(wasChanged(r));
  assert.equal(evalRow(r),'Corrigé');
  bundle=makeBundle();
  assert.ok(JSON.stringify(bundle).includes('&lt;fictif&gt; &amp;'));
  const trace=bundle.entry.find(e=>e.resource.resourceType==='QuestionnaireResponse').resource;
  assert.ok(trace.item.some(i=>i.item?.some(j=>j.linkId==='etat-relu')));
  valid=connecte=true;
  let erreur=true, depots=0, copie;
  const reponse=(obj,status=200)=>new Response(JSON.stringify(obj),{status});
  fetch=async(url,options)=>{
    if(url.endsWith('/metadata'))return reponse({rest:[{resource:[{type:'Bundle',interaction:[{code:'create'}]}]}]});
    if(url.includes('StructureDefinition?'))return reponse({entry:[{resource:{url:decodeURIComponent(url.split('url=')[1].split('&')[0]),version:'1.0.0'}}]});
    if(url.includes('$validate')){
      const bloque=erreur&&url.includes('Composition');
      return reponse({resourceType:'OperationOutcome',issue:[{severity:bloque?'error':'warning',code:'processing'}]},bloque?422:200);
    }
    if(url===baseFHIR){
      depots++;
      copie={...JSON.parse(options.body).entry[0].resource,id:'42'};
      return reponse({type:'transaction-response',entry:[{response:{status:'201 Created',location:'Bundle/42/_history/1'}}]});
    }
    assert.ok(url.endsWith('/Bundle/42'));
    return reponse(copie);
  };
  await deposer();
  assert.equal(depots,0);
  assert.ok(etatDepot().includes('1 erreur'));
  assert.ok(etatDepot().includes('Télécharger le rapport'));
  erreur=false;
  await deposer();
  assert.equal(depots,1);
  assert.ok(etatDepot().includes('dépôt confirmé. Bundle/42'));
  assert.ok(letter().includes('Télécharger le rapport HDR'));
  assert.ok(letter().includes('Rouvrir la lettre enregistrée'));
  await deposer();
  assert.equal(depots,1);
  copie.entry[0].resource.title='Altération';
  await rouvrir();
  assert.equal(depot,null);
  assert.ok($('#etat-service').textContent.includes('diffère'));
  bundle=makeBundle();
  assert.equal(resumeControle(),'');
})()`,ctx);
console.log('Contrôle HDR simulé, blocage, dépôt unique et relecture vérifiés.');
