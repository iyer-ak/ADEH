// Local Delegate settings. Uses the existing JetBrains unary transport.
function createSettingsHost(argv) {
  const sessions = new WeakMap();
  const {spawn} = require("node:child_process");
  const {randomUUID} = require("node:crypto");

  function start(packet, job, done) {
    const child=spawn(argv[0],argv.slice(1),{windowsHide:true,stdio:["pipe","pipe","ignore"]});
    let rest="",result=null,finished=false;
    const finish=value=>{
      if(finished)return;
      finished=true;
      job.result=value;
      done(value);
    };
    child.stdout.setEncoding("utf8");
    child.stdout.on("data",chunk=>{
      rest+=chunk;
      const lines=rest.split("\n");
      rest=lines.pop();
      for(const line of lines){
        try {
          const msg=JSON.parse(line);
          if(msg.step)job.step=msg.step;
          else if(msg.data||msg.error)result=msg;
        } catch {}
      }
    });
    child.on("error",()=>finish({error:"Unable to start Local Delegate. Check the Python installation."}));
    child.on("close",()=>finish(result||{error:"The Local Delegate worker exited without a result."}));
    child.stdin.on("error",()=>{});
    child.stdin.end(JSON.stringify(packet));
  }

  return async function settingsRpc(controller,body){
    try{
      if(typeof body!=="string"||body.length>16384) throw Error("Invalid request");
      const msg=JSON.parse(body);
      const job=sessions.get(controller);
      if(msg.op==="poll"){
        if(!job||job.id!==msg.id)return {error:"Evaluation expired. Reload to see saved results."};
        return job.result||{id:job.id,step:job.step};
      }
      if(!["load","save","evaluate"].includes(msg.op))throw Error("Unknown operation");
      const api=controller.stateManager.getApiConfiguration();
      const act={provider:api.actModeApiProvider,model:api.actModeOpenAiModelId||api.openAiModelId,endpoint:api.openAiBaseUrl,apiKey:msg.op==="evaluate"?api.openAiApiKey:undefined};
      if(job&&!job.result){
        if(msg.op==="load"&&job.model===act.model&&job.endpoint===act.endpoint)return {id:job.id,step:job.step};
        return {error:"An evaluation is already running."};
      }
      const packet={op:msg.op,revision:msg.revision,values:msg.values,selected:msg.selected,act};
      if(msg.op==="evaluate"){
        const current={id:randomUUID(),step:0,model:act.model,endpoint:act.endpoint};
        sessions.set(controller,current);
        start(packet,current,()=>{});
        return {id:current.id,step:0};
      }
      return await new Promise(resolve=>start(packet,{},resolve));
    } catch {return {error:"Cline could not open the Local Delegate settings bridge."};}
  };
}
module.exports=createSettingsHost;

