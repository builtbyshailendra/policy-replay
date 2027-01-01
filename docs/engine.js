// The browser and Python use the same trained weights. CI compares every decision.
function makeEngine({model, policies, cases}) {
  const stop = new Set(model.stop);
  const weights = model.weights;
  const types = new Map(policies.map(r => [r.id, r]));
  const known = new Set(model.lexicon);
  function inflect(word) {
    if (known.has(word)) return word;
    for (const suffix of ["ing", "ed"]) {
      if (word.endsWith(suffix) && word.length > suffix.length + 2) {
        const base = word.slice(0, -suffix.length);
        for (const c of [base, base + "e", base.at(-1) === base.at(-2) ? base.slice(0, -1) : null])
          if (c !== null && known.has(c)) return c;
      }
    }
    return word;
  }
  function classify(question) {
    const words = question.toLowerCase().replace(/wi[- ‐‑]fi/g, "wifi").match(/[a-z]+/g) || [];
    const terms = new Set(words.filter(w => w.length > 1 && !stop.has(w))
      .map(w=>inflect(Object.hasOwn(model.aliases,w) ? model.aliases[w] : w)));
    const norm = [...terms].sort().reduce((s, w) => s + (Object.hasOwn(weights, w) ? weights[w] : 0), 0);
    const scores = new Map();
    for (const [label, doc] of model.examples) {
      const match = doc.reduce((s,w) => s + (terms.has(w) ? weights[w] : 0), 0);
      const scale = doc.reduce((s,w) => s + weights[w], 0);
      const score = norm ? match / Math.sqrt(norm * scale) : 0;
      scores.set(label, Math.max(scores.get(label) || 0, score));
    }
    const ranked = [...scores.entries()].sort((a,b) => b[1] - a[1] || a[0].localeCompare(b[0]));
    const [[top, similarity], [, runner]] = ranked;
    if (words.length >= 4 && !question.trim().endsWith("?") && model.subjects.includes(words[0]) &&
        !words.some(w => model.requests.includes(w))) return {topic:"unknown", similarity};
    const evidence=new Set([...terms].filter(w=>!Object.hasOwn(model.requires,w) ||
      model.requires[w].some(context=>words.includes(context))));
    const topics=Object.keys(model.anchors).filter(k=>model.anchors[k].some(w=>evidence.has(w)));
    if (topics.length > 1) return {topic:"ambiguous", similarity};
    if (!topics.includes(top) || similarity < model.threshold) return {topic:"unknown", similarity};
    return {topic:similarity - runner < model.margin ? "ambiguous" : top, similarity};
  }
  const active = (r,d) => r.from <= d && (!r.to || d < r.to);
  function decide(q, strategy = "effective", omit = "") {
    if (!["Coast","Summit"].includes(q.line) || !["latest","effective"].includes(strategy) ||
        !/^\d{4}-\d{2}-\d{2}$/.test(q.date) || q.date.startsWith("0000") || !Number.isFinite(Date.parse(q.date)) ||
        new Date(q.date).toISOString().slice(0,10)!==q.date) throw Error("Enter a valid date and route.");
    const {topic, similarity} = classify(q.question);
    const docs = policies.filter(r => r.id !== omit && r.line === q.line && r.topic === topic)
      .sort((a,b) => b.indexed.localeCompare(a.indexed) || b.id.localeCompare(a.id));
    const current = docs.filter(r => active(r,q.date));
    const row = strategy === "latest" ? docs[0] : current.length === 1 ? current[0] : null;
    const why = ["unknown","ambiguous"].includes(topic) ? topic : current.length > 1 ? "conflict" : "gap";
    return {topic,matched:docs.map(r=>r.id),valid:current.map(r=>r.id),
      similarity:Number(similarity.toFixed(5)),decision:row?.id || why,quote:row?.text || null};
  }
  function grade(q, result) {
    if (!result) return {outcome:"unavailable",retrieved:null,current:null,supported:null};
    const row = types.get(result.decision);
    const dates = result.matched.filter(id=>types.has(id) && active(types.get(id),q.date));
    const consistent = new Set(result.matched).size===result.matched.length &&
      result.matched.every(id=>types.get(id)?.topic===result.topic && types.get(id)?.line===q.line) &&
      JSON.stringify(dates)===JSON.stringify(result.valid);
    const retrieved = types.has(q.expected) ? result.matched.includes(q.expected) : null;
    const current = row ? active(row,q.date) && row.line === q.line : null;
    const supported = row ? result.matched.includes(row.id) && row.text === result.quote : null;
    const reason = ["unknown","ambiguous"].includes(result.topic) ? result.topic :
      dates.length>1 ? "conflict" : dates.length ? null : "gap";
    const good = consistent && q.expected === result.decision && (row ?
      current && supported && dates.length===1 && dates[0]===row.id :
      !types.has(q.expected) && result.decision===reason && result.quote === null);
    return {outcome:good ? "pass" : "fail",retrieved,current,supported};
  }
  function compare(strategy, omit="", timeout="") {
    if ((omit && !types.has(omit)) || (timeout && !cases.some(c=>c.id===timeout))) throw Error("Unknown fault");
    if (cases.length !== 24 || cases.map(c=>c.id).sort().join() !==
      Array.from({length:24},(_,i)=>String(i+1).padStart(2,"0")).join()) throw Error("Case list changed");
    const rows=cases.map(q => {
      const result=q.id===timeout ? null : decide(q,strategy,omit);
      return {id:q.id,result,...grade(q,result)};
    });
    const passed=rows.filter(r=>r.outcome==="pass").length;
    const unavailable=rows.filter(r=>r.outcome==="unavailable").length;
    return {strategy,total:rows.length,passed,unavailable,failed:rows.length-passed-unavailable,
      gate:unavailable ? "incomplete" : passed<rows.length ? "hold" : "pass",rows};
  }
  return {classify,active,decide,grade,compare,types};
}
if (typeof module !== "undefined") module.exports=makeEngine;
