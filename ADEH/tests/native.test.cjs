const assert = require('node:assert/strict');
const create = require('../local_delegate/native.cjs');
const wait = () => new Promise(resolve=>setImmediate(resolve));

(async()=>{
  const plan="a".repeat(24), feedback=[], requests=[];
  let s={sessionId:"s",mode:"plan",sdkHost:{},isRunning:false};
  const controller={
    sessions:{getActiveSession:()=>s},turnStateTracker:{currentPhase:"completed"},
    task:{messageStateHandler:{getClineMessages:()=>feedback}},
    stateManager:{getGlobalSettingsKey:()=>true},
    mode:{async rebuildSessionForMode(mode,options){
      assert(await native.validate(controller,mode,options));
      s={...s,mode};
      return true;
    }}
  };
  const native=create(async packet=>{
    requests.push(packet);
    return packet.op==="review" ? {mode:"plan",remaining:2} : {mode:"act",turn_s:1};
  });
  const approve=()=>native.validate(controller,"act",{ldApproved:"summary\nLD-PLAN "+plan});
  native.idle(controller);await wait();
  assert.equal(requests.length,0);
  assert(await approve());s={...s,mode:"act"};
  native.idle(controller); native.idle(controller);await wait();
  assert.equal(s.mode,"plan");
  feedback.push({type:"say",say:"plan_completion_result",text:"Repair\nLD-RETURN "+plan});
  native.idle(controller);await wait();
  assert.equal(s.mode,"act");
  assert.deepEqual(requests.map(x=>x.op),["approve","review","return"]);
  native.idle(controller);native.cancel(controller);await wait();
  assert.equal(requests.length,3);
  s={...s,mode:"plan"};await approve();
  s={...s,mode:"act",sessionId:"other"};native.idle(controller);await wait();
  assert.equal(requests.length,4);
  let aborts=0;
  const clock=create(async packet=>packet.op==="approve"?{mode:"act",turn_s:0.02}:{mode:"plan",remaining:1});
  const start=async()=>{
    s={sessionId:"timed",mode:"plan",isRunning:false,sdkHost:{abort:async()=>{aborts++}}};
    await clock.validate(controller,"act",{ldApproved:"LD-PLAN "+plan});
    s={...s,mode:"act",isRunning:true};
    controller.turnStateTracker.currentPhase="streaming";
    clock.event(controller,{type:"agent_event",payload:{sessionId:s.sessionId,event:{type:"iteration_start"}}});
  };
  await start();
  clock.clearTimer(controller);
  await new Promise(r=>setTimeout(r,50));
  assert.equal(aborts,0);
  await start();
  await new Promise(r=>setTimeout(r,50));
  assert.equal(aborts,1);
  console.log("PASS generation watchdog and tool exclusion");
  console.log("PASS native approval, single review, handback, cancellation and session isolation");
})().catch(e=>{console.error(e);process.exitCode=1});

