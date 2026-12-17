// Examens en attente, soins, consultations, côté et dates : de la phrase dictée aux ressources FHIR.
//   node tests/test_suivi_fhir.mjs          sans réseau ni Qwen
//   node tests/test_suivi_fhir.mjs --hdr    puis contrôle HDR 1.0.0 sur HAPI (FHIR_BASE pour un autre serveur)
//   ajouter --deposer pour déposer la lettre fictive et la relire
import {readFileSync} from 'node:fs';
import {execFileSync} from 'node:child_process';
import vm from 'node:vm';
import assert from 'node:assert/strict';

const base=process.env.FHIR_BASE||'http://localhost:8090/fhir';
const script=readFileSync('web/Maquette_Fyrstain_V6.html','utf8').split('<script>')[1]
  .split("$('#reset').onclick=")[0].replace("const baseFHIR = 'http://localhost:8090/fhir'","const baseFHIR = '"+base+"'");
const python="import sys,json;sys.path.insert(0,'worker');from suivi import lire_suivi;print(json.dumps(lire_suivi(json.loads(sys.stdin.read()))))";
// Les règles Python du worker sont appelées directement, même si Flask n'est pas lancé.
const fetchTest=async(url,options)=>String(url).endsWith(':8001/suivi')
  ?new Response(execFileSync('python',['-B','-X','utf8','-c',python],{input:options.body.get('rubriques'),encoding:'utf8'}))
  :fetch(url,options);

async function preparer(lignes,sejour={}){
  const ctx=vm.createContext({document:{querySelector:()=>({replaceChildren(){},focus(){}})},crypto,structuredClone,
    AbortSignal,URLSearchParams,fetch:fetchTest,location:{protocol:'http:',hostname:'127.0.0.1'}});
  vm.runInContext(script,ctx);
  ctx.texteTest=lignes.join('\n');
  ctx.sejourTest={start:'2026-11-24',end:'2026-11-24',written:'2026-11-24',...sejour};
  await vm.runInContext('(async()=>{render=()=>{};touch=()=>{};stay={...initialStay(),...sejourTest};transcript=texteTest;await preparerLignes()})()',ctx);
  const lire=code=>vm.runInContext(code,ctx);
  return {lire,
    suivi:()=>JSON.parse(lire('JSON.stringify(rows.filter(r=>r.suivi).map(r=>({type:r.suivi,v:r.value,doute:dateDoute(r)})))')),
    ressources:()=>JSON.parse(lire('JSON.stringify(bundle=makeBundle())')).entry.map(e=>e.resource)};
}
const type=(ressources,nom)=>ressources.filter(r=>r.resourceType===nom);
const section=(c,code)=>c.section.filter(s=>s.code.coding[0].code===code);

const EXEMPLE=['Motif : Cancer du sein gauche.',
  'Synthèse du séjour : Les suites opératoires ont été simples.',
  'Actes et examens : Une tumorectomie du sein gauche a été réalisée ce matin. Le résultat anatomopathologique est en attente.',
  'Planification des soins : Une infirmière refera le pansement à domicile dans deux jours. Une consultation de sénologie est prévue dans dix jours.'];
const codes=`for(const [nom,code,display] of [['Motif','254837009','Malignant neoplasm of breast'],['Actes et examens','735085002','Lumpectomy of left breast']])
  rows.find(r=>r.name===nom).coding={system:'http://snomed.info/sct',code,display,version:'http://snomed.info/sct/900000000000207008/version/20260701'};`;

{ // 1. Les trois exemples de la demande.
  const cas=await preparer(EXEMPLE);
  assert.equal(cas.lire("rows.find(r=>r.name==='Actes et examens').value"),'Une tumorectomie du sein gauche a été réalisée ce matin.');
  assert.equal(cas.lire("rows.some(r=>r.name==='Planification des soins')"),false);
  assert.equal(cas.lire("alertesWorker.length"),0);
  const [examen,soin,consultation]=cas.suivi();
  assert.deepEqual([examen.v[1],examen.v[3],examen.v[5]],['Examen anatomopathologique','Résultat en attente','']);
  assert.deepEqual([soin.v[1],soin.v[2],soin.v[4],soin.v[5],soin.v[8]],['Pansement','infirmière','dans deux jours','2026-11-26','Domicile']);
  assert.deepEqual([consultation.v[2],consultation.v[3],consultation.v[5]],['sénologie','Prévue','2026-12-04']);
  cas.lire(codes);
  const r=cas.ressources();
  const [acte]=type(r,'Procedure'),[diagnostic]=type(r,'Condition'),[attendu]=type(r,'DiagnosticReport');
  assert.ok(!/attente/.test(acte.code.text));
  assert.equal(acte.performedDateTime,'2026-11-24');
  assert.equal(acte.bodySite[0].coding[0].code,'80248007');
  assert.equal(diagnostic.bodySite[0].coding[0].code,'80248007');
  assert.equal(attendu.status,'registered');
  const [pansement,senologie]=type(r,'ServiceRequest');
  assert.equal(pansement.intent,'plan');
  assert.equal(pansement.occurrenceDateTime,'2026-11-26');
  assert.equal(pansement.performerType.coding[0].code,'106292003');
  assert.equal(pansement.locationCode[0].coding[0].code,'PTRES');
  assert.equal(senologie.performerType.text,'sénologie');
  assert.equal(type(r,'Appointment').length,0);
  // HDR : CarePlan dans la planification, DiagnosticReport dans les résultats.
  const c=r[0],plan=section(c,'18776-5');
  assert.equal(plan.length,1);
  assert.equal(type(r,'CarePlan')[0].activity.length,2);
  assert.ok(plan[0].entry[0].reference.endsWith(type(r,'CarePlan')[0].id));
  assert.ok(section(c,'30954-2')[0].entry[0].reference.endsWith(attendu.id));
  assert.ok(r.every(x=>x.text?.div));
}
{ // 2. Conseil, prévision et rendez-vous confirmé.
  const cas=await preparer(['Planification des soins : Je recommande une consultation d’oncogénétique. Elle a rendez-vous avec le Dr Noé Petit le 8 janvier à 14h30. La consultation d’anesthésie est annulée.']);
  const lignes=cas.suivi();
  assert.deepEqual(lignes.map(x=>x.v[3]),['Recommandée','Rendez-vous confirmé']);
  assert.equal(lignes[1].v[5],'2027-01-08');
  assert.match(cas.lire("rows.find(r=>r.name==='Planification des soins').value"),/annulée/);
  // Heure de fin inconnue : elle n'est pas inventée, donc pas d'Appointment.
  let r=cas.ressources();
  assert.equal(type(r,'Appointment').length,0);
  assert.equal(type(r,'ServiceRequest')[0].intent,'proposal');
  assert.match(type(r,'ServiceRequest')[1].occurrenceDateTime,/^2027-01-08T14:30:00[+-]\d\d:\d\d$/);
  cas.lire("rows.filter(r=>r.suivi)[1].value[FIN]='14:00'");
  assert.ok(cas.lire("blockers(rows.filter(r=>r.suivi)[1]).includes('Heures du rendez-vous')"));
  cas.lire("rows.filter(r=>r.suivi)[1].value[FIN]='15:00'");
  r=cas.ressources();
  const [rdv]=type(r,'Appointment');
  assert.equal(rdv.status,'booked');
  assert.ok(rdv.start<rdv.end);
  assert.ok(type(r,'CarePlan')[0].activity.some(a=>a.reference.reference.endsWith(rdv.id)));
}
{ // 3. Rédaction et sortie à deux dates : le délai est ambigu, le médecin choisit.
  const cas=await preparer(EXEMPLE,{start:'2026-11-20',end:'2026-11-24',written:'2026-11-23'});
  const consultation="rows.find(r=>r.suivi==='consultation')",i="rows.findIndex(r=>r.suivi==='consultation')";
  assert.equal(cas.lire(consultation+'.value[DATE]'),'');
  assert.ok(cas.lire('blockers('+consultation+").some(b=>b.startsWith('Date à confirmer'))"));
  assert.match(cas.lire('champsSuivi('+consultation+','+i+')'),/03\/12\/2026 · depuis la rédaction.*04\/12\/2026 · depuis la sortie/s);
  cas.lire('choisirDate('+i+",'2026-12-04')");
  assert.equal(cas.lire('blockers('+consultation+').length'),0);
  // « ce matin » désigne toujours le jour de la dictée.
  assert.equal(cas.lire('dateIntervention()'),'2026-11-23');
  const r=cas.ressources();
  assert.equal(type(r,'Encounter')[0].class.code,'IMP');
  assert.equal(r[0].date,'2026-11-23');
  assert.notEqual(JSON.parse(cas.lire('JSON.stringify(bundle)')).timestamp.slice(0,10),'2026-11-23');
}
{ // 4. Une date corrigée par le médecin survit au changement du séjour ; les autres sont recalculées.
  const cas=await preparer(EXEMPLE);
  cas.lire("setVal(rows.findIndex(r=>r.suivi==='soin'),DATE,'2026-11-27');updateStay=null;stay.end=stay.written='2026-11-25';recalculerDates()");
  assert.deepEqual(cas.suivi().map(x=>x.v[5]),['','2026-11-27','2026-12-05']);
  assert.equal(cas.lire("evalRow({...rows.find(r=>r.suivi==='soin'),done:true})"),'Corrigé');
  const trace=type(cas.ressources(),'QuestionnaireResponse')[0];
  assert.ok(JSON.stringify(trace).includes('2026-11-26')&&JSON.stringify(trace).includes('2026-11-27'));
}
{ // 5. Côtés : contradiction signalée, jamais corrigée seule.
  const cas=await preparer(['Motif : Cancer du sein gauche.','Actes et examens : Tumorectomie du sein droit.']);
  const acte="rows.find(r=>r.name==='Actes et examens')",i="rows.findIndex(r=>r.name==='Actes et examens')";
  assert.deepEqual(JSON.parse(cas.lire('JSON.stringify(blockers('+acte+'))')),['Diagnostic : gauche, intervention : droite']);
  cas.lire('confirmerCotes('+i+')');
  assert.equal(cas.lire('blockers('+acte+').length'),0);
  cas.lire('changerCote('+i+",'gauche')");
  assert.equal(cas.lire('blockers('+acte+')[0]'),'Côté différent du texte');
  // Sans mention du côté, rien n'est déduit.
  const muet=await preparer(['Actes et examens : Tumorectomie.']);
  assert.equal(muet.lire(acte+'.cote'),'');
}
{ // 6. Calcul des dates.
  const cas=await preparer(['Synthèse du séjour : Suites simples.']);
  const d=(jour,n,u)=>cas.lire(`ajouterDelai('${jour}',${n},'${u}')`);
  assert.equal(d('2026-12-31',1,'jours'),'2027-01-01');
  assert.equal(d('2027-01-31',1,'mois'),'2027-02-28');
  assert.equal(d('2026-03-28',2,'jours'),'2026-03-30');
  assert.equal(cas.lire('issues().length'),0);
  assert.ok(cas.lire("stay.written='2999-01-01';issues().length")>0);
}
console.log('Suivi, côté et dates : 6 scénarios validés.');

if(process.argv.includes('--hdr')){
  const cas=await preparer([...EXEMPLE,'Planification des soins : Rendez-vous confirmé avec le Dr Noé Petit le 08/01/2027 à 14h30. Une mammographie est prévue dans six mois. Pansements tous les 2 jours par IDE pendant 10 jours. Consultation d’oncologie d’ici 3 semaines.']);
  cas.lire(codes+"rows.find(r=>r.value[STATUT]==='Rendez-vous confirmé').value[FIN]='15:00';");
  const presents=new Set(cas.ressources().map(r=>r.resourceType));
  for(const t of ['DiagnosticReport','ServiceRequest','Appointment','CarePlan','Procedure','Condition'])assert.ok(presents.has(t),t);
  await cas.lire('(async()=>{try{await controlerHDR(bundle)}catch(e){}})()');
  const {controles}=JSON.parse(cas.lire('JSON.stringify(controleHDR.rapport)'));
  for(const c of controles){
    console.log(c.type+' : '+c.erreurs+' erreur(s), '+c.avertissements+' avertissement(s)');
    for(const i of c.issues.filter(i=>i.severity!=='information'))console.log('  '+i.severity+' · '+(i.location?.[0]||'')+' · '+(i.diagnostics||'').slice(0,260));
  }
  assert.ok(controles.length===2&&controles.every(c=>!c.bloquant),'Contrôle HDR bloquant');
  if(process.argv.includes('--deposer')){
    const id=await cas.lire("(async()=>{enCours=async(_,action)=>action();valid=connecte=true;await deposer();return depot?.id})()");
    assert.ok(id,'Dépôt non confirmé');
    console.log('Lettre déposée puis relue à l’identique : Bundle/'+id);
  }
}
