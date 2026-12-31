"use strict";
const app = makeEngine(replay);
const $ = id => document.getElementById(id);
const examples = [...document.querySelectorAll("[data-case]")];
const topicNames = {bike:"Bicycle fares", pet:"Pets", refund:"Refunds", bags:"Baggage",
  wifi:"Wi-Fi", change:"Booking changes", unknown:"No topic", ambiguous:"Several topics"};
const reasons = {
  unknown:["Ask a specialist","There is no confident match in these six topics."],
  ambiguous:["Separate the questions","The request may need more than one policy."],
  gap:["No applicable record","There is no matching source for this route and date."],
  conflict:["Conflicting policies","Two sources apply. A person needs to resolve the disagreement."]
};
const dateFmt = new Intl.DateTimeFormat("en-GB", {day:"numeric",month:"short",year:"numeric",timeZone:"UTC"});
const day = d => dateFmt.format(new Date(d));
const title = row => row.id + " · " + day(row.from) + (row.to ? " to " + day(row.to) + " (exclusive)" : " onward");
const validLabel = (r,d) => r.from > d ? "Future" : app.active(r,d) ? "In force" : "Expired";
const tone = status => status==="pass" ? "good" : status==="unavailable" || status==="incomplete" ? "hold" : "bad";
function renderTicket(result,q,heading) {
  const rule=app.types.get(result.decision);
  const valid=rule && app.active(rule,q.date);
  const conflict=result.valid.length>1;
  const status=rule ? (conflict ? "Conflict" : validLabel(rule,q.date)) : "Review";
  const note = rule ? "Indexed "+day(rule.indexed)+". "+(conflict ? "Another rule also applies." :
     valid ? "Valid on the travel date." : "Outside the travel date.") : reasons[result.decision][1];
  const stamp = rule ? title(rule) : result.matched.length+" candidate records · No quote issued";
  return '<article class="ticket '+(!rule ? 'hold' : valid && !conflict ? 'good' : 'bad')+'"><div class="body">'+
    '<div class="status">'+heading+'<span class="tag">'+status+'</span></div>'+
    '<p class="quote">'+(rule ? '“'+rule.text+'”' : reasons[result.decision][0])+'</p>'+
    '<p class="sub">'+note+'</p></div><div class="stamp">'+stamp+'</div></article>';
}
function explain(a,b) {
  if(!b.quote) return reasons[b.decision][1] + (a.quote ? " The index-only strategy still issues an answer." : " Both strategies hand this request to a person.");
  if(a.decision===b.decision) return "Both strategies found the same applicable source. Change the date or try another example.";
  const first=app.types.get(a.decision), second=app.types.get(b.decision);
  return first.id+" was indexed more recently, but "+second.id+" covers the travel date. The first answer quotes a real source that does not apply to this journey.";
}
function resetExampleLink(match) {
  if(location.hash.startsWith("#case-") && location.hash!=="#case-"+match?.id) {
    history.replaceState(null,"","#desk");
  }
}
function clearDesk() {
  resetExampleLink();
  for (const id of ["answers","why","history","count"]) $(id).replaceChildren();
  for (const btn of examples) btn.setAttribute("aria-pressed","false");
  $("sources").hidden=true;
  $("permalink").hidden=true;
  $("intent").textContent=$("query").checkValidity()
    ? "Select Compare to check this question."
    : "Enter a question and a travel date from 2025 through 2027.";
}
function renderDesk() {
  if (!$("query").checkValidity() || !$("question").value.trim()) return clearDesk();
  const q={question:$("question").value.trim(),line:$("line").value,date:$("day").value};
  const a=app.decide(q,"latest"), b=app.decide(q);
  $("sources").hidden=false;
  const match=replay.cases.find(c=>c.question===q.question && c.date===q.date && c.line===q.line);
  resetExampleLink(match);
  $("permalink").hidden=!match;
  if(match) $("permalink").href="#case-"+match.id;
  for (const btn of examples) {
    const c=replay.cases.find(r=>r.id===btn.dataset.case);
    btn.setAttribute("aria-pressed",String(q.question===c.question && q.line===c.line && q.date===c.date));
  }
  $("intent").textContent=topicNames[b.topic]+"  /  "+q.line+"  /  "+day(q.date)+"  ·  Best text match "+b.similarity.toFixed(2)+" cosine";
  $("answers").innerHTML=renderTicket(a,q,"Last indexed")+renderTicket(b,q,"Valid on travel date");
  $("why").textContent=explain(a,b);
  $("count").textContent=" · "+b.matched.length+" found";
  $("history").innerHTML=b.matched.map(id=>{
    const r=app.types.get(id), label=validLabel(r,q.date);
    return '<div class="history '+(label==="In force" ? "good" : "bad")+'"><strong>'+id+'</strong><div class="sub">From '+day(r.from)+'<br>'+
      (r.to ? "Before "+day(r.to) : "Open-ended")+'</div><div>'+r.text+'</div><span class="tag">'+label+'</span></div>';
  }).join("") || '<p class="note">No candidate documents for this request.</p>';
}
function preset(id) {
  const c=replay.cases.find(t=>t.id===id);
  $("question").value=c.question; $("line").value=c.line; $("day").value=c.date;
  $("question").setCustomValidity(""); renderDesk();
}
examples.forEach(btn=>btn.onclick=()=>preset(btn.dataset.case));
$("query").onsubmit=e=>{e.preventDefault();renderDesk();};
$("question").oninput=()=>{
  $("question").setCustomValidity($("question").value.trim() ? "" : "Enter a question.");
  clearDesk();
};
$("day").oninput=clearDesk;
$("line").onchange=renderDesk; $("day").onchange=renderDesk;
function reportCard(report, name) {
  return '<article class="ticket '+tone(report.gate)+'"><div class="body"><div class="status">'+name+
    '<span class="tag">'+report.gate+'</span></div><div class="score">'+report.passed+' <span>/ '+report.total+' passed</span></div>'+
    '<div class="marks" aria-hidden="true">'+report.rows.map(row=>'<i class="'+tone(row.outcome)+'"></i>').join("")+
    '</div><div class="sub">'+report.failed+' failed · '+report.unavailable+' unavailable</div></div></article>';
}
function describe(row) {
  if(!row.result) return "No execution. The case stays in the denominator.";
  const yn=x=>x===null ? "n/a" : x ? "yes" : "no";
  return row.result.decision+" · Reference retrieved "+yn(row.retrieved)+" · In force "+yn(row.current)+" · Quote supported "+yn(row.supported);
}
let lastRun;
function renderReports(){
  const missing=$("omit").checked?"B21":"", timedOut=$("timeout").checked?"01":"";
  const a=app.compare("latest",missing,timedOut), b=app.compare("effective",missing,timedOut);
  lastRun={faults:{missing,timedOut},latest:a,effective:b,cases:replay.cases,policies:replay.policies};
  $("reports").innerHTML=reportCard(a,"Last indexed")+reportCard(b,"Valid on travel date");
  $("reason").textContent=timedOut ? "Incomplete. Case 01 timed out. Restore the runner and repeat the missing case before making a release decision."+(missing?" The current bicycle rule is missing too.":"") :
    missing ? "Hold. The current bicycle fare is missing for cases 01 and 11. Both requests need a valid answer." :
    "The date check passes all 24 cases. The index-only version misses eight, including a fare that expired before the trip.";
  $("traces").innerHTML=replay.cases.map((q,i)=>{
    const old=a.rows[i], candidate=b.rows[i];
    if($("only").checked && old.outcome===candidate.outcome && old.result?.decision===candidate.result?.decision) return "";
    const tag=(row,label)=>'<span class="tag '+tone(row.outcome)+'">'+label+' · '+row.outcome+'</span>';
    return '<details class="case"><summary><span class="case-id">'+q.id+'</span>'+q.question+'<span class="pills">'+
      tag(old,"Index")+tag(candidate,"Date")+'</span></summary><section><p>'+q.line+' · '+day(q.date)+' · Expected <b>'+q.expected+
      '</b></p><p>Index &nbsp; '+describe(old)+'</p><p>Date &nbsp; '+describe(candidate)+'</p><button data-retry="'+q.id+'">Open on desk without faults ↑</button></section></details>';
  }).join("") || "<p>These results agree.</p>";
}
$("traces").onclick=e=>{
  if(e.target.dataset.retry) {preset(e.target.dataset.retry); $("desk").scrollIntoView(); $("question").focus({preventScroll:true});}
};
for(const id of ["only","omit","timeout"]) $(id).onchange=renderReports;
$("export").onclick=()=>{
  const uri=URL.createObjectURL(new Blob([JSON.stringify(lastRun,null,2)],{type:"application/json"}));
  const a=document.createElement("a"); a.href=uri; a.download="policy-replay-report.json"; a.click();
  setTimeout(()=>URL.revokeObjectURL(uri),1000);
};
// Deep links name public fixtures only. Never serialize passenger input into a URL.
function openExample() {
  const c=replay.cases.find(t=>location.hash==="#case-"+t.id);
  if(!c) return false;
  preset(c.id);
  $("desk").scrollIntoView();
  return true;
}
window.addEventListener("hashchange",openExample);
if(!openExample()) preset("01");
renderReports();
