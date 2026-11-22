// R7 independent read-only audit of the frozen 22 Nov 2026 native-hook job.log.
// Usage: node verify-r7.mjs /path/to/45037270559-job-137253694665.log
// Never edit the input log, normalize warnings away, or turn this into a GPU-performance claim.
import { readFileSync } from "node:fs";

const SOURCE = "3574073917ca1959bec3c1059cf21a4701663c08";
const EXPECTED = [
  ["native-binding",310,12,1,5,"observed-create-known"],
  ["native-unknown",573,15,3,8,"unknown-first-touch-veto"],
  ["native-predicate",561,15,3,8,"predicate-veto-observed"],
  ["native-pass",587,16,3,8,"pass-veto-observed"],
  ["native-suspend",519,13,2,6,"suspend-veto-observed"],
  ["native-reset-failure",243,6,1,3,"failed-reset-preserved"],
];
const OPERATIONS = ["game-barrier","private-barrier","draw","indexed",
  "execute","reset","predicate","begin","end"];

function parse(log) {
  const cases = [];
  let current = null;
  for (const line of log.split(/\r?\n/)) {
    if (line.includes("FINAL22_EVIDENCE_CHUNK")) continue; // base64 payload, not event text
    let match = line.match(/\bBEGIN (native-[\w-]+) proof=([\w-]+)/);
    if (match) {
      if (current) throw Error("nested BEGIN");
      current = {name:match[1],proof:match[2],events:[],
        warnings:0,errors:[],readbacks:0,pass:false,end:null};
      continue;
    }
    if (!current) continue;
    match = line.match(/\bEVENT (\d+) ([\w-]+) object=([0-9a-fA-F]+) a=(-?\d+) b=(-?\d+)/);
    if (match) {
      current.events.push({id:Number(match[1]),kind:match[2]});
      continue;
    }
    if (/DEBUG id=821 severity=2/.test(line)) current.warnings++;
    match = line.match(/debug-errors=(\d+)/);
    if (match) current.errors.push(Number(match[1]));
    if (/\bREADBACK /.test(line)) current.readbacks++;
    match = line.match(/\bEND (native-[\w-]+) events=(\d+)/);
    if (match) {
      current.end = {name:match[1],count:Number(match[2])};
      continue;
    }
    if (line.includes("PASS " + current.name)) {
      current.pass = true;
      cases.push(current);
      current = null;
    }
  }
  if (current) throw Error("unterminated case");
  return cases;
}

function check(cases, log) {
  const errors = [];
  if (!log.includes(SOURCE) || !log.includes('"verified": true')) errors.push("source mismatch");
  if (!log.includes('"cases": 10, "readbacks": 39, "texels": 5967'))
    errors.push("10-case native baseline missing");
  if (!log.includes('"cases": 6, "texels": 1989'))
    errors.push("six actual-hook result missing");
  if (cases.length !== EXPECTED.length) errors.push("wrong case count");
  const summary = [];
  for (let j=0;j<EXPECTED.length;j++) {
    const c=cases[j], x=EXPECTED[j];
    if (!c) continue;
    const [name,eventCount,warnings,readbacks,rawExecute,required]=x;
    if (c.name!==name || c.proof!=="extracted-callbacks-native-WARP-Detours")
      errors.push(name+" identity/proof");
    if (!c.pass || c.end?.name!==name || c.end?.count!==c.events.length)
      errors.push(name+" END/PASS");
    if (c.events.length!==eventCount || c.warnings!==warnings ||
        c.readbacks!==readbacks) errors.push(name+" frozen counts");
    if (c.errors.length!==1 || c.errors[0]!==0)
      errors.push(name+" severe debug");
    const counts={};
    c.events.forEach((e,i) => {
      if (e.id!==i) errors.push(name+" noncontiguous EVENT "+i);
      counts[e.kind]=(counts[e.kind]||0)+1;
    });
    if (!counts[required] || !counts["texels-verified"])
      errors.push(name+" positive evidence absent");
    if ((counts["raw-execute"]||0)!==rawExecute)
      errors.push(name+" execute count");
    for (const op of OPERATIONS) {
      const enter=counts["original-enter-"+op]||0;
      const raw=counts["raw-"+op]||0;
      const leaf=counts["original-leaf-"+op]||0;
      const returned=counts["original-return-"+op]||0;
      if (enter!==raw || enter!==leaf+returned)
        errors.push(name+" COM forwarding "+op);
    }
    summary.push({case:name,events:eventCount,warnings821:warnings,
      readbacks,rawExecute});
  }
  return {pass:errors.length===0, errors, summary};
}
function clone(v) { return JSON.parse(JSON.stringify(v)); }

const path=process.argv[2];
if (!path) {
  console.error("Usage: node verify-r7.mjs /path/to/job.log");
  process.exit(2);
}
const log=readFileSync(path,"utf8"), cases=parse(log);
const good=check(cases,log);
const mutants={};
{
  const v=clone(cases); v[0].events[7].id=999;
  mutants.sequence = check(v,log).pass;
}
{
  const v=clone(cases); v[1].events=v[1].events.filter(e=>e.kind!=="raw-execute");
  v[1].events.forEach((e,i)=>e.id=i); v[1].end.count=v[1].events.length;
  mutants.removedRaw = check(v,log).pass;
}
{
  const v=clone(cases);
  v[2].events=v[2].events.filter(e=>e.kind!=="predicate-veto-observed");
  v[2].events.forEach((e,i)=>e.id=i); v[2].end.count=v[2].events.length;
  mutants.noVeto = check(v,log).pass;
}
{
  const v=clone(cases); v[3].errors=[1];
  mutants.severeDebug = check(v,log).pass;
}
{
  const v=clone(cases); v[4].end.count++;
  mutants.endCount = check(v,log).pass;
}
const mutantRejected=Object.values(mutants).every(x=>x===false);
console.log(JSON.stringify({source:SOURCE,job:137253694665,
  actualHook:good,mutantAccepted:mutants,mutantRejected},null,2));
process.exit(good.pass && mutantRejected ? 0 : 1);
