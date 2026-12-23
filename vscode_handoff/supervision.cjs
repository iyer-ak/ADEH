// VS Code Cline mode controller integration. All decisions are made by ADEH.
function createVsCodeSupervision(call) {
  const tasks=new WeakMap();
  const proposals=new Map();
  function observe(o){
    const name=o?.toolCall?.toolName||'', value=o?.result?.output??'';
    const output=(typeof value==='string'?value:JSON.stringify(value)).split(String.fromCharCode(92)).join('');
    if(!(name.includes('act_plan')||name.toLowerCase().includes('mcp'))||o?.result?.isError)return;
    const id=output.match(/"ld_proposal"\s*:\s*"([a-f0-9]{24})"/)?.[1];
    const task=o?.snapshot?.conversationId??o?.snapshot?.runId??o?.snapshot?.agentId;
    if(id&&task){proposals.set(id,task);if(proposals.size>100)proposals.delete(proposals.keys().next().value);}
  }
  const session=c=>c.options.sessions.getActiveSession();
  const mode=(c,s)=>s?.mode||c.options.stateManager.getGlobalSettingsKey('mode');
  const valid=(c,s)=>!!s&&session(c)===s&&!s.isRunning&&!s.queuedPromptCount&&
    !("isCloud" in s.sdkHost)&&c.options.stateManager.getGlobalSettingsKey('hooksEnabled')!==false&&
    c.options.stateManager.getGlobalSettingsKey('planActSeparateModelsSetting')===true;
  const last=c=>[...(c.options.getTask()?.messageStateHandler.getClineMessages()||[])]
    .reverse().find(m=>m.type==='say'&&['plan_completion_result','completion_result'].includes(m.say));
  function cancel(c){clearTimeout(tasks.get(c)?.timer);tasks.delete(c);}
  function prompt(id,brief,extra){
    return 'ADEH approved milestone '+id+'. Implement the following brief with normal Cline permissions. '+
      'Monitoring is active. Do not call act_begin. Run each check exactly as written.\n\n'+
      JSON.stringify(brief,null,2)+(extra?'\n\nAdditional approved corrections:\n'+extra:'');
  }
  async function prepare(c,target,r){
    const s=session(c);
    if(r.__adehResume)return r;
    if(target!=='act'||mode(c,s)!=='plan')return null;
    const m=last(c), id=m?.say==='plan_completion_result'&&!m.partial&&
      m.text?.match(/(?:^|\n)LD-PLAN ([a-f0-9]{24})\s*$/)?.[1];
    if(!id)return null;
    if(!valid(c,s))return 'Enable separate Plan and Act models and Cline hooks, then retry.';
    const observed=proposals.get(id), task=c.options.getTask()?.taskId;
    if(observed&&observed!==s.sessionId&&observed!==task)return 'The Plan tool result belongs to a different Cline session. Run act_plan again in this task.';
    if(observed&&(observed===s.sessionId||observed===task)){
      const bound=await call({op:'reserve',session:s.sessionId,plan:id});
      if(!bound.reserved)return bound.error||'Could not bind the observed Plan result.';
      proposals.delete(id);
    }
    const result=await call({op:'approve',session:s.sessionId,plan:id});
    if(result.manual)return null;
    if(!valid(c,s)||result.mode!=='act'||!result.brief)return result.error||'ADEH could not enroll the plan. Create a new plan and retry.';
    cancel(c);
    tasks.set(c,{session:s.sessionId,plan:id,turn:result.turn_s,brief:result.brief});
    return {...r,__adeh:true,__compactHandoff:true,autoContinue:true,
      userContinuationPrompt:prompt(id,result.brief,r.userContinuationPrompt)};
  }
  async function resume(c,s,state,phase){
    if(!valid(c,s)||tasks.get(c)!==state||state.session!==s.sessionId)return;
    const act=mode(c,s)==='act', completed=['awaiting_followup','completed'].includes(phase);
    let op='review', guidance;
    if(!act){
      const m=last(c);
      if(!completed||!m||m.partial||m.say!=='plan_completion_result'||m===state.lastPlan)return;
      guidance=m.text;
      op=guidance?.trim().split(/\r?\n/).pop()==='LD-RETURN '+state.plan?'return':'finish';
    }
    const result=await call({op,session:s.sessionId,plan:state.plan,completed,timeout:!!state.timeout});
    if(!valid(c,s)||tasks.get(c)!==state||c.options.getTurnPhase()!==phase)return;
    if(result.mode!==(act?'plan':'act')){cancel(c);return;}
    state.timeout=false;
    state.lastPlan=last(c);
    if(result.brief)state.brief=result.brief;
    const message=act
      ? 'ADEH Plan review for '+state.plan+'. Trigger: '+result.reason+'. '+
        result.passed+'/'+result.total+' checks passed. Review the evidence within the approved scope. '+
        (result.remaining>0?'For an in-scope repair, give specific corrections and end with an exact line LD-RETURN '+state.plan+'.':'Handback limit reached. Report completion or blocker.')
      : prompt(state.plan,state.brief,guidance);
    const sent=await c.rebuildSessionForMode(result.mode,{autoContinue:true,__adeh:true,
      __adehResume:!act,__compactHandoff:!act,userContinuationPrompt:message});
    if(!sent&&tasks.get(c)===state)cancel(c);
  }
  function idle(c){
    if(!c)return;
    const state=tasks.get(c),s=session(c);
    if(!state||!s||state.pending===s||state.session!==s.sessionId)return;
    clearTimeout(state.timer);state.pending=s;
    const phase=c.options.getTurnPhase();
    setImmediate(()=>resume(c,s,state,phase).catch(()=>{if(tasks.get(c)===state)cancel(c);}));
  }
  function event(c,e){
    if(!c)return;
    const state=tasks.get(c),s=session(c);
    if(!state||!s||e?.payload?.sessionId!==state.session||s.sessionId!==state.session||
      mode(c,s)!=='act'||e.type!=='agent_event')return;
    const a=e.payload.event;
    if(!a||a.parentAgentId)return;
    if(a.type==='iteration_start'){
      clearTimeout(state.timer);
      state.timer=setTimeout(async()=>{
        if(tasks.get(c)!==state||session(c)!==s||!s.isRunning||s.queuedPromptCount||c.options.getTurnPhase()!=='streaming')return;
        state.timeout=true;
        try{await s.sdkHost.abort(s.sessionId);}catch{cancel(c);}
      },state.turn*1000);
      state.timer.unref?.();
    }else if(['tool','iteration_end','done','error'].includes(a.type)||a.contentType==='tool')clearTimeout(state.timer);
  }
  return {prepare,cancel,idle,event,observe};
}
if(typeof module!=='undefined')module.exports=createVsCodeSupervision;
