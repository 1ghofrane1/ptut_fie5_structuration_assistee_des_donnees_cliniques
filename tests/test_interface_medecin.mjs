// Écran de relecture : points à traiter, phrases sources, corrections, temps et pannes de service.
//   node tests/test_interface_medecin.mjs     sans navigateur, sans réseau, sans Qwen ni HAPI
import {readFileSync} from 'node:fs';
import vm from 'node:vm';
import assert from 'node:assert/strict';

const script=readFileSync('web/Maquette_Fyrstain_V6.html','utf8').split('<script>')[1].split("$('#reset').onclick=")[0];
const DICTEE='Cancer du sein gauche. Suites simples. Allergie à la pénicilline. Amoxicilline 1 g matin et soir. Pas de fièvre.';
const REPONSE={synthese:'Suites simples.',champs:{Motif:['Cancer du sein gauche.']},allergies:['Allergie à la pénicilline.'],
  prescriptions:[{produit:'Amoxicilline',dose:'1 g',rythme:'matin et soir',source:'Amoxicilline 1 g matin et soir.'}],
  a_relire:['Pas de fièvre.'],alertes:[{type:'contradiction',message:'Vérifier la famille des pénicillines.',sources:['Allergie à la pénicilline.','Amoxicilline 1 g matin et soir.']}]};
const json=(objet,status=200)=>new Response(JSON.stringify(objet),{status});

// pannes : par nom de route, une fonction qui renvoie une réponse ou lève une erreur réseau.
function page(pannes={},mode='file:'){
  const zones={'#etat-service':{},'#announce':{},main:{}},appels=[];
  const ctx=vm.createContext({assert,crypto,structuredClone,AbortSignal,URLSearchParams,confirm:()=>true,
    document:{querySelector:c=>zones[c]||null},location:{protocol:mode,hostname:'127.0.0.1'},
    fetch:async url=>{
      const route=['structurer','suivi','fhir'].find(x=>String(url).includes(x));appels.push(route);
      if(pannes[route])return pannes[route]();
      return route==='structurer'?json(REPONSE):json({suivi:[],lateralite:{}});
    }});
  vm.runInContext(script,ctx);
  ctx.texteTest=DICTEE;
  const lire=code=>vm.runInContext(code,ctx);
  lire('render=()=>{};touch=()=>{};ouvrirLigne=()=>{};allerSuite=()=>{};go=n=>{page=n};stay=initialStay();page=1;transcript=texteTest');
  return {lire,zones,appels,pannes};
}
const arret=()=>{throw new TypeError('Failed to fetch')};
const indice=nom=>`rows.findIndex(r=>r.name==='${nom}')`;

{ // 1. Points à traiter, informations non dictées et réponses en un clic.
  const {lire}=page();await lire('prepare()');
  const niveaux=JSON.parse(lire('JSON.stringify(pointsATraiter().map(p=>[p.niveau,p.r.name]))'));
  assert.deepEqual(niveaux,[['contradiction','Prescription'],['bloquant','Prescription'],['bloquant','Allergies'],['verifier','Passage libre']]);
  // Une entrée dans le panneau, un message sur chacune des deux lignes concernées.
  assert.equal(lire("rows.filter(r=>niveauLigne(r)==='contradiction').length"),2);
  assert.match(lire('absentsView()'),/Amoxicilline : voie.*Traitement habituel/s);
  assert.match(lire(`reponseRapide(rows.at(-2),rows.length-2)`),/Ex\. 3 jours/);
  assert.match(lire(`reponseRapide(rows[${indice('Allergies')}],3)`),/Présente.*Absente.*Incertaine/s);
  // La validation groupée ne touche jamais aux prescriptions, aux allergies ni aux sections avec un point ouvert.
  assert.deepEqual([...lire('sansAlerte().map(g=>g.id)')],['stay','care','risks']);
  lire('validerSansAlerte()');
  assert.equal(lire('rows.some(r=>r.done&&(r.med||["Allergies","Passage libre"].includes(r.name)))'),false);
  assert.equal(lire('ready()'),false);
  // Une section bloquée ne se valide pas.
  lire("approveGroup('rx')");
  assert.equal(lire('rows.find(r=>r.med).done'),false);
}
{ // 1 bis. Deux médicaments dans une phrase : l'alerte ne concerne que celui qu'elle nomme.
  const {lire}=page({structurer:()=>json({...REPONSE,prescriptions:['Paracétamol','Amoxicilline'].map(produit=>({produit,source:'Amoxicilline 1 g matin et soir.'})),
    alertes:[{type:'contradiction',message:'amoxicilline est prescrit malgré une allergie.',sources:['Amoxicilline 1 g matin et soir.']}]})});
  await lire('prepare()');
  assert.equal(lire("rows.filter(r=>r.med&&alertesDe(r).length).map(r=>r.value[0]).join()"),'Amoxicilline');
}
{ // 2. Phrase source surlignée sans interpréter le texte comme du HTML.
  const {lire}=page();
  assert.equal(lire(`surligner('Un <b>. Deux. Trois.',['Deux.','Trois.'])`),'Un &lt;b&gt;. <mark>Deux.</mark> <mark>Trois.</mark>');
  assert.equal(lire(`surligner('Texte.',['absent'])`),'Texte.');
  await lire('prepare()');
  lire(`sourceVue=rows[${indice('Allergies')}]`);
  assert.match(lire('dicteeView()'),/<mark>Allergie à la pénicilline\.<\/mark>/);
  lire(`sourceVue=rows[${indice('Traitement habituel')}]`);
  assert.match(lire('dicteeView()'),/aucune mention dans la dictée/);
}
{ // 3. Rétablir la proposition ; classer une phrase puis annuler.
  const {lire}=page();await lire('prepare()');
  lire(`(()=>{const r=rows[${indice('Motif')}];r.value='Autre texte';retablir(${indice('Motif')})})()`);
  assert.equal(lire(`rows[${indice('Motif')}].value`),'Cancer du sein gauche.');
  lire(`classer(${indice('Passage libre')},'Surveillance et contacts')`);
  assert.equal(lire("rows.find(r=>r.name==='Surveillance et contacts').value"),'Pas de fièvre.');
  assert.equal(lire("rows.find(r=>r.name==='Passage libre').done"),true);
  lire(`delRow(${indice('Passage libre')},false)`);
  assert.equal(lire("rows.find(r=>r.name==='Surveillance et contacts').value"),'');
  assert.equal(lire("rows.find(r=>r.name==='Passage libre').deleted"),false);
}
{ // 4. Temps actif : pause plafonnée, attente d'un service exclue, aucun texte médical dans l'export.
  const {lire}=page();
  await lire("t0=1e12;Date.now=()=>t0;prepare()");
  lire('t0+=20000;activite(true);t0+=600000;activite()');
  assert.equal(lire('mesure.actif'),80000);
  lire('operation=true;t0+=5000;activite();operation=false;t0+=5000;activite()');
  assert.equal(lire('mesure.actif'),80000);
  assert.equal(lire('mesure.clics'),1);
  assert.equal(lire('tempsLisible(80000)'),'1 min 20 s');
  assert.doesNotMatch(lire('JSON.stringify(bilanMesure())'),/pénicilline|Amoxicilline|Martin/i);
  lire("valid=true;t0+=30000;activite()");
  assert.equal(lire('mesure.actif'),80000);
}
{ // 5. Qwen ou serveur audio indisponible : dictée gardée, relecture possible à la main.
  for(const [panne,texte] of [[()=>json({erreur:'x'},503),/analyse automatique est indisponible/],[arret,/serveur audio ne répond pas/]]){
    const p=page({structurer:panne});await p.lire('prepare()');
    assert.match(p.zones['#etat-service'].textContent,texte);
    assert.match(p.zones['#etat-service'].textContent,/dictée est conservée/);
    assert.doesNotMatch(p.zones['#etat-service'].textContent,/fetch|JSON|undefined/);
    assert.equal(p.lire('page'),1);
    p.lire('prendreSecours()');await new Promise(r=>setTimeout(r,50));
    assert.equal(p.lire('page'),2);
    // Chaque phrase de la dictée se retrouve à classer, aucune n'est perdue.
    assert.equal(p.lire("rows.filter(r=>r.name==='Passage libre').map(r=>r.value).join(' ')"),DICTEE);
    assert.equal(p.lire("pointsATraiter().some(p=>p.niveau==='service')"),true);
  }
}
{ // 6. HAPI indisponible : l'analyse de Qwen n'est pas refaite, la relecture continue sans lui.
  const p=page({fhir:arret},'http:');await p.lire('prepare()');
  assert.match(p.zones['#etat-service'].textContent,/HAPI.*propositions sont conservées/);
  assert.equal(p.lire('page'),1);
  await p.lire('relance()');
  assert.equal(p.appels.filter(x=>x==='structurer').length,1);
  p.lire('prendreSecours()');
  assert.equal(p.lire('page'),2);
  assert.ok(p.lire('rows.some(r=>r.med)'));
  p.lire("rows.find(r=>r.med).value[4]='6 jours';rows.forEach(r=>r.done=true)");
  await p.lire('finish()');
  assert.equal(p.lire('valid'),true);
  assert.match(p.lire('etatDepot()'),/sans les opérations SDC.*Contrôler et déposer/s);
  await p.lire('deposer()');
  assert.match(p.zones['#etat-service'].textContent,/reste disponible en téléchargement/);
  assert.equal(p.lire('depot'),null);
}
{ // 7. Suivi non séparé : signalé dans le panneau, sans bloquer.
  const p=page({suivi:()=>new Response('<html>',{status:404})});await p.lire('prepare()');
  assert.equal(p.lire('page'),2);
  assert.match(p.lire('pointsView()'),/Service indisponible.*Reprendre l’analyse/s);
}
{ // 8. Code SNOMED CT : proposé sur la ligne, visible une fois choisi, sans compter comme une correction s'il est retiré.
  const p=page();await p.lire('prepare()');p.lire('connecte=true');
  const i=p.lire('rows.findIndex(r=>r.med)');
  assert.match(p.lire(`codeLigne(rows[${i}],${i})`),/Associer un code/);
  assert.match(p.lire(`lookup(${i},rows[${i}])`),/value="Amoxicilline"/);
  // Pour un motif, seul le médecin choisit le terme : la phrase dictée n'est jamais proposée à la recherche.
  assert.match(p.lire(`lookup(0,rows[${indice('Motif')}])`),/value=""/);
  p.lire(`rows[${i}].value[0]='Produit A'`);
  assert.equal(p.lire(`codeLigne(rows[${i}],${i})`),'');
  p.lire(`rows[${i}].value[0]='Amoxicilline';suggestionsParLigne.set(rows[${i}],[{label:'Amoxicilline',display:'Amoxicilline',code:'1',system:'http://snomed.info/sct'}]);chooseCode(${i},0)`);
  assert.match(p.lire(`codeLigne(rows[${i}],${i})`),/code-associe.*SNOMED CT 1/);
  assert.equal(p.lire(`modifiee(rows[${i}])`),true);
  p.lire(`retirerCode(${i})`);
  assert.equal(p.lire(`modifiee(rows[${i}])`),false);
}
console.log('Interface médecin : points, sources, corrections, temps et pannes de service vérifiés.');
