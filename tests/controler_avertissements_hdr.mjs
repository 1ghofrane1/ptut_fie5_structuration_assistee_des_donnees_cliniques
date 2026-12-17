// Génère une lettre codée avec la maquette, la contrôle avec HDR 1.0.0 et explique chaque avertissement.
//   node tests/controler_avertissements_hdr.mjs             contrôle seul
//   node tests/controler_avertissements_hdr.mjs --deposer   contrôle, dépôt et relecture
// Autre serveur : définir la variable FHIR_BASE.
import {readFileSync} from 'node:fs';
import vm from 'node:vm';
import assert from 'node:assert/strict';

const base=process.env.FHIR_BASE||'http://localhost:8090/fhir';
const deposer=process.argv.includes('--deposer');
// Avertissements compris et acceptés, voir docs/avertissements_hdr.md.
const CONNUS=[
  [/v3-ActCode#AMB/,'Classe de séjour AMB, hors du jeu de valeurs HDR'],
  [/terminology\.ehdsi\.eu/,'Jeu de valeurs eHDSI non publié sur le serveur terminologique'],
];
const script=readFileSync('web/Maquette_Fyrstain_V6.html','utf8').split('<script>')[1]
  .split("$('#reset').onclick=")[0].replace("const baseFHIR = 'http://localhost:8090/fhir'","const baseFHIR = '"+base+"'");
const elements=new Map();
const document={querySelector(c){
  if(!elements.has(c))elements.set(c,{replaceChildren(){},focus(){}});
  return elements.get(c);
}};
const ctx=vm.createContext({document,crypto,structuredClone,AbortSignal,fetch,URLSearchParams,
  location:{protocol:'http:',hostname:'127.0.0.1'}});
vm.runInContext(script,ctx);
const r=await vm.runInContext(`(async()=>{
  render=()=>{};
  stay=initialStay();
  transcript=['Motif : Cancer du sein gauche','Synthèse du séjour : Les suites sont "simples" & l\\'état est stable.',
    'Actes et examens : Tumorectomie du sein gauche','Allergies : Allergie possible à la pénicilline, à confirmer',
    'Prescription : Paracétamol ; Dose : 1 g ; Rythme : trois fois par jour ; Durée : 3 jours'].join('\\n');
  buildRows();
  const sct='http://snomed.info/sct',version=sct+'/900000000000207008/version/20260701';
  const codes={'Motif':['254837009','Malignant neoplasm of breast'],'Actes et examens':['735085002','Lumpectomy of left breast'],
    'Allergies':['764146007','Penicillin'],'Prescription':['777067000','Acetaminophen only product']};
  for(const x of rows){
    x.meaning=x.name==='Allergies'?'Information incertaine':'';
    if(codes[x.name])x.coding={system:sct,code:codes[x.name][0],display:codes[x.name][1],version};
    x.done=true;
  }
  bundle=makeBundle();valid=connecte=true;
  const debut=Date.now();
  let rapport,erreur;
  try{rapport=await controlerHDR(bundle)}catch(e){erreur=e.message;rapport=controleHDR?.rapport}
  return {rapport,erreur,bundle,secondes:(Date.now()-debut)/1000};
})()`,ctx);
if(r.erreur)console.error('Contrôle :',r.erreur);
let inconnus=0;
for(const c of r.rapport.controles){
  console.log(`\n${c.type} : ${c.erreurs} erreur(s), ${c.avertissements} avertissement(s)${c.bloquant?', bloquant':''}`);
  const groupes=new Map();
  for(const i of c.issues.filter(i=>i.severity!=='information')){
    const texte=i.diagnostics||'';
    const connu=i.severity==='warning'&&CONNUS.find(([motif])=>motif.test(texte));
    if(!connu)inconnus++;
    const cle=connu?'[expliqué] '+connu[1]:'[À EXAMINER] '+i.severity+' · '+texte.slice(0,200);
    groupes.set(cle,(groupes.get(cle)||0)+1);
  }
  for(const [cle,n] of groupes)console.log('  '+n+' × '+cle);
}
console.log(`\nDurée : ${r.secondes.toFixed(1)} s`);
assert.ok(!JSON.stringify(r.bundle).includes('xhtml\\" lang=\\"fr\\">'),'xml:lang manquant');
assert.ok(!r.erreur&&r.rapport.controles.length===2&&r.rapport.controles.every(c=>c.erreurs===0&&!c.bloquant),'Contrôle bloquant');
if(deposer){
  const id=await vm.runInContext('(async()=>{await deposer();return depot?.id})()',ctx);
  assert.ok(id,'Dépôt non confirmé : '+elements.get('#etat-service')?.textContent);
  console.log('Lettre déposée puis relue à l’identique : Bundle/'+id);
}
console.log(inconnus?inconnus+' avertissement(s) à examiner.':'Aucun avertissement inexpliqué.');
