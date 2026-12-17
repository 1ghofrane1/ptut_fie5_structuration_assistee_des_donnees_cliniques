// Prescriptions : du texte relu aux MedicationRequest FHIR.
//   node tests/test_posologie_fhir.mjs          sans réseau ni Qwen
//   node tests/test_posologie_fhir.mjs --hdr    puis $populate, $extract et contrôle HDR 1.0.0 sur HAPI
//   ajouter --qwen pour lire la phrase à trois médicaments avec le vrai worker
//   ajouter --deposer pour déposer la lettre fictive et la relire (FHIR_BASE pour un autre serveur)
import {readFileSync} from 'node:fs';
import {execFileSync} from 'node:child_process';
import vm from 'node:vm';
import assert from 'node:assert/strict';

const base=process.env.FHIR_BASE||'http://localhost:8090/fhir';
const script=readFileSync('web/Maquette_Fyrstain_V6.html','utf8').split('<script>')[1]
  .split("$('#reset').onclick=")[0].replace("const baseFHIR = 'http://localhost:8090/fhir'","const baseFHIR = '"+base+"'");
const ctx=vm.createContext({document:{querySelector:()=>({replaceChildren(){},focus(){}})},crypto,structuredClone,fetch,
  AbortSignal,URLSearchParams,location:{protocol:'http:',hostname:'127.0.0.1'}});
vm.runInContext(script,ctx);
const json=code=>JSON.parse(vm.runInContext('JSON.stringify('+code+')',ctx));
const lire=rx=>{ctx.ligne=[rx.produit||'PRODUIT',rx.dose||'',rx.rythme||'',rx.voie||'',rx.duree||'',rx.condition||'',rx.quantite||''];
  return json('lirePosologie(ligne)')};
const rythme=texte=>lire({rythme:texte}).dosage.timing.repeat;

const ucum=(value,unit,code=unit)=>({value,unit,system:'http://unitsofmeasure.org',code});
const forme=(value,unit,code)=>({value,unit,system:'http://snomed.info/sct',code});

// 1. Fréquence, période, moments. undefined : non compris, donc gardé en texte.
const jour=(frequency,when)=>({frequency,period:1,periodUnit:'d',...(when?{when}:{})});
for(const [texte,attendu] of [
  ['trois fois par jour',jour(3)],['3 fois par jour',jour(3)],['x 4 / jour',jour(4)],['×3/j',jour(3)],['3 prises par jour',jour(3)],
  ['2 à 3 fois par jour',{frequency:2,frequencyMax:3,period:1,periodUnit:'d'}],
  ['une fois par semaine',{frequency:1,period:1,periodUnit:'wk'}],['2 fois par mois',{frequency:2,period:1,periodUnit:'mo'}],
  ['toutes les 6 heures',{frequency:1,period:6,periodUnit:'h'}],['/8h',{frequency:1,period:8,periodUnit:'h'}],['par 6h',{frequency:1,period:6,periodUnit:'h'}],
  ['1 toutes les 6h',{frequency:1,period:6,periodUnit:'h'}],['toutes les quatre à six heures',{frequency:1,period:4,periodMax:6,periodUnit:'h'}],
  ['tous les 2 jours',{frequency:1,period:2,periodUnit:'d'}],['un jour sur deux',{frequency:1,period:2,periodUnit:'d'}],
  ['le matin',jour(1,['MORN'])],['matin midi et soir',jour(3,['MORN','NOON','EVE'])],['Matin, Soir',jour(2,['MORN','EVE'])],
  ['3 fois par jour, matin, midi et soir',jour(3,['MORN','NOON','EVE'])],["l'après-midi",jour(1,['AFT'])],
  ['le soir au coucher',jour(1,['HS'])],['tous les matins',jour(1,['MORN'])],['1-0-1',jour(2,['MORN','EVE'])],['1-1-1-1',jour(4,['MORN','NOON','EVE','HS'])],
  ['trois fois par jour avant les repas',jour(3,['AC'])],['au cours des repas',{when:['C']}],['matin et soir avant les repas',jour(2,['ACM','ACV'])],
  ['avant les trois repas',jour(3,['AC'])],['le matin au petit déjeuner',jour(1,['CM'])],['après le dîner',jour(1,['PCV'])],
  ['à 8 h et 20h30',{frequency:2,period:1,periodUnit:'d',timeOfDay:['08:00:00','20:30:00']}],
  ['chaque lundi',{frequency:1,period:1,periodUnit:'d',dayOfWeek:['mon']}],
  ['maximum 3/j',{frequencyMax:3,period:1,periodUnit:'d'}],['3 fois par jour maximum',{frequencyMax:3,period:1,periodUnit:'d'}],
  // Contradictoire, dégressif ou inconnu : jamais lu à moitié.
  ['3 fois par jour matin et soir',undefined],['3 fois par jour puis 2 fois par jour',undefined],['2-0-1',undefined],
  ['1 comprimé le matin et 2 comprimés le soir',undefined],['le matin et 1 g le soir',undefined],['3 fois par jour sauf le dimanche',undefined],
  ['1 le matin',jour(1,['MORN'])],['1 x 2 / jour',jour(2)],
  ['2 le soir',undefined],['2 x 3/j',undefined],['x 2',undefined],['maximum toutes les 4 heures',undefined],
  ['2 toutes les 6 h',undefined],['selon protocole',undefined],['à 8 h le matin',undefined],['3 à 2 fois par jour',undefined],['0 fois par jour',undefined],
])assert.deepEqual(rythme(texte),attendu,texte);

// 2. Quantité par prise et unités.
for(const [rx,attendu] of [
  [{dose:'1 g',rythme:'trois fois par jour'},{doseQuantity:ucum(1,'g')}],
  [{dose:'0,4 mL',rythme:'le soir'},{doseQuantity:ucum(0.4,'mL')}],[{dose:'50 µg'},{doseQuantity:ucum(50,'µg','ug')}],
  [{dose:'4 000 UI',rythme:'1 injection par jour'},{doseQuantity:ucum(4000,'UI','[iU]')}],[{dose:'3 MUI'},{doseQuantity:ucum(3,'MUI','M[iU]')}],
  [{dose:'deux cent cinquante milligrammes'},{doseQuantity:ucum(250,'mg')}],
  [{dose:'500 mg à 1 g'},undefined],[{dose:'500 à 1000 mg'},{doseRange:{low:ucum(500,'mg'),high:ucum(1000,'mg')}}],
  [{quantite:'deux comprimés',rythme:'matin et soir'},{doseQuantity:forme(2,'comprimé','732936001')}],
  [{quantite:'1/2 cp'},{doseQuantity:forme(0.5,'comprimé','732936001')}],[{quantite:'un demi-comprimé'},{doseQuantity:forme(0.5,'comprimé','732936001')}],
  [{quantite:'un comprimé et demi'},{doseQuantity:forme(1.5,'comprimé','732936001')}],
  [{quantite:'1 ou 2 gélules'},{doseRange:{low:forme(1,'gélule','732937005'),high:forme(2,'gélule','732937005')}}],
  [{dose:'1 unité'},{doseQuantity:{value:1,unit:'unité'}}],[{quantite:'2 cuillères à café'},{doseQuantity:{value:2,unit:'cuillère à café'}}],
  // Dose de la journée ou rythme non compris : ce n'est pas une dose par prise.
  [{dose:'40 mg',rythme:'par jour'},undefined],[{dose:'3 g',rythme:'par jour en trois prises'},undefined],[{dose:'500 mg',rythme:'2-0-2'},undefined],
  [{quantite:'2 comprimés',rythme:'par jour'},undefined],[{quantite:'1 comprimé',rythme:'par jour'},{doseQuantity:forme(1,'comprimé','732936001')}],
  [{dose:'1 g/125 mg',rythme:'x 3 / jour'},undefined],[{dose:'400 mg',rythme:'2 le soir'},undefined],
  [{dose:'5 mUI'},undefined],[{dose:'une dose'},undefined],[{quantite:'deux trois comprimés'},undefined],
]){
  assert.deepEqual(lire(rx).dosage.doseAndRate?.[0],attendu,JSON.stringify(rx));
}
assert.equal(lire({dose:'3 g',rythme:'par jour en trois prises'}).dosage.timing.repeat.frequency,3);
assert.equal(lire({quantite:'1 comprimé',rythme:'par jour'}).dosage.timing.repeat.frequency,1);
assert.match(lire({dose:'40 mg',rythme:'par jour'}).texte[0],/nombre de prises non précisé/);

// 3. Conditions et maximum.
assert.equal(lire({condition:'si besoin'}).dosage.asNeededBoolean,true);
assert.deepEqual(lire({condition:'si besoin en cas de fièvre'}).dosage.asNeededCodeableConcept,
  {coding:[{system:'http://snomed.info/sct',code:'386661006',display:'Fever'}],text:'en cas de fièvre'});
assert.equal(lire({condition:'si douleurs'}).dosage.asNeededCodeableConcept.coding[0].code,'22253000');
assert.deepEqual(lire({condition:'si douleurs intenses'}).dosage.asNeededCodeableConcept,{text:'si douleurs intenses'});
assert.equal(lire({rythme:'à jeun le matin'}).dosage.additionalInstruction[0].coding[0].code,'717154004');
{
  const d=lire({dose:'1 g',rythme:'toutes les 6 heures, maximum 4 g par jour',condition:'si douleur'}).dosage;
  assert.deepEqual(d.maxDosePerPeriod,{numerator:ucum(4,'g'),denominator:ucum(1,'jour','d')});
  assert.deepEqual(d.timing.repeat,{frequency:1,period:6,periodUnit:'h'});
  // Deux règles de fréquence : la limite reste une consigne en texte.
  assert.equal(lire({rythme:'toutes les 6 heures maximum 4 fois par jour'}).dosage.additionalInstruction[0].text,'maximum 4 fois par jour');
}

// 4. Rien de dicté : rien d'ajouté.
assert.deepEqual(lire({}),{dosage:{timing:{}},lu:[],texte:[],absents:['dose','rythme','voie']});

// 5. Plusieurs médicaments dans une phrase, lus par le worker.
const PHRASE='Je prescris du paracétamol 500 mg, deux comprimés trois fois par jour si douleur pendant 5 jours, '+
  'de l’ibuprofène 400 mg matin et soir au cours des repas pendant 3 jours et de l’oméprazole 20 mg le matin à jeun pendant 2 semaines.';
const NOMS=['paracétamol','ibuprofène','oméprazole'];
const python=code=>JSON.parse(execFileSync('python',['-B','-X','utf8','-c',"import sys,json;sys.path.insert(0,'worker');"+code],
  {input:JSON.stringify([PHRASE,NOMS]),encoding:'utf8'}));
const VIDE={synthese:null,allergies:[],champs:{},a_relire:[],alertes:[],allergies_detail:[]};
const qwen=process.argv.includes('--qwen');
ctx.resultatTest=qwen?python('from structuration import structurer;print(json.dumps(structurer(json.load(sys.stdin)[0])))')
  :{...VIDE,prescriptions:python('from regles import rattacher;print(json.dumps(rattacher(*json.load(sys.stdin))[0]))')};
ctx.texteTest=PHRASE;
const hdr=process.argv.includes('--hdr');
ctx.hdr=hdr;
await vm.runInContext(`(async()=>{
  render=()=>{};touch=()=>{};stay=initialStay();
  transcript='Synthèse du séjour : Les suites opératoires ont été simples.\\n'+texteTest;
  proposerPassages=async()=>repartirPropositions(texteTest,resultatTest);proposerSuivi=async()=>{};
  await preparerLignes();
  if(hdr)reponseSDC=await peupler();
  for(const r of rows)r.done=true;
  bundle=makeBundle(hdr?await extraire():null);
})()`,ctx);
const rx=json('bundle').entry.map(e=>e.resource).filter(r=>r.resourceType==='MedicationRequest');
assert.equal(rx.length,3);
// Le statut définitif dépend de la décision du client : la lettre reste en brouillon.
assert.ok(rx.every(r=>r.status==='draft'&&r.intent==='order'&&r.authoredOn));
assert.deepEqual(rx.map(r=>r.medicationCodeableConcept.text),['paracétamol 500 mg','ibuprofène','oméprazole']);
const [para,ibu,ome]=rx.map(r=>r.dosageInstruction[0]);
assert.deepEqual(para.doseAndRate,[{doseQuantity:forme(2,'comprimé','732936001')}]);
assert.deepEqual(para.timing.repeat,{boundsDuration:ucum(5,'jours','d'),...jour(3)});
assert.equal(para.timing.code.text,'trois fois par jour'); // la quantité n'est pas répétée dans le rythme
assert.equal(para.asNeededCodeableConcept.coding[0].code,'22253000');
assert.deepEqual(ibu.doseAndRate,[{doseQuantity:ucum(400,'mg')}]);
assert.deepEqual(ibu.timing.repeat,{boundsDuration:ucum(3,'jours','d'),...jour(2,['CM','CV'])});
assert.ok(!('asNeededCodeableConcept' in ibu)&&!('route' in ibu));
assert.deepEqual(ome.timing.repeat,{boundsDuration:ucum(2,'semaines','wk'),...jour(1,['MORN'])});
assert.equal(ome.additionalInstruction[0].text,'à jeun');
assert.match(para.text,/Dose : 500 mg · Quantité par prise : deux comprimés · Rythme : trois fois par jour/);
// La correction du médecin remplace la valeur transmise.
const corrige=json(`(()=>{const i=rows.findIndex(r=>r.med);setVal(i,6,'1 comprimé',{setAttribute(){}});setVal(i,2,'matin et soir',{setAttribute(){}});
  return makeBundle().entry.map(e=>e.resource).find(r=>r.resourceType==='MedicationRequest').dosageInstruction[0]})()`);
assert.equal(corrige.doseAndRate[0].doseQuantity.value,1);
assert.deepEqual(corrige.timing.repeat.when,['MORN','EVE']);
console.log('Posologie : rythmes, quantités, conditions et trois médicaments dans une phrase validés'+(qwen?' avec Qwen.':'.'));

if(hdr){
  await vm.runInContext('(async()=>{try{await controlerHDR(bundle)}catch(e){}})()',ctx);
  const {controles}=json('controleHDR.rapport');
  for(const c of controles){
    console.log(c.type+' : '+c.erreurs+' erreur(s), '+c.avertissements+' avertissement(s)');
    for(const i of c.issues.filter(i=>i.severity!=='information'))console.log('  '+i.severity+' · '+(i.location?.[0]||'')+' · '+(i.diagnostics||'').slice(0,260));
  }
  assert.ok(controles.length===2&&controles.every(c=>!c.bloquant),'Contrôle HDR bloquant');
  if(process.argv.includes('--deposer')){
    const id=await vm.runInContext("(async()=>{enCours=async(_,action)=>action();valid=connecte=true;await deposer();return depot?.id})()",ctx);
    assert.ok(id,'Dépôt non confirmé');
    console.log('Lettre déposée puis relue à l’identique : Bundle/'+id);
  }
}

// Cas complexes : worker réel sans Qwen, relecture, puis document (sans dépôt).
const cas=[
 ["Alpha 1 comprimé le matin et 2 comprimés le soir par voie orale pendant 5 jours","Alpha"],
 ["Bravo 40 mg 1 cp par jour 2 mois puis 20 mg 1 cp par jour pendant 3 jours","Bravo"],
 ["Charlie 2 mg par voie intraveineuse jusqu'au 20/12/2026","Charlie"]
];
ctx.exemples=cas.map(([phrase,nom])=>JSON.parse(execFileSync('python',['-B','-X','utf8','-c',
 "import sys,json;sys.path.insert(0,'worker');from regles import rattacher;print(json.dumps(rattacher(*json.load(sys.stdin))))"],
 {input:JSON.stringify([phrase,[nom]]),encoding:'utf8'})));
for(const [,doutes] of ctx.exemples)assert.deepEqual(doutes,[]);
ctx.donnees={...VIDE, prescriptions:ctx.exemples.flatMap(([lignes])=>lignes)};
ctx.dict=cas.map(([x])=>x).join('. ');
ctx.verifier=assert;
await vm.runInContext('(async()=>{'+String.raw`
  stay=initialStay();
  transcript='Synthèse du séjour : Suites simples.\n'+dict;
  proposerPassages=async()=>repartirPropositions(dict,donnees);
  await preparerLignes();
  if(hdr)reponseSDC=await peupler();
  const rx=rows.filter(r=>r.med);
  verifier.ok(blockers(rx[2]).length);
  rx[2].value[9]='16/12/2026'; rx[2].value[4]='5 jours';
  for(const r of rx)verifier.deepEqual([...blockers(r)].join(''),'');
  for(const r of rows)r.done=true;
  bundle=makeBundle(hdr?await extraire():null);
  if(hdr)await controlerHDR(bundle);
`+'})()',ctx);
const [journee,paliers,dateFin]=json("bundle.entry.map(e=>e.resource).filter(r=>r.resourceType==='MedicationRequest').map(r=>r.dosageInstruction)");
assert.deepEqual(journee.map(x=>[x.sequence,x.doseAndRate[0].doseQuantity.value,x.timing.repeat.when[0]]),[[1,1,'MORN'],[1,2,'EVE']]);
assert.equal(journee[1].route.coding[0].code,'26643006');
assert.deepEqual(paliers.map(x=>[x.sequence,x.timing.repeat.boundsDuration.value]),[[1,2],[2,3]]);
assert.match(paliers[1].text,/20 mg/);
assert.deepEqual(dateFin[0].timing.repeat.boundsPeriod,{start:'2026-12-16',end:'2026-12-20'});
assert.equal(dateFin[0].route.coding[0].code,'47625008');
assert.ok(json("erreurRx(['A','','','','5 jours','','','','31/02/2026','10/02/2026'])"));
assert.ok(json("erreurRx(['A','','','','4 jours','','','','20/12/2026','16/12/2026'])"));
assert.throws(()=>vm.runInContext("repartirPropositions('autre texte',donnees)",ctx),/citation/);
console.log('Prises distinctes, voies, paliers, dates et contrôle des sources vérifiés.');
