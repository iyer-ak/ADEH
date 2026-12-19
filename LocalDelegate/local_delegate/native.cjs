// Local Delegate native adapter. No provider access or tool approval changes.
function createLocalDelegate(call) {
  const tasks = new WeakMap();
  const session = c => c.sessions.getActiveSession();
  const mode = (c, s) => s.mode || c.stateManager.getGlobalSettingsKey("mode");
  const valid = (c,s) => !!s && session(c)===s && !s.isRunning &&
    !s.queuedPromptCount && !("isCloud" in s.sdkHost) &&
    c.stateManager.getGlobalSettingsKey("hooksEnabled")!==false &&
    c.stateManager.getGlobalSettingsKey("planActSeparateModelsSetting")===true;
  const last = c => [...(c.task?.messageStateHandler.getClineMessages() || [])]
    .reverse().find(m=>m.type==="say" && ["plan_completion_result","completion_result"].includes(m.say));
  function cancel(c) {
    clearTimeout(tasks.get(c)?.timer);
    tasks.delete(c);
  }
  async function validate(c, target, options) {
    const s=session(c);
    if (options.ldState) {
      return tasks.get(c)===options.ldState && valid(c,s) && s===options.ldSource &&
        s.sessionId===options.ldState.session && mode(c,s)!==target;
    }
    if (!options.ldApproved) return true;
    const id = options.ldApproved.match(/(?:^|\n)LD-PLAN ([a-f0-9]{24})\s*$/)?.[1];
    if (!id || !valid(c,s) || target!=="act" || mode(c,s)!=="plan") return true;
    const state={session:s.sessionId,plan:id};
    tasks.set(c,state);
    const result=await call({op:"approve",session:s.sessionId,plan:id});
    if (tasks.get(c)!==state || !valid(c,s)) return false;
    if (result.mode!=="act") {cancel(c);return true;}
    state.turn=result.turn_s;
    options.ldText="Local Delegate: approved plan "+id+" is enrolled. Implement its approved steps with normal permissions. Do not call act_begin again.";
    return true;
  }
  async function resume(c,s,state,phase) {
    if (!valid(c,s) || tasks.get(c)!==state || state.session!==s.sessionId) return;
    const act=mode(c,s)==="act";
    const completed=["awaiting_followup","completed"].includes(phase);
    let op="review";
    if (!act) {
      const m=last(c);
      if (!completed || !m || m.partial || m.say!=="plan_completion_result" || m===state.lastPlan) return;
      const end=m.text?.trim().split(/\r?\n/).pop();
      op=end==="LD-RETURN "+state.plan ? "return" : "finish";
    }
    const result=await call({plan:state.plan,session:s.sessionId,op,completed,timeout:!!state.timeout});
    if (!valid(c,s) || tasks.get(c)!==state || c.turnStateTracker.currentPhase!==phase) return;
    if (result.mode!==(act?"plan":"act")) {cancel(c);return;}
    state.timeout=false;
    state.lastPlan=last(c);
    const prompt=act
      ? "Local Delegate automatic Plan review for "+state.plan+". Trigger: "+result.reason+
        ". Observed "+result.passed+"/"+result.total+" checks passing. Review the existing conversation and evidence. Do not change scope. "+
        (result.remaining>0 ? "For another repair, give specific corrective instructions and end with an exact line LD-RETURN "+state.plan+". Otherwise report completion or blocker without that line."
          : "Automatic handback limit reached. Report the result or blocker and stop.")
      : "Local Delegate: continue approved plan "+state.plan+" using the preceding frontier guidance. Monitoring resumed. Do not call act_begin. Respect existing approvals.";
    const sent=await c.mode.rebuildSessionForMode(result.mode,{
      autoContinue:true,ldState:state,ldSource:s,ldText:prompt
    });
    if (!sent && tasks.get(c)===state) cancel(c);
  }
  function idle(c) {
    const state=tasks.get(c), s=session(c);
    if (!state || !s || state.pending===s || s.sessionId!==state.session) return;
    clearTimeout(state.timer);
    state.pending=s;
    const phase=c.turnStateTracker.currentPhase;
    setImmediate(()=>resume(c,s,state,phase).catch(()=>{if(tasks.get(c)===state)cancel(c);}));
  }
  function event(c,e) {
    const state=tasks.get(c),s=session(c);
    if (!state || !s || e?.payload?.sessionId!==state.session || s.sessionId!==state.session ||
        mode(c,s)!=="act" || e.type!=="agent_event") return;
    const a=e.payload.event;
    if (!a || a.parentAgentId) return;
    if (a.type==="iteration_start") {
      clearTimeout(state.timer);
      state.timer=setTimeout(async()=>{
        if (tasks.get(c)!==state || session(c)!==s || !s.isRunning || s.queuedPromptCount ||
            c.turnStateTracker.currentPhase!=="streaming") return;
        state.timeout=true;
        try { await s.sdkHost.abort(s.sessionId); } catch {cancel(c);}
      },state.turn*1000);
      state.timer.unref?.();
    } else if (["tool","iteration_end","done","error"].includes(a.type) || a.contentType==="tool") {
      clearTimeout(state.timer);
    }
  }
  function clearTimer(c){clearTimeout(tasks.get(c)?.timer);}
  return {validate,cancel,idle,event,clearTimer};
}
module.exports=createLocalDelegate;

