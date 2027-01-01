const fs=require("node:fs"), assert=require("node:assert/strict");
const replay=JSON.parse(fs.readFileSync("docs/bundle.js","utf8").trim().slice("const replay = ".length,-1));
const app=require("./docs/engine.js")(replay);
for(const mode of ["latest","effective"]) {
  assert.deepStrictEqual(app.compare(mode), replay.reports[mode]);
  assert.equal(app.compare(mode,"","01").gate,"incomplete");
}
assert.equal(app.compare("effective","B21").passed,22);
assert.throws(()=>app.decide({...replay.cases[0],date:"2026-04-31"}));
assert.throws(()=>app.decide({...replay.cases[0],date:"0000-01-01"}));
assert.throws(()=>app.compare("effective","abc"));
assert.throws(()=>app.compare("effective","","99"));
for (const id of app.types.keys()) {
  assert.equal(app.compare("effective",id).gate,"hold",id);
}
const probes=JSON.parse(fs.readFileSync("data/probes.json","utf8"));
for(const [question,expected] of probes) {
  const answer=app.decide({...replay.cases[0],question});
  assert.equal(answer.decision,expected,question);
  if (["unknown","ambiguous"].includes(expected)) assert.equal(answer.quote,null,question);
}
for (const question of ["Is coffee free?", "Can I reserve a seat?", "bike, dog"]) {
  assert.equal(app.decide({...replay.cases[0],question}).quote,null);
}
for (const [question,expected] of [["The Wi-Fi login screen keeps looping.","unknown"],
    ["A wheel snapped on my bike near platform four.","unknown"], ["Is there Wi-Fi on board?","W11"],
    ["What is the cutoff for switching my reservation to a later departure?","C19"]]) {
  assert.equal(app.decide({...replay.cases[0],question,date:"2026-06-12"}).decision,expected,question);
}
assert.throws(()=>require("./docs/engine.js")({...replay,cases:replay.cases.slice(1)}).compare("latest"));
console.log(`Both browser candidates match all 24 Python traces. Passed ${probes.length} language probes and every missing-document check.`);
