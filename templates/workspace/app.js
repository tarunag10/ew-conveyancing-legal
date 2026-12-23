'use strict'
const token = location.hash.slice(1) || sessionStorage.getItem('session')
if (location.hash) {
  sessionStorage.setItem('session',token)
  history.replaceState(null,'','/')
}
const view=document.querySelector('#view'), msg=document.querySelector('#message')
let matter=null, library=null, epoch=0, current='Matters'
const el=(tag,label='')=>{const node=document.createElement(tag); node.textContent=label; return node}
const act=fn=>async event=>{
  event?.preventDefault()
  try {await fn()} catch(err){msg.textContent=err.message;msg.scrollIntoView()}
}
function button(label,fn,cls=''){
  const b=el('button',label);b.type='button';b.className=cls;b.onclick=act(fn);return b
}
function input(parent,label,type='text',options=[]){
  const wrap=el('label',label), node=el(['select','textarea'].includes(type)?type:'input')
  if(node.tagName==='INPUT')node.type=type
  for(const choice of options){const opt=el('option',choice);node.append(opt)}
  node.required=true
  wrap.append(node);parent.append(wrap);return node
}
function submit(form,label,fn){
  const b=el('button',label);b.className='primary';form.append(b)
  form.onsubmit=act(async()=>{b.disabled=true;try{await fn()}finally{b.disabled=false}})
}
async function api(path,body){
  const headers={Authorization:'Bearer '+token}
  if(body){
    headers['Content-Type']='application/json'
    headers['Idempotency-Key']=crypto.randomUUID()
    if(matter)headers['If-Match']='"'+matter.revision+'"'
  }
  const response=await fetch('/v1/'+path,{headers,method:body?'POST':'GET',body:body?JSON.stringify(body):undefined,cache:'no-store'})
  const result=await response.json()
  if(!response.ok)throw Error(({revision_conflict:'This file changed. Reopen it from Matters before applying your changes.',duplicate_reference:'That reference already exists.',unauthorised:'Reopen the private session URL.',invalid_input:'Check the entered values and source references.'})[result.code]||result.code)
  return result
}
const path=()=> 'matters/'+matter.reference
const pages={Matters:matters,Clients:()=>facts('Clients'),Property:()=>facts('Property'),Evidence:evidence,Title:title,Review:review,Drafting:drafting}
function nav(){
  const n=document.querySelector('nav');n.replaceChildren()
  for(const name in pages){
    const b=button(name,()=>show(name));b.disabled=!matter&&name!=='Matters'
    if(name===current)b.setAttribute('aria-current','page')
    n.append(b)
  }
  document.querySelector('#context').textContent=matter?[matter.reference,matter.role,matter.jurisdiction,matter.revision.slice(0,8)].join(' · '):'No matter selected'
}
async function show(name){
  current=name;const seq=++epoch;nav();msg.textContent='';view.replaceChildren()
  const panel=el('div');view.append(panel);await pages[name](panel,seq)
  if(epoch===seq)document.querySelector('main').focus()
}
function columns(root,left,right){
  const pair=el('div'),a=el('section'),b=el('section');pair.className='columns'
  a.append(el('h1',left));b.append(el('h2',right));pair.append(a,b);root.append(pair);return [a,b]
}
async function openFile(ref,screen='Evidence'){
  const seq=++epoch, loaded=await api('matters/'+ref)
  if(seq===epoch){matter=loaded;await show(screen)}
}
async function save(route,body){
  const seq=epoch,ref=matter.reference,screen=current
  await api(path()+'/'+route,body)
  if(seq===epoch)await openFile(ref,screen)
}
async function matters(root){
  const [a,b]=columns(root,'Matters','New matter')
  const query=input(a,'Find a matter','search'),list=el('div');a.append(list)
  const form=el('form');b.append(form)
  const ref=input(form,'Reference · 3–60 letters, digits, _ or -'),land=input(form,'Jurisdiction','select',['England','Wales'])
  const profiles={'Freehold purchase':['registered-freehold-purchase','buyer'],'Freehold sale':['registered-freehold-sale','seller'],'Leasehold purchase':['leasehold-purchase','buyer'],'Leasehold sale':['leasehold-sale','seller'],'Commercial acquisition':['commercial-acquisition','buyer'],'Commercial lease':['commercial-lease','buyer'],'Remortgage':['remortgage','lender']}
  const kind=input(form,'Workflow','select',Object.keys(profiles))
  submit(form,'Create matter',async()=>{
    const [profile,role]=profiles[kind.value],reference=ref.value.toUpperCase().trim()
    await api('matters',{reference,jurisdiction:land.value,profile,role});await openFile(reference)
  })
  b.append(el('p','Use fictional records only. Files stay in this workspace on your computer.'))
  const rows=await api('matters')
  query.oninput=()=>{
    list.replaceChildren()
    for(const row of rows.filter(x=>x.reference.includes(query.value.toUpperCase()))){
      const btn=button(row.reference,()=>openFile(row.reference),'item')
      btn.append(el('small',[row.jurisdiction,row.role,row.documents+' documents'].join(' · ')));list.append(btn)
    }
    if(!list.children.length)list.append(el('p',rows.length?'No matches.':'No matters yet. Create your first file.'))
  };query.oninput()
}
function evidence(root){
  const [a,b]=columns(root,'Evidence','Add a text source')
  for(const d of matter.sources)a.append(el('article',d.document_id+' · '+d.document_type+' · revision '+d.revision+' · '+(d.superseded_by?'Replaced by '+d.superseded_by:d.review_state)))
  if(!matter.sources.length)a.append(el('p','Add a fictional source to start recording observations.'))
  const f=el('form');b.append(f)
  const id=input(f,'New source ID'),kind=input(f,'Type','select',['official_register','deed','title_plan','contract','lender_offer','instructions','other'])
  const replaces=input(f,'Replaces','select',['None',...sources()]),file=input(f,'UTF-8 text file','file')
  file.accept='.txt';file.required=false
  const content=input(f,'Text for review','textarea');content.rows=6
  file.onchange=act(async()=>{if(file.files.length)content.value=await file.files[0].text()})
  submit(f,'Save source',()=>save('documents',{id:id.value,kind:kind.value,text:content.value,supersedes:replaces.value==='None'?null:replaces.value}))
}
const sources=()=>matter.sources.filter(d=>!d.superseded_by).map(d=>d.document_id)
function facts(name){
  const [a,b]=columns(view.lastChild,name,'Record observation')
  const fields=name==='Clients'?['client_reference','authority','representation','conflict']:['title_number','property_address','parent_title','operative_land','plan_extent']
  for(const key of fields)for(const row of matter.observations[key]||[])a.append(el('article',key+' · '+row.value+' · '+row.document_id+' · '+row.locator+(row.superseded_by?' · superseded':'')))
  if(!a.querySelector('article'))a.append(el('p','No observations recorded.'))
  if(!sources().length)return b.append(el('p','Add evidence first.'))
  const f=el('form');b.append(f)
  const field=input(f,'Field','select',fields),value=input(f,'Observed value'),doc=input(f,'Source','select',sources()),loc=input(f,'Page or entry')
  submit(f,'Record observation',()=>save('observations',{field:field.value,value:value.value,document_id:doc.value,locator:loc.value}))
}
function title(root){
  const [a,b]=columns(root,'Title evidence','Trace a referenced deed')
  for(const row of matter.events)a.append(el('article',row.date+' · '+row.note+' · '+row.required_id))
  if(!matter.events.length)a.append(el('p','No referenced deeds recorded.'))
  if(!sources().length)return b.append(el('p','Add evidence first.'))
  const f=el('form');b.append(f)
  const doc=input(f,'Referring source','select',sources()),loc=input(f,'Entry'),id=input(f,'Required deed ID'),day=input(f,'Observation date','date')
  submit(f,'Record deed reference',()=>save('deeds',{document_id:doc.value,locator:loc.value,required_id:id.value,date:day.value}))
}
function review(root){
  root.append(el('h1','Transaction review'))
  const form=el('form'),out=el('div'),day=input(form,'Diary date','date')
  root.append(form,out)
  submit(form,'Run review',async()=>{
    const as_of=day.value,reference=matter.reference,report=await api(path()+'/review',{as_of})
    out.replaceChildren(el('h2',report.issue_count+' findings'))
    out.append(button('Download private HTML',async()=>{
      const result=await api(path()+'/export',{as_of}),link=el('a')
      link.href=URL.createObjectURL(new Blob([result.html],{type:'text/html'}));link.download=reference+'-review.html';link.click();setTimeout(()=>URL.revokeObjectURL(link.href),5000)
    }))
    for(const stage of report.stages){
      const d=el('details');d.append(el('summary',stage.title+' · '+stage.status))
      for(const issue of report.issues.filter(x=>stage.issue_ids.includes(x.id)))d.append(el('p',issue.title+' · '+issue.suggested_action))
      out.append(d)
    }
    out.append(el('pre',JSON.stringify(await api(path()+'/audit'),null,2)))
  })
}
async function drafting(root){
  const [a,b]=columns(root,'Precedent library','Choose a precedent')
  const q=input(a,'Search by ID or keyword','search'),list=el('div');list.className='list';a.append(list)
  library=library||await api('precedents')
  function select(row,btn){
    list.querySelector('[aria-current]')?.removeAttribute('aria-current');btn.setAttribute('aria-current','true')
    b.replaceChildren(el('h2',row.title),el('p',row.check),el('p',row.text))
    if(row.exclusion)b.append(el('strong',row.exclusion))
    if(!sources().length)return b.append(el('p','Add a current source in Evidence to begin.'))
    const form=el('form'),reviewer=input(form,'Reviewer reference'),controls={},output=el('pre')
    output.setAttribute('role','status')
    for(const name of row.inputs){
      const group=el('fieldset');group.append(el('legend',name.replaceAll('_',' ')));form.append(group)
      controls[name]=[input(group,'Reviewed text'),input(group,'Source','select',sources()),input(group,'Page or entry'),input(group,'Quality','select',['primary','corroborated'])]
    }
    const verified=input(form,'I checked each value against its cited source','checkbox')
    submit(form,'Review draft',async()=>{
      const answers={}
      for(const [key,[value,doc,loc,quality]] of Object.entries(controls)){
        const d=matter.sources.find(x=>x.document_id===doc.value)
        answers[key]={value:value.value,type:'text',locator:loc.value,quality:quality.value,recorded_by:reviewer.value,verification:verified.checked?'reviewed':'pending',document_id:doc.value,sha256:d.sha256,revision:d.revision}
      }
      const report=await api(path()+'/render',{code:row.id,answers})
      output.textContent=report.body||JSON.stringify(report.missing,null,2)
    })
    form.oninput=()=>{output.textContent='';verified.checked=false}
    verified.oninput=e=>e.stopPropagation()
    b.append(form,output)
  }
  q.oninput=()=>{
    list.replaceChildren()
    for(const row of Object.values(library).filter(r=>(!r.jurisdiction||r.jurisdiction===matter.jurisdiction)&&(r.id+' '+r.title+' '+r.family).toLowerCase().includes(q.value.toLowerCase()))){
      const btn=button(row.title,()=>select(row,btn),'item');btn.append(el('small',row.id+' · '+row.kind.replaceAll('_',' ')));list.append(btn)
    }
    if(!list.children.length)list.append(el('p','No matches.'))
  };q.oninput()
}
act(()=>show('Matters'))()
