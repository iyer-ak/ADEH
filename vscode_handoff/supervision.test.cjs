const assert=require('node:assert/strict');
const create=require('./supervision.cjs');

async function main(){
  const calls=[], sent=[];
  const brief={aim:'Add greeting',design:'Pure function',requirements:['Trim'],steps:['Implement'],checks:['test']};
  const adapter=create(async p=>{
    calls.push(p);
    if(p.op==='reserve')return {reserved:true};
    if(p.op==='approve'||p.op==='return')return {mode:'act',turn_s:60,brief};
    if(p.op==='review')return {mode:'plan',reason:'worker ended',passed:0,total:1,remaining:1};
    return {closed:true};
  });
  let s={sessionId:'task',mode:'plan',isRunning:false,sdkHost:{}};
  let messages=[{type:'say',say:'plan_completion_result',text:'Plan\nLD-PLAN abcdef0123456789abcdef01'}];
  const settings={hooksEnabled:true,planActSeparateModelsSetting:true};
  const c={options:{sessions:{getActiveSession:()=>s},stateManager:{getGlobalSettingsKey:k=>settings[k]},
    getTask:()=>({messageStateHandler:{getClineMessages:()=>messages}}),getTurnPhase:()=> 'completed'},
    rebuildSessionForMode:async(mode,options)=>{sent.push({mode,options});return true;}};
  adapter.observe({toolCall:{toolName:'cline-local__act_plan'},snapshot:{conversationId:'task'},
    result:{output:JSON.stringify({ld_proposal:'abcdef0123456789abcdef01'})}});
  const prepared=await adapter.prepare(c,'act',{});
  assert.equal(prepared.__compactHandoff,true);
  assert.match(prepared.userContinuationPrompt,/Pure function/);
  s={...s,mode:'act'};
  adapter.idle(c); await new Promise(r=>setImmediate(r));
  assert.equal(sent[0].mode,'plan');
  s={...s,mode:'plan'};
  messages=[{type:'say',say:'plan_completion_result',text:'Fix edge case\nLD-RETURN abcdef0123456789abcdef01'}];
  adapter.idle(c); await new Promise(r=>setImmediate(r));
  assert.equal(sent[1].mode,'act');
  assert.equal(sent[1].options.__adehResume,true);
  assert.match(sent[1].options.userContinuationPrompt,/Fix edge case/);
  assert.deepEqual(calls.map(c=>c.op),['reserve','approve','review','return']);
  adapter.cancel(c);
  settings.hooksEnabled=false;
  messages=[{type:'say',say:'plan_completion_result',text:'LD-PLAN abcdef0123456789abcdef01'}];
  assert.match(await adapter.prepare(c,'act',{}),/separate Plan and Act/);
  console.log('VS Code supervision transition tests passed');
}
main().catch(e=>{console.error(e);process.exitCode=1;});
