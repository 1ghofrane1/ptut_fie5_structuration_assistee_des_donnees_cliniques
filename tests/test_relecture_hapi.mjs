import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';

const html=readFileSync('web/Maquette_Fyrstain_V6.html','utf8');
const script=html.split('<script>')[1].split("$('#reset').onclick=")[0];
const ctx=vm.createContext({document:{querySelector:()=>({})},crypto,structuredClone,fetch,AbortSignal,
  location:{protocol:'http:',hostname:'127.0.0.1'}});
vm.runInContext(script,ctx);
const original={resourceType:'Bundle',type:'document',identifier:{system:'urn:test',value:'demo'},
  entry:[{fullUrl:'urn:uuid:abc',resource:{resourceType:'Composition',id:'abc',
    text:{div:'<div xmlns="http://www.w3.org/1999/xhtml" lang="fr" xml:lang="fr">L&#39;acte</div>'}}},
    {fullUrl:'urn:uuid:def',resource:{resourceType:'MedicationRequest',id:'def',dosageInstruction:[{text:'7 jours'}]}}]};
const copie=structuredClone(original);
copie.id='15';
copie.meta={lastUpdated:'2026-12-16T00:00:00Z',versionId:'1'};
for(const e of copie.entry)delete e.resource.id;
copie.entry[0].resource.text.div=copie.entry[0].resource.text.div.replace('&#39;',"'");
// HAPI réordonne les attributs : même sens, la lettre reste reconnue.
copie.entry[0].resource.text.div=copie.entry[0].resource.text.div
  .replace('<div xmlns="http://www.w3.org/1999/xhtml" lang="fr" xml:lang="fr">','<div xml:lang="fr" xmlns="http://www.w3.org/1999/xhtml" lang="fr">');
ctx.verifierLettre(original,copie,'15');
for(const modifier of [
  b=>b.id='16', b=>b.identifier.value='autre', b=>b.identifier.system='urn:autre',
  b=>b.entry.pop(), b=>b.entry.reverse(), b=>b.entry[0].resource.id='autre',
  b=>b.entry[0].resource.text.div+='x', b=>b.entry[0].resource.text.div=b.entry[0].resource.text.div.replace('xml:lang="fr"','xml:lang="en"'),
  b=>b.entry[0].resource.text.div=b.entry[0].resource.text.div.replace("L'acte","L'arrêt"), b=>b.entry[1].resource.dosageInstruction[0].text='3 jours'
]){
  const alteree=structuredClone(copie);
  modifier(alteree);
  assert.throws(()=>ctx.verifierLettre(original,alteree,'15'),/non confirmé/);
}
assert.equal(original.entry[0].resource.id,'abc');
console.log('Relecture simulée OK, 10 modifications détectées.');

// Optionnel, uniquement des GET sur le HAPI local.
if(process.argv[2]){
  const lettre=JSON.parse(readFileSync(process.argv[2],'utf8').replace(/^\uFEFF/,''));
  const ident=lettre.identifier;
  const recherche=await ctx.fhir('/Bundle?identifier='+encodeURIComponent(ident.system+'|'+ident.value),null,{cache:'no-store'});
  assert.equal(recherche.entry?.length,1,'Une seule lettre attendue dans HAPI');
  const id=recherche.entry[0].resource.id;
  const lu=await ctx.lireLettre(id,lettre);
  console.log('Bundle/'+id+' vérifié, '+lu.entry.length+' entrées conformes au fichier.');
}
