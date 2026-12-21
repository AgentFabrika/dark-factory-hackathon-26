// Read-only projection of factory5/mandates (You see / You do / You post).
// The ledger supplies times and observed outcomes. Nothing here can post to BAND.
const contractWork={
  Builder:['Set the service interface','Define the call the Optimizer must support.'],
  Optimizer:['Specify the policy inputs','List the facts the policy needs at decision time and the decisions it can return.'],
  Verifier:['Define acceptance checks','Turn each requirement into a testable condition before inspecting the implementation.'],
  Evaluator:['Define how to score a plan','Give the Optimizer a scoring rule.']
};
const runWork={
  'Reference build':['Build the reference service','Use the starting policy so both reviewers can test the same revision.','BUILD','assemble'],
  'Integration':['Integrate the policy','Keep the delivered module intact, enable it and submit a new revision to both checks.','BUILD','assemble'],
  'Repair build':['Fix the failed build','Reproduce the failure, commit the repair and request two fresh verdicts.','BUILD','repair'],
  'Policy search':['Reduce the cost of delay','Improve the daily upgrade plan.','HANDOFF','search'],
  'Spec check':['Verify the build','Check the requirements against this exact revision. A correct reference policy can pass.','ACCEPT / REJECT','verify'],
  'Load test':['Measure loss and latency','Check loss, consistency and the 1,000 ms request limit on fresh workloads.','PASS / FAIL','measure']
};
// What the mandate permits is distinct from the recorded branch of that choice.
function workRule(j,kind){
  if(kind==='define')return [
    'Wait for the whole assignment. A partial brief requires no reply.',
    ['','Specify the input, return type, policy switch and fallback.',
      'Only request facts available when the service makes a decision.',
      'Derive checks from the spec before looking at code.',
      'Define the state, available information, choices, constraints and objective. Build an independent reference from the spec. Keep the test cases private.'][j.r],
    roles.filter((r,i)=>i!==j.r).map(r=>r.name).join(' · ')];
  if(kind==='verify'||kind==='measure')return [
    'Check an unjudged build once. A repeated SHA keeps its verdict.',
    kind==='verify'?'Judge compliance separately from optimization. A correct reference must pass.':
      'Compare the same revision with an independent reference on held-out workloads.',
    kind==='verify'?'Builder · Conductor':'Builder · Conductor · Optimizer on PASS or policy failure'];
  if(kind==='search')return ['Use the Builder’s interface and reconcile the objective with the Evaluator.',
    'Deliver the module and its tests at one revision. It must match or beat the reference on the search cases.','Builder · Conductor'];
  return [kind==='repair'?'The repair request names the Builder.':j.start.k==='HANDOFF'?
    'The policy must fit the agreed interface. Report a mismatch if it breaks.':'Start from the agreed interface and reference policy.',
    'Submit one revision to both checks. Previous approvals do not transfer.','Verifier · Evaluator · Conductor'];
}
function operation(j){
  const recipient=roles[j.r].name,assignment=j.start.k==='OPEN';
  const [title,brief,expected,kind]=assignment?
    [...(contractWork[recipient]||[recipient,roles[j.r].desc]),'CONTRACT','define']:
    runWork[j.name]||[j.name,roles[j.r].desc,'Reply','work'];
  const [guard,rule,recipients]=workRule(j,kind);
  const due=assignment?j.start.time+20*60:kind==='search'?j.start.time+75*60:null;
  return {
    title,brief,expected,kind,due,guard,rule,recipients,
    input:assignment?'ASSIGN':j.start.k,revision:j.start.h,
    basis:assignment?'Stage '+j.start.s+' brief':j.start.h||'Stage '+j.start.s,
    observed:known(j.end)?j.end:null,
    receivedBy:recipient,recordedAt:j.end.time
  };
}
// One room post served all four jobs. Only the Evaluator's reply is included.
// No thread id was exported. Match the ledger by stage, role, verb and UTC second.
function hasAssignment(j){
  return DATA.archive==='05848bb'&&j.start===cycles[0].open&&j.start.t==='02:05:30';
}
function hasContract(e){
  return DATA.archive==='05848bb'&&e.s===1&&e.k==='CONTRACT'&&actor(e)===evaluatorPost.author&&e.t===evaluatorPost.at.slice(0,8);
}
function readTaskPost(post){
  const later=clock<sec(post.at.slice(0,8));
  modal('BAND archive / Stage 1',`<article id="taskMessage">
    <small>${post.at} UTC${later?' · Later in replay':''}</small>
    <h2>${post.verb} · ${post.author}</h2>
    <p>Identifiers and local paths redacted. Mentions use role names.</p>
    <pre></pre>
  </article>`);
  $('taskMessage').querySelector('pre').textContent=post.text;
}
actions.taskAssign=()=>readTaskPost(assignmentPost);
actions.taskContract=()=>readTaskPost(evaluatorPost);

// Use the stage's own records. Seeing a post never establishes delivery.
function taskInputs(j,a){
  const c=cycle();
  const link=(e,label)=>`<button class="link" data-go="${e.i}">${label}</button>`;
  // Pending links open an existing packet. Only recorded links move the clock.
  const related=job=>{
    if(!job)return '';
    const e=job.end,role=actor(e);
    return known(e)?link(e,role+(e.k==='CONTRACT'?' ✓':' · '+e.k)):
      `<button class="link" data-job="${e.i}">${role} pending</button>`;
  };
  if(a.kind==='define'){
    const entry=ledgers().find(b=>b.book.entry.includes('ASSIGN parts'));
    const count=entry?.book.entry.match(/ASSIGN parts 1\/(\d+)\.\.\1\/\1\b/)?.[1];
    const archive=hasAssignment(j)?`<div class="row archive"><span>BAND archive</span>
      <button data-action="taskAssign">ASSIGN</button>
      ${hasContract(j.end)?'<button data-action="taskContract">CONTRACT</button>':''}</div>`:'';
    return `${archive}<div class="row"><button class="link" data-action="req" aria-label="Read stage requirements extracted from the ledger">Requirements</button>
      ${count?`<button class="link" data-action="ledger">${count} parts sent</button>`:''}</div>
      <div>All parts required. Receipt unknown.</div>`;
  }
  if(a.kind==='search'){
    const contract=r=>c.jobs.find(k=>k.start===c.open&&k.r===r);
    const builder=contract(1),evaluator=contract(4);
    return `<div class="row">${related(builder)}${related(evaluator)}</div>
      <div>${!known(builder?.end)?'Builder’s interface needed first.':!known(evaluator?.end)?'Local evaluator only until scoring is defined.':'Both contracts are on record.'}</div>`;
  }
  if(a.input==='BUILD'){
    const other=c.jobs.find(k=>k.start===j.start&&k.r!==j.r);
    return `<div class="row">${link(j.start,'BUILD '+a.revision)}${related(other)}</div>
      <div>Check this revision once.</div>`;
  }
  const cause=a.kind==='repair'?c.events.find(e=>e.k==='FAIL'&&e.h===a.revision):null;
  return `<div class="row">${link(j.start,a.input+' '+a.basis)}${cause?link(cause,'FAIL'):''}</div>`;
}
function taskWindow(j,a){
  if(!a.due)return '';
  const origin=a.kind==='define'?'stage open':'CONTRACT';
  return `<div class="row">${(a.due-j.start.time)/60} min from ${origin}<code>${stamp(a.due)}</code></div>`;
}
// The mandate is a summary. The message reader shows redacted BAND text separately.
actions.taskRule=()=>{
  const j=parcel?.job;if(!j)return;
  const a=operation(j),role=a.receivedBy,latest=ledgers().at(-1);
  modal(role+' / '+a.input+' · Stage '+j.start.s,`
    <small>Role rule · summary</small><h2>${a.title}</h2>
    <p>${a.guard}</p><p>${a.brief} ${a.rule}</p>
    <div class="row line"><small>Expected reply</small><b>${a.expected}</b></div>
    <div>To ${a.recipients}</div>
    ${taskWindow(j,a)}
    <p class="meta">factory5 / mandates / ${role.toLowerCase()}.md · df9970d
      <br>How you take work${a.due?' · Ground rules 12':''}</p>
    <div class="line"><small>Run 08 · evidence</small>
      ${a.kind==='define'?'<p>ASSIGN calls for TASK.md and the stage spec. The requirements here come from the ledger. The ledger does not record delivery times.</p>':''}
      ${clickTo(j.start,j.start.k==='OPEN'?'Stage opened':actor(j.start))}
      ${a.observed?clickTo(a.observed,role):'<p>No reply recorded yet for this task.</p>'}
      ${latest?`<div class="line"><small>Conductor’s last ledger update · ${latest.t} UTC</small>
        <p>Expected next · ${esc(latest.book.wait)}</p></div>`:''}
      <div class="row"><button class="link" data-action="req">Stage requirements ↗</button>
      ${latest?'<button class="link" data-action="ledger">Ledger revisions ↗</button>':''}</div>
    </div>`);
};
function receiptText(e){
  if(hasContract(e))return 'BAND has the redacted reply. The full message is absent from the ledger.';
  if(e.k==='CONTRACT')return 'The ledger records the contract. Its full message is absent from this archive.';
  return explanation(e);
}
function nextForStation(r){
  return work.filter(j=>j.r===r).at(0);
}
function stationSummary(r){
  const j=nextForStation(r),last=lastSeat(r);
  if(j){
    const a=operation(j);
    return {title:a.title,brief:a.brief,output:a.expected,kind:a.kind,j};
  }
  if(r===0&&work.length){
    const gate=policyGate();
    if(gate&&!known(gate.end))return {title:'Wait for the optimized policy',brief:'Both checks passed on the reference build. Integration needs the policy file.',output:'HANDOFF',kind:'wait',j:work[0]};
    const assignees=work.filter(t=>t.start.k==='OPEN');
    if(assignees.length)return {title:'Collect '+assignees.length+' contract'+(assignees.length===1?'':'s'),brief:assignees.map(j=>roles[j.r].name).join(' · '),output:'CONTRACT',kind:'coordinate',j:assignees[0]};
    return {title:labels[r][0],brief:'Next reply from '+roles[work[0].r].name+'. The ledger records decisions as they arrive.',output:operation(work[0]).expected,kind:'coordinate',j:work[0]};
  }
  return {title:labels[r][0],brief:last&&last.k!=='COMMIT'?receiptText(last)||roles[r].desc:roles[r].desc,kind:'idle',last};
}
function stationHint(r){
  const a=stationSummary(r);
  return `<small>${roles[r].name} · Stage ${cycle().s}</small><b>${a.title}</b><span>${a.brief}</span>
    ${a.j?`<div class="row"><code>→ ${a.output}</code><code data-remaining="${a.j.end.i}">${elapsed(remaining(a.j))}</code></div>`:
      a.last?`<code>${a.last.t} · ${phaseLabel(a.last)}</code>`:''}
    <div class="hintLinks"><button data-seat="${r}">Inspect ↗</button>${a.j?`<button data-go="${a.j.end.i}">Jump to reply →</button>`:''}</div>`;
}
function stationWork(j){
  const a=operation(j);
  return `<section class="stationWork" data-pin="reply-${j.end.i}">
    <div class="row"><button class="link" data-go="${j.start.i}">${a.input} · ${a.basis} ↗</button><code>${j.start.bound?'≤ ':''}${j.start.t}</code></div>
    <h3>${a.title}</h3>
    <small>Start condition</small><p>${a.guard}</p>
    <small>Mandate</small><p>${a.rule}</p>
    <div class="row"><small>Send ${a.expected} to</small></div>
    <p>${a.recipients}</p>
    ${a.input==='ASSIGN'?'<button class="link" data-action="req">Read stage requirements ↗</button>':''}
    ${a.due?`<div class="row"><small>Window ends</small><code>${stamp(a.due)} UTC</code></div>`:''}
    <div class="workmeter"><i data-bar="${j.end.i}"></i></div>
    <div class="row"><button class="link" data-job="${j.end.i}" data-action="inspectPacket">Inspect packet</button>
      <button class="skip" data-go="${j.end.i}" title="Jump to reply">Reply in <span data-remaining="${j.end.i}"></span> →</button></div>
  </section>`;
}
// Intersect the inbound rail with each station's deck in the plan plane.
// The little chevrons indicate direction. No network timestamp is inferred.
function port(p,arrive){
  const [origin,adjacent]=arrive?p.points.slice(-2).reverse():p.points;
  const dx=adjacent[0]-origin[0],dy=(adjacent[1]-origin[1])/.48;
  const d=Math.max(Math.abs(dx+dy)/112,Math.abs(dy-dx)/102,.001);
  const pos=ground([origin[0]+dx/d,origin[1]+.48*dy/d]);
  const center=ground(origin),theta=Math.atan2(pos[1]-center[1],pos[0]-center[0])*180/Math.PI+(arrive?180:0);
  return `<g class="port" transform="translate(${pos}) rotate(${theta})">
    <rect x="-8" y="-7" width="16" height="14" fill="var(--paper)" stroke="var(--ink)"/>
    <path d="M-3 -4L3 0L-3 4" fill="none" stroke="var(--accent)" stroke-width="3"/></g>`;
}

// Run 08 · submission fdcab16 · reviewed text only. No raw room data in the client.
const assignmentPost={author:'Conductor',verb:'ASSIGN',at:'02:05:37.393503',text:`ASSIGN stage=1 sha=none
@Builder @Optimizer @Verifier @Evaluator

part 1/4
Objective: yes
@Conductor

Build a service in stages 1, 2, 3 and 4, in this room (room id: [redacted]).

- Kit: [kit]. Workspace: [workspace]. Result repository: [result].
- Specs: [specs], one file per stage (\`stage-\x3cN>.md\`).
- Stage checks: cd [harness] && [python] -m harness run --track exposure --repo [result] --stage \x3cN> --mode isolated --out [checks]/\x3cnew folder>
  Run them in isolated mode where the spec allows. They are for wiring and verifying, not for reading to fit the code to them.
- Simulator: [simulator], the simulator the judges use, run with [python] from that folder. world_\x3cN>.make_quarter(seed) makes a quarter; if the module has PROFILES, pass each one as profile=. world_\x3cN>.World(quarter, world_\x3cN>.Http(url), \x3cN>).play() plays it against a running service and returns the result with its loss. world_\x3cN>.audit(world) then checks the service's records. held.py in that folder turns a loss and the starting policy's loss into a score. A full-size quarter takes about a minute; make_quarter also takes smaller deployments, advisories and days, which play in seconds.
  It is stage material, not a test source. Open a stage's simulator only when that stage opens. The Optimizer and the Evaluator use it to tune and to measure, each with its own fresh seeds, on every variant.
  The result is scored on instances nobody here has seen. The decision policy decides only from what the service has been told, never from how the simulator makes its instances.
- Scoring: three held quarters per stage, from fresh seeds; a quarter defaults to 90 days and can run up to 180. A quarter scores 0 at the starting policy's loss and rises towards 100 at no loss. It scores 0 if it loses more than the starting policy, breaks a rule, answers any request after 1 second, or misreports what it was told.

How to work:
1. Build the stages in order. Each stage is built from its own spec, starting from the previous stage's code.
2. Read a stage's spec only when that stage opens. Do not read, ask for or act on a later spec before the folder before it is final.
3. Once a stage is closed, keep its folder unchanged.
4. Each stage folder (\`stage-\x3cN>/\`) holds its complete service: one Dockerfile, one RUN.md and the source.
5. Build to the specification, not to the shipped tests.
6. Save wall-clock time: run independent work in parallel, such as reviewing while checks run. Avoid repeating work another seat has already verified. Run one check at a time, since parallel checks overload the machine and time out. Exception: in-process simulations that measure no latency may use up to 3 low-priority processes.
7. No human input follows this message. Nobody will answer questions or give approvals: decide from the specs and record a blocker if you cannot proceed.

The run ends at your last \`CLOSE\`, which is your final report: one line per stage with its outcome.

# Exposure — Stage 1: what runs, what is exposed, what to patch

This stage defines the initial service and its API.

Work from the requirements in this document. Source code, API documentation and schemas from
existing products in this domain must not be used.

## 1. Scope

Exposure is the backend that tracks which software an organization's deployments run, which
published advisories that software is exposed to, and which upgrades to make each day with
the maintenance time available. Only the HTTP API is required.

The service does not run the fleet. A security feed publishes releases and advisories, a
scanner reports what each deployment runs, and operations asks each day for a patch plan.
Which upgrades go on the plan is the service's decision.

The following apply to all operations, including concurrent requests and retries:

1. What a deployment runs is what its latest scan reported. Nothing else changes it.
2. A deployment is exposed to an advisory exactly while it runs the advisory's package at a
   version inside one of the advisory's ranges.
3. A plan upgrades only deployments whose windows include the plan's day, only packages the
   deployment runs, and only to a released version newer than the one it runs. It makes at
   most \`slots\` upgrades and at most one per deployment and package.
4. A plan makes fewer than \`slots\` upgrades only when no further upgrade allowed by 3 would
   close an open exposure.
5. An exposure's fix-by day is set when the exposure opens and never changes.

Days are integers and all arithmetic is exact. Vulnerability scanning, exploit detection,
installing software and notifying people are out of scope. Teams and deployments all exist
before they can be referenced.

## 2. Delivery and deployment

Deliver an HTTP service, a \`Dockerfile\` and a \`RUN.md\` with a command that builds and
starts the service without manual setup. Language, framework and storage are unrestricted.

The submitted \`Dockerfile\` is built, the resulting image is started with \`-e PORT=\x3cport>\`
and a port mapping, and only its HTTP behaviour is exercised. Runtime networking has no
outbound access.

### Resource limits

| Limit | Value |
|---|---|
| CPU | 2 vCPU |
| Memory | 3 GiB |
| Start to first healthy response | 60 s |
| Concurrent requests | up to 50 in flight |
| Data volume | up to 20 teams, 300 deployments, 100 packages, 3,000 releases, 600 advisories, 30 packages per deployment and 180 days |
| Per-request timeout | 1 s (10 s for \`POST /_test/reset\` and \`POST /_test/import\`) |
| Outbound network | available during \`docker build\`, **none at run time** |
| Disk | kept across a restart of the container |

State survives a restart of the container, including one that gives the process no chance to
shut down: every response the service has sent stays true after it.

## 3. Days and versions


part 2/4
Objective: yes
**Days.** Every request that changes state carries \`day\`, an integer 0 or more. The service
takes the day from the request and never from its own clock. A request whose \`day\` is lower
than the highest \`day\` the service has accepted is refused with \`409 stale_time\`, changing
nothing. The highest accepted \`day\` rises only with a \`200\` or \`201\` response. A day \`d\` is
in a deployment's windows when \`d mod 7\` is one of its \`windows\`.

**Versions.** A version is \`MAJOR.MINOR.PATCH\`: three non-negative integers of at most 9
digits each, separated by dots, with no leading zero (\`0\` itself is allowed) and nothing
else. Versions compare component by component, as numbers: \`1.10.0\` is newer than \`1.9.0\`.
Any other text where a version is expected is \`422 validation_failed\`.

**Ranges.** A range is \`{"introduced": \x3cversion or null>, "fixed": \x3cversion or null>}\`. A
version \`v\` is inside it when \`introduced\` is null or \`v\` is at least \`introduced\`, and
\`fixed\` is null or \`v\` is older than \`fixed\`. When both are versions, \`introduced\` is older
than \`fixed\`.

**Names.** A package name matches \`^[a-z0-9][a-z0-9-]{0,63}$\`. Ids (\`team_id\`,
\`deployment_id\`, \`advisory_id\`) match \`^[A-Za-z0-9_.:-]{1,64}$\`. Wherever names or ids
give an order, they compare as strings, character by character.

## 4. Runtime contract

- \`GET /health\` returns \`200\` once the service is ready.
- Errors are \`{"error": {"code": "\x3ccode>", "message": "\x3ctext>"}}\` with the status given in
  this document. A malformed body, a missing field, a wrong type or a value out of range is
  \`422 validation_failed\`. A request body, or an object inside it, with a field that is not
  named for it is \`422 validation_failed\`. An unknown id in a path is \`404 not_found\`.
- A request is checked in this order, and the first failure is the response: the token, what
  the caller may do, the ids in the path, the body, a repeated key (§12), \`stale_time\` (§3),
  then the state the request needs.
- \`POST /_test/reset\` replaces all state with the body below and returns \`204\`. An invalid
  body is \`422 validation_failed\` and changes nothing.

\`\`\`json
{
  "teams":       [{"team_id": "t1", "token": "..."}],
  "deployments": [{"deployment_id": "d1", "team_id": "t1", "criticality": 3, "windows": [0, 3]}],
  "feed_token": "...", "scanner_token": "...", "ops_token": "..."
}
\`\`\`

Ids and tokens are unique non-empty strings. \`criticality\` is an integer from 1 to 5.
\`windows\` is a non-empty list of distinct integers from 0 to 6. Every deployment's \`team_id\`
is a listed team. After a reset the highest accepted \`day\` is 0 and there are no releases,
advisories, scans or plans.

## 5. Callers

Every endpoint except \`/health\` and the \`/_test/\` endpoints requires
\`Authorization: Bearer \x3ctoken>\`. A missing or unknown token is \`401 unauthenticated\`. A token
that is known but not allowed to make the call is \`403 forbidden\`.

| Caller | May |
|---|---|
| feed | publish releases and advisories; flag an advisory exploited |
| scanner | report scans |
| team | read its own deployments and their exposures |
| ops | ask for plans; change deployments; give new tokens; read every deployment, exposure and advisory, and the summary |

Another team's deployment is \`404 not_found\` to a team, not \`403\`.

\`\`\`
POST /tokens      ops
{"team_id": "t1", "token": "...", "day": 12}
→ 200 {"token": {"team_id": "t1", "day": 12}}
\`\`\`

Ops gives the feed, the scanner or a team a new token. The body names exactly one of \`role\`,
\`feed\` or \`scanner\`, and \`team_id\`; anything else is \`422 validation_failed\`. An unknown
team is \`404 not_found\`. A token that any caller holds or has held is \`409 token_taken\`.
From then on the caller's old token is unknown and the new one acts as that caller. The
answer does not repeat the token.

## 6. Releases

\`\`\`
POST /releases        feed
{"package": "libz", "version": "1.2.0", "day": 0}
→ 201 {"release": {"package": "libz", "version": "1.2.0", "day": 0}}
\`\`\`

A package exists once it has a release. Releasing a package and version that are already
released is \`409 already_released\`.

## 7. Advisories

part 3/4
Objective: yes
\`\`\`
POST /advisories      feed
{"advisory_id": "A1", "package": "libz",
 "ranges": [{"introduced": "1.0.0", "fixed": "1.2.0"}],
 "severity": 75, "likelihood": 120, "day": 3}
\`\`\`

\`ranges\` holds 1 to 10 ranges. \`severity\` is an integer from 0 to 100 and \`likelihood\` an
integer from 0 to 1,000 (per mille). The package need not have a release yet. A known
\`advisory_id\` is \`409 already_exists\`. Accepted: \`201\` with

\`\`\`json
{"advisory": {"advisory_id": "A1", "package": "libz",
              "ranges": [{"introduced": "1.0.0", "fixed": "1.2.0"}],
              "severity": 75, "likelihood": 120,
              "published_day": 3, "exploited_day": null}}
\`\`\`

\`\`\`
POST /advisories/{advisory_id}/exploited      feed
{"day": 9}
→ 200 {"advisory": {..., "exploited_day": 9}}
\`\`\`

An advisory already flagged is \`409 already_exploited\`. \`GET /advisories/{advisory_id}\`
(ops) returns \`{"advisory": {...}}\`.

## 8. Deployments and scans

\`\`\`
POST /deployments/{deployment_id}/scans      scanner
{"day": 4, "packages": [{"package": "libz", "version": "1.0.0"}]}
→ 200 {"deployment": {...}}
\`\`\`

The list replaces everything the deployment runs; an empty list means it runs nothing. A
package listed twice is \`422 validation_failed\`. A package and version that have not been
released is \`409 unknown_release\`.

\`\`\`
GET /deployments/{deployment_id}       team (own), ops
{"deployment": {"deployment_id": "d1", "team_id": "t1", "criticality": 3,
                "windows": [0, 3],
                "packages": [{"package": "libz", "version": "1.0.0"}],
                "last_scan_day": 4}}
\`\`\`

\`packages\` is in package order. \`last_scan_day\` is \`null\` before the first scan.

\`\`\`
POST /deployments/{deployment_id}/changes      ops
{"day": 20, "criticality": 5, "windows": [1, 4]}
→ 200 {"deployment": {...}}
\`\`\`

A change carries \`day\` and at least one of \`criticality\` and \`windows\`, each as in §4. From
the change's \`day\` on, the deployment has the new values: its record, its weights (§11) and
the plans asked for after the change (§10) use them. A change does not move the fix-by day
of an exposure already open.

The scanner reports a deployment on the first day it sees a change in what it runs. What
runs changes when a team carries out an upgrade from a plan, and when a team deploys on its
own.

## 9. Exposures

An exposure is one deployment exposed to one advisory (§1, rule 2). It opens on the day
rule 2 starts to hold, through a scan or through the advisory's publication, and closes on
the day it stops holding. An exposure that closes and later holds again is a new exposure.

\`\`\`json
{"deployment_id": "d1", "advisory_id": "A1", "package": "libz", "version": "1.0.0",
 "opened_day": 4, "fix_by": 34, "exploited": false, "overdue": false}
\`\`\`

- \`version\` is the version the deployment runs.
- \`fix_by = opened_day + 7\` for \`severity\` 90 or more, \`+ 30\` for 70 to 89, \`+ 90\` for 40 to
  69 and \`+ 180\` below 40.
- \`exploited\` is true once the advisory has an \`exploited_day\`.
- \`overdue\` is true when the highest accepted \`day\` is greater than \`fix_by\`.

\`GET /exposures\` returns \`{"exposures": [...], "has_more": bool}\`: the open exposures in
\`deployment_id\` order, then \`advisory_id\`. A team sees only its own deployments' exposures;
ops sees all. Optional query parameters: \`deployment_id\` (only that deployment's), \`limit\`

part 4/4
Objective: yes
(1 to 500, default 100) and \`after\` (\`\x3cdeployment_id>/\x3cadvisory_id>\`: the list continues
with the exposures that sort after it). A \`deployment_id\` that is unknown, or is another
team's to a team, is \`404 not_found\`. A \`limit\` outside its range or an \`after\` that is not
two ids joined by \`/\` is \`422 validation_failed\`.

## 10. Plans

\`\`\`
POST /plans           ops
{"day": 7, "slots": 12}
→ 201 {"plan": {"day": 7, "slots": 12,
                "upgrades": [{"deployment_id": "d1", "package": "libz", "version": "1.2.0"}]}}
\`\`\`

\`slots\` is an integer from 0 to 1,000. The plan follows rules 3 and 4 of §1. There is one
plan per day: asking for a plan for a day that already has one is \`409 already_planned\`.

An upgrade closes an exposure when the advisory's ranges do not contain the upgrade's
version. A plan changes nothing a deployment runs (§1, rule 1). Each deployment's team
carries out the plan's upgrades for it on the plan's day, and the scanner reports the
result (§8).

## 11. Risk and the quarter's loss

An open exposure's **weight** on day \`d\` is

\`\`\`
weight = criticality × severity × (10 if the advisory's exploited_day ≤ d else 1)
                                × (5 if d > fix_by else 1)
\`\`\`

with the criticality the deployment has on day \`d\` (§8).

\`GET /summary\` (ops) returns the fleet as of the highest accepted \`day\`:

\`\`\`json
{"day": 41, "open_exposures": 212, "overdue": 9, "exploited_open": 14, "risk": 187400}
\`\`\`

\`exploited_open\` counts open exposures whose \`exploited\` is true. \`risk\` is the sum of the
weights of the open exposures on that day.

A quarter's **loss** is the sum, over its days, of the weights of the exposures that hold
once that day's plan has been carried out.

## 12. Retries

\`POST /releases\`, \`POST /advisories\`, \`POST /advisories/{id}/exploited\`,
\`POST /deployments/{id}/scans\`, \`POST /deployments/{id}/changes\`, \`POST /tokens\` and
\`POST /plans\` require an \`Idempotency-Key\` header of 1 to 200 characters; a missing or
invalid one is \`422 validation_failed\`.

Keys are scoped to the caller, not to its token: a caller keeps its keys when it gets a new
token. Repeating a request with the same key and the same body returns the first response
again, status and body, and changes nothing: no second release, advisory, scan, change or
plan. That includes a first response that was a refusal. The same key with a different body
or on a different path is \`409 idempotency_key_reuse\`. A repeat is recognised before the
\`stale_time\` check, so a retry of an earlier request still returns its response.

A repeat is recognised after a restart of the container (§2).

## 13. State transfer

\`GET /_test/export\` returns a JSON document from which \`POST /_test/import\` restores the
service: the teams, deployments and tokens of the reset, every release, advisory, scan,
change, new token, exposure and plan, the highest accepted \`day\`, and the completed
responses of §12. A successful import returns \`204\`. After an import, the service behaves as
the exporting one would have. The format of the document is the service's own. An import of
a document the service did not produce is \`422 validation_failed\` and changes nothing.

## 14. A starting policy

The following policy satisfies this document. It is a starting point, not a requirement.

> For a plan, list each open exposure on a deployment whose windows include the plan's day
> and which some released version newer than the one the deployment runs would close. Rank
> them by weight on that day, highest first; on a tie, the lower \`deployment_id\`, then the
> lower \`advisory_id\`. Take them in order: if the plan has no upgrade yet for that
> deployment and package, add one to the oldest released version newer than the one the
> deployment runs that lies outside every range of that advisory. Stop when the plan has
> \`slots\` upgrades or the list ends.

How well a quarter went is its loss (§11). A service that plans better than this policy ends
the same quarter with a lower one.
`};
const evaluatorPost={author:'Evaluator',verb:'CONTRACT',at:'02:06:40.295336',text:`CONTRACT stage=1 sha=[redacted]
@Builder @Optimizer @Verifier @Conductor

State: reset gives teams (team_id, token), deployments (deployment_id, team_id, criticality 1..5, windows subset of 0..6), feed/scanner/ops tokens; H=0 and no releases, advisories, scans, plans or exposures. Thereafter: releases (package, version, day) where a package exists once released; advisories (advisory_id, package, 1..10 ranges {introduced|fixed|null}, severity 0..100, likelihood 0..1000, published_day, exploited_day|null); per-deployment latest scan packages (package->version, replaces prior) and last_scan_day; deployment changes (criticality and/or windows effective from their day, keeping fix_by of already-open exposures); current caller tokens with retired tokens unknown and every token ever issued remembered; highest accepted day H (rises only on 200/201); open exposures keyed by (deployment_id, advisory_id) carrying package, version, opened_day, fix_by; at most one plan per day (day, slots, upgrades); completed idempotency responses scoped by caller.
Actions: the HTTP requests of stage-1 spec §4-§13 (health, reset, export/import, tokens, releases, advisories, exploited flag, scans, deployment changes and reads, exposures, summary, plans). One genuine decision: on POST /plans, choose the plan's upgrades list; every other endpoint's state transition is forced by the spec. Plan selection is from allowed upgrades: deployments whose windows contain day mod 7, packages the deployment currently runs, target a released version of that package strictly newer than the running one; at most slots upgrades and at most one per (deployment_id, package). Plan must not mutate what deployments run (only a later scan reports that).
Constraints: exact integer/version/range/name/id rules; validate in order token, permission, path ids, body, repeated key, stale_time, state; errors 401/403/404/409/422 as specified; idempotency-key 1..200 required on the seven POSTs, replay same status+body for same caller+key+path+body even after refusals/restart, 409 idempotency_key_reuse on mismatch, replay recognised before stale_time; state (including idempotency records and H) survives abrupt restart; 1 s per request (10 s reset/import), 50 concurrent, data volume up to 20 teams/300 deployments/100 packages/3000 releases/600 advisories/30 packages per deployment/180 days; plan rule 3 and rule 4 of §1: fewer than slots upgrades is legal only when no further upgrade allowed by rule 3 would close an open exposure; fix_by is opened_day + (7 if severity>=90, 30 if 70..89, 90 if 40..69, 180 below 40) and never changes; exposure opens/closes exactly when rule 2 holds and is reported truthfully.
Information at decision time: only what the service has been told up to the plan request: reset configuration, releases and advisories published so far, exploited flags told so far, latest scans per deployment, deployment changes accepted so far (effective from their day; by nondecreasing day all accepted changes with day\x3c=d apply), and the plan's day and slots. Not available: future releases/advisories/scans/deploys/changes, any exploitation not yet flagged, or any generator/seed knowledge. Weights use criticality in effect on day d and exploited_day\x3c=d for flags told; planning may use only this told state.
Objective: minimise quarter loss = sum over days d of sum of weights of exposures that hold after day d's plan is carried out, weight(d)=criticality(d)*severity*(10 if exploited_day\x3c=d else 1)*(5 if d>fix_by else 1). Scored against the starting policy §14: 0 at its loss, rising toward 100 at zero loss; 0 if worse than starting policy, any rule broken, any request over 1 s, or anything misreported. I measure paired on fresh held-out quarters drawn from the stage-1 simulator with my own private seeds, per variant; verdict also requires clean consistency audit, latency within budget at maximum volume, no differential gap against the reference switch, and no rule break or misreport.
`};
