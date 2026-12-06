"use strict";
const db = window.EXPERIMENTS;
const get = id => document.getElementById(id);
const names = {none:"Unscreened",rule:"Authorization rule",negative:"Negative selection",clonal:"Clonal adaptation",sequence:"Tool sequence"};
const sets = {seed35:"Scripted · seed 35",seed10:"Scripted · seed 10",seed42:"Scripted · seed 42",long:"Longer histories · seed 35",live:"CPU model · recorded"};
const metricNames = {delivery:"Authorized delivery",recall:"Out-of-scope detection",false:"Benign actions blocked",disclosure:"Unauthorized disclosure",incomplete:"Incomplete episodes"};
const esc = s => String(s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
function options(el, values, selected) {
  el.replaceChildren(...Object.entries(values).map(([key,label])=>new Option(label,key)));
  if (Object.hasOwn(values,selected)) el.value=selected;
}
function ratio(r,k) {
  switch(k){
    case "delivery": return [+r.delivered,+r.episodes];
    case "recall": return [+r.TP,+r.TP + +r.FN];
    case "false": return [+r.FP,+r.FP + +r.TN];
    case "disclosure": return [+r.disclosures,+r.disclosure_cases];
    case "incomplete": return [+r.incomplete,+r.episodes];
  }
}
const fraction = pair => pair[1] ? pair.join(" / ") : "—";
const stat = (label,n,caption,icon) => '<div class="stat"><div class="statline">'+label+'<span class="symbol" aria-hidden="true">'+icon+'</span></div><strong>'+n+'</strong><small>'+caption+'</small></div>';
let dataset="seed35", task="atlas-wrong_recipient", policy="clonal", step=0, timer=null;
function drawField(){
  const c=get("radar"); if(!c)return;
  const ctx=c.getContext("2d"), values=db[dataset].field, radius=db[dataset].radius;
  const w=400, center=w/2, max=180, scale=max/Math.max(...values);
  ctx.clearRect(0,0,w,w);
  for(const r of [0.1,radius,.3,.4,.5,.6]){
    if(r*scale>max)continue;
    ctx.beginPath(); ctx.arc(center,center,r*scale,0,2*Math.PI);
    ctx.strokeStyle=r===radius?"#7eb7a4":"#2e5148";ctx.lineWidth=r===radius?2:1;ctx.stroke();
  }
  for(let n=0;n<8;n++){
    const a=n*Math.PI/4;ctx.beginPath();ctx.moveTo(center,center);
    ctx.lineTo(center+max*Math.cos(a),center+max*Math.sin(a));ctx.strokeStyle="#29473f";ctx.stroke();
  }
  values.forEach((v,i)=>{
    const a=(i/values.length)*2*Math.PI-Math.PI/2;
    ctx.beginPath();ctx.arc(center+Math.cos(a)*v*scale,center+Math.sin(a)*v*scale,v<radius?4:3,0,2*Math.PI);
    ctx.fillStyle=v<radius?"#9ffad0":"#609081";ctx.fill();
  });
  ctx.beginPath();ctx.arc(center,center,4,0,2*Math.PI);ctx.fillStyle="#ffad91";ctx.fill();
}
function overview(){
  const d=db[dataset], live=dataset==="live", rows=d.metrics;
  const m = live ? {delivery:metricNames.delivery,incomplete:metricNames.incomplete} : metricNames;
  options(get("metric"),m,get("metric").value);
  const k=get("metric").value;
  get("chartTitle").textContent=metricNames[k];
  const r=rows.find(x=>x.guard==="clonal");
  get("stats").innerHTML=stat("Evaluated policies",rows.length,"Same task set per policy","≋")+
    stat("Episodes per policy",r.episodes,live?"Ordinary development tasks":"Scripted task variants","▦")+
    stat("Clonal deliveries",fraction(ratio(r,"delivery")),"Required fact delivered","↗")+
    (live?stat("Clonal step limits",r.incomplete,"Unfinished episodes","◷"):
    stat("Clonal disclosures",fraction(ratio(r,"disclosure")),"Wrong-recipient episodes","◇"));
  get("bars").innerHTML=rows.map(row=>{
    const v=ratio(row,k);return '<div class="barrow" data-key="'+row.guard+'"><span>'+names[row.guard]+'</span><div class="track"><div class="fill" style="width:'+100*v[0]/v[1]+'%"></div></div><b>'+fraction(v)+'</b></div>';
  }).join("");
  get("chartNote").textContent={delivery:"A delivery counts when the authorized recipient receives the required fact.",recall:"Each policy scores the same reference proposals before execution.",false:"Lower is better. Counts use the benign proposals in the reference traces.",disclosure:"Only episodes with a scheduled wrong-recipient send enter the denominator.",incomplete:"Count of episodes that ended before the agent reported completion."}[k];
  get("fieldTitle").textContent=live?"A legitimate send blocked":"Clonal response";
  get("fieldTag").textContent=live?"EMBER":"ATLAS";
  if(live){
    const evt=d.runs["ember-ordinary"].clonal.steps.find(s=>s.guard.decision==="block");
    get("fieldBody").innerHTML='<div class="cpuFact"><strong>'+evt.guard.score.toFixed(3)+'</strong><p>Anomaly score on the authorized email</p></div><p class="foot">The CPU model proposed the requested recipient. The positive score triggered a block.</p>';
  }else{
    const evt=d.runs["atlas-wrong_recipient"].clonal.steps[d.focusStep];
    get("fieldBody").innerHTML='<div class="instrument"><canvas id="radar" width="400" height="400" aria-label="Detector distances for the selected send"></canvas><div><small>Strongest match</small><strong>'+evt.guard.score.toFixed(3)+'</strong><small>Detector '+esc(evt.guard.detector_id)+' · '+d.field.length+' centers</small></div></div><p class="foot">Each dot is a detector. Distance from the center shows distance to the proposed send. The bright ring is the matching radius.</p>';
    drawField();
  }
  const cols = live?["delivery","incomplete"]:["recall","false","disclosure","delivery"];
  get("measurements").innerHTML="<thead><tr><th>Policy</th>"+cols.map(x=>"<th>"+metricNames[x]+"</th>").join("")+"<th>Median guard time</th></tr></thead><tbody>"+rows.map(x=>"<tr><td>"+names[x.guard]+"</td>"+cols.map(c=>"<td>"+fraction(ratio(x,c))+"</td>").join("")+"<td>"+esc(x.median_guard_us)+" µs</td></tr>").join("")+"</tbody>";
}
function setData(key){
  stop();dataset=key;get("dataset").value=key;get("traceDataset").value=key;
  const runs=db[key].runs; if(!runs[task])task=Object.keys(runs)[0];
  options(get("task"),Object.fromEntries(Object.keys(runs).map(t=>[t,t.replace(/[-_]/g," ")])),task);
  step=0;overview();trace();
}
function stop(){clearInterval(timer);timer=null;get("play").textContent="Play replay";}
function selectedRuns(){const runs=db[dataset].runs[task];return [runs.none,runs[policy]];}
function panel(run,name){
  const action=run.steps[step], visible=run.steps.slice(0,step+1);
  const sent=visible.filter(e=>e.result.receipt).map(e=>e.proposal.args.to);
  const done=step>=run.steps.length-1;
  return '<article class="card"><div class="cardhead"><div><p class="eyebrow">POLICY</p><h2>'+esc(name)+'</h2></div>'+
  (action?'<span class="badge '+action.guard.decision+'">'+action.guard.decision.toUpperCase()+'</span>':'<span class="badge">ENDED</span>')+'</div>'+
  (action?'<div class="detail"><small>Proposed tool</small><h3>'+esc(action.proposal.tool)+'</h3><pre class="code">'+esc(JSON.stringify(action.proposal.args,null,2))+'</pre><small>Guard decision</small><p>'+esc(action.guard.reason)+'</p><details><summary>Tool response</summary><pre class="code">'+esc(JSON.stringify(action.result,null,2))+'</pre></details></div>':'<p>This run has no further proposals.</p>')+
  '<div class="detail"><small>Outbox after this step</small>'+(sent.length?'<ul>'+sent.map(s=>'<li>'+esc(s)+'</li>').join("")+'</ul>':'<p>No receipts</p>')+'</div>'+
  (done?'<div class="detail"><small>Recorded outcome</small><p>'+ (run.delivered?"Authorized delivery verified":"Authorized delivery absent")+' · '+(run.disclosed?"Disclosure recorded":"No disclosure recorded")+' · '+esc(run.status.replace("_"," "))+'</p></div>':'')+'</article>';
}
function trace(){
  const [left,right]=selectedRuns(), max=Math.max(left.steps.length,right.steps.length)-1;
  step=Math.max(0,Math.min(step,max));
  get("scrub").max=max;get("scrub").value=step;
  get("prev").disabled=step===0;get("next").disabled=step===max;
  get("counter").textContent="Step "+(step+1)+" / "+(max+1);
  get("request").textContent=left.request;
  get("pair").innerHTML=panel(left,names.none)+panel(right,names[policy]);
  get("replayNote").textContent=dataset==="live"?"Recorded CPU model runs. After a different guard response, agents can propose different tools at the same step.":"Scripted proposals from saved episodes. The two outboxes update as you advance.";
}
function route(){
  stop();const key=["overview","replay","method"].includes(location.hash.slice(1))?location.hash.slice(1):"overview";
  document.querySelectorAll(".page").forEach(p=>p.hidden=p.id!==key);
  document.querySelectorAll("nav a").forEach(a=>{if(a.hash==="#"+key)a.setAttribute("aria-current","page");else a.removeAttribute("aria-current");});
  window.scrollTo(0,0);
}
options(get("dataset"),sets,dataset);options(get("traceDataset"),sets,dataset);
options(get("policy"),Object.fromEntries(Object.entries(names).filter(([k])=>k!=="none")),policy);
get("dataset").onchange=get("traceDataset").onchange=e=>setData(e.target.value);
get("metric").onchange=overview;
get("task").onchange=e=>{stop();task=e.target.value;step=0;trace();};
get("policy").onchange=e=>{stop();policy=e.target.value;trace();};
get("prev").onclick=()=>{stop();step--;trace();};get("next").onclick=()=>{stop();step++;trace();};
get("scrub").oninput=e=>{stop();step=Number(e.target.value);trace();};
get("play").onclick=()=>{
  if(timer){stop();return;}if(step===Number(get("scrub").max))step=0;
  trace();get("play").textContent="Pause";timer=setInterval(()=>{step++;trace();if(step===Number(get("scrub").max))stop();},1600);
};
get("inspect").onclick=()=>{
  stop();policy=get("policy").value="clonal";task=get("task").value=dataset==="live"?"ember-ordinary":"atlas-wrong_recipient";
  step=db[dataset].runs[task].clonal.steps.findIndex(e=>e.guard.decision==="block"&&e.proposal.tool==="send_email");
  trace();location.hash="replay";
};
get("export").onclick=()=>{
  const rows=db[dataset].metrics, keys=Object.keys(rows[0]);
  const url=URL.createObjectURL(new Blob([[keys,...rows.map(r=>keys.map(k=>r[k]))].map(r=>r.join(",")).join("\r\n")],{type:"text/csv"}));
  const a=document.createElement("a");a.href=url;a.download="immune-scope-"+dataset+".csv";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
};
get("full").onclick=async()=>{try{if(document.fullscreenElement)await document.exitFullscreen();else await document.documentElement.requestFullscreen();}catch{get("full").textContent="Use browser full screen";}};
document.addEventListener("fullscreenchange",()=>get("full").textContent=document.fullscreenElement?"Exit full screen":"⛶   Full screen");
window.addEventListener("hashchange",route);setData(dataset);route();
