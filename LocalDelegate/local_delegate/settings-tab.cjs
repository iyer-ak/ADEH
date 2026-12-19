function localDelegateComponents(React,request) {
  const h=React.createElement, {useState,useEffect,useRef}=React;
  const main="var(--vscode-button-background,#376cd7)", onMain="var(--vscode-button-foreground,white)";
  const border="1px solid var(--vscode-panel-border,#8885)";
  const flex={display:"flex",gap:8,alignItems:"center",flexWrap:"wrap"};
  const muted={fontSize:"0.93em",opacity:.78,lineHeight:1.45};
  const field={boxSizing:"border-box",width:"100%",minWidth:0,font:"inherit",color:"var(--vscode-input-foreground,inherit)",background:"var(--vscode-input-background,transparent)",border:"1px solid var(--vscode-input-border,#8888)",padding:"5px 7px",borderRadius:4};
  const button=(title,click,off=false,primary=false)=>h("button",{type:"button",disabled:off,onClick:click,style:{
    font:"inherit",border:primary?"1px solid transparent":border,borderRadius:4,padding:"6px 10px",cursor:off?"default":"pointer",opacity:off?.55:1,
    background:primary?main:"transparent",color:primary?onMain:"inherit"
  }},title);
  function Icon({className}){
    return h("svg",{className,width:16,height:16,viewBox:"0 0 24 24",fill:"none",stroke:"currentColor",strokeWidth:1.8,strokeLinecap:"round","aria-label":"Local Delegate"},
      h("rect",{x:3,y:3,width:18,height:13,rx:2}),h("path",{d:"M5 10h3l2-4 4 7 2-3h3M12 16v5m-5 0h10"}));
  }
  function Link({open}){
    return h("div",{style:{padding:"0 16px 10px"}},button("Local Delegate settings",open));
  }
  const groups=[
    ["Act supervision",[
      ["max_handbacks","Automatic handbacks"],["act_turns","Tool calls per attempt"],["repeat_limit","Failed tool calls"],
      ["cycle_limit","Repeated cycles"],["cycle_length","Longest cycle (calls)"],["stall_s","Minimum stall time (s)"],["active_s","Minimum task time (s)"],
      ["stall_turns","Stall window (turns)"],["active_turns","Task budget (turns)"]
    ],"Each time window uses the larger of its minimum and the number of turns multiplied by the estimated turn time. Changes apply to new plans."],
    ["Timing and evaluation",[
      ["startup_s","Endpoint check timeout (s)"],["deadline_s","Generation deadline (s)"],["min_budget_s","Minimum budget (s)"],
      ["overhead_s","Timing allowance (s)"],["budget_scale","Time multiplier"],["evaluation_tokens","Tokens per evaluation check"]
    ],"The generation deadline caps the calculated budget. New profiles use the full deadline until timing data is available."],
    ["Routing and learning",[
      ["interview_min","Required passes out of 4"],["history_window","Recent samples"],["min_trials","Minimum graded trials"],
      ["min_success","Minimum score (0 to 1)"],["cooldown_hours","Cooldown (hours)"],["max_tokens","Candidate output tokens"],["input_bytes","Candidate input bytes"]
    ],"Only verified outcomes affect the success score. Timeouts do not count as incorrect answers."],
    ["Runtime",[
      ["context","Candidate context limit"]
    ],"This limit applies to delegated candidates. Configure the running server separately."]
  ];

  function Panel({renderSectionHeader}){
    const [data,setData]=useState(null),[draft,setDraft]=useState({}),[busy,setBusy]=useState("Loading settings…");
    const [note,setNote]=useState(""),[error,setError]=useState(""),[dirty,setDirty]=useState(false);
    const serial=useRef(0);
    const change=(k,v)=>{setDraft(prev=>({...prev,[k]:v}));setDirty(true);setNote("");setError("");};
    async function send(op){
      const ticket=++serial.current;
      setError("");setNote("");
      try{
        const msg={op};
        if(op!=="load"){
          const values={...draft};
          for(const [key,[min,max]] of Object.entries(data.bounds)){
            const n=Number(values[key]);
            if(String(values[key]).trim()===""||!Number.isFinite(n)||n<min||n>max||
              (!["budget_scale","min_success"].includes(key)&&!Number.isInteger(n))){
              const label=groups.flatMap(g=>g[1]).find(f=>f[0]===key)?.[1]||key;
              throw Error(label+" must be between "+min+" and "+max+".");
            }
            values[key]=n;
          }
          Object.assign(msg,{values,revision:data.revision,selected:data.selected});
        }
        setBusy(op==="save"?"Saving changes…":op==="load"?"Loading settings…":"Starting evaluation…");
        let reply=await request(msg);
        while(reply.id&&ticket===serial.current){
          setBusy(reply.step?"Evaluating · check "+reply.step+" of 4":"Checking Act endpoint…");
          await new Promise(resolve=>setTimeout(resolve,750));
          if(ticket!==serial.current)return;
          reply=await request({op:"poll",id:reply.id});
        }
        if(ticket!==serial.current)return;
        if(reply.error)throw Error(reply.error);
        if(!reply.data)throw Error("Restart Android Studio to load the Local Delegate bridge.");
        const result=reply.data;
        setData(result);setDraft(result.values);
        const unsaved=op==="evaluate"&&dirty;
        setDirty(unsaved);
        if(op==="save")setNote("Settings saved.");
        if(op==="evaluate")setNote("Evaluation complete. "+(unsaved?"Save to apply your edited settings.":"Results recorded."));
      } catch(e){if(ticket===serial.current)setError(e.message||"Could not load settings.");}
      finally{if(ticket===serial.current)setBusy("");}
    }
    useEffect(()=>{send("load");return ()=>{serial.current++;};},[]);
    const toggle=(label,value,onChange)=>h("label",{style:{...flex,padding:"5px 0",cursor:"pointer"}},
      h("input",{type:"checkbox",checked:!!value,disabled:!!busy,onChange:e=>onChange(e.target.checked),style:{accentColor:main,margin:0}}),label);
    const row=([key,label])=>{
      const bounds=data.bounds[key];
      return h("label",{key,style:{display:"grid",gridTemplateColumns:"minmax(0,1fr) minmax(70px,32%)",gap:8,alignItems:"center",margin:"9px 0"}},
        h("span",null,label),
        h("input",{"aria-label":label,style:field,disabled:!!busy,type:bounds?"number":"text",min:bounds?.[0],max:bounds?.[1],
          title:bounds?bounds.join(" – "):label,step:["budget_scale","min_success"].includes(key)?"any":1,value:draft[key]??"",onChange:e=>change(key,e.target.value)}));
    };
    const p=data?.profile, checks=p?.interview||[];
    const metric=(name,value)=>h("div",{style:{flex:"1 0 70px"}},h("div",{style:muted},name),h("strong",null,value??"—"));
    return h("div",{style:{minWidth:0}},renderSectionHeader?.("local-delegate"),
      h("div",{style:{padding:"4px 14px 26px",lineHeight:1.4,overflowWrap:"anywhere"}},
        data&&h("div",null,
          h("div",{style:muted},"Selected Act model"),
          h("strong",{title:data.selected||""},data.selected?.split(/[\\/]/).pop()||"No local GGUF selected"),
          data.endpoint&&h("div",{style:muted},"Act endpoint · "+data.endpoint),
          data.changed&&h("div",{style:muted},"Save settings to use this model and endpoint in Local Delegate."),
          data.problem&&h("div",{role:"alert",style:{marginTop:6}},data.problem),
          h("div",{style:{...flex,margin:"12px 0"}},button("Run model evaluation",()=>send("evaluate"),!!busy||!!data.problem,true)),
          p&&!error&&h("div",{style:{border,borderRadius:6,padding:10,marginBottom:12}},
            h("div",{style:{...flex,justifyContent:"space-between"}},
              h("strong",null,checks.length===4?checks.filter(x=>x==="pass").length+" / 4 checks passed":"Not evaluated"),
              p.connection_s!=null&&h("span",{style:muted},p.connection_s+" s endpoint check")),
            h("div",{style:{...flex,marginTop:8}},metric("Prompt tok/s",p.evaluation_prompt_tps??p.prompt_tps),metric("Output tok/s",p.evaluation_decode_tps??p.decode_tps)),
            h("div",{style:muted},p.connection_s!=null?"Latest evaluation":"Rolling rates · "+p.speed_samples+" samples"),
            p.evaluated_at&&h("div",{style:muted},"Last completed · "+new Date(p.evaluated_at*1000).toLocaleString()),
            checks.length===4&&h("details",{style:{marginTop:8}},h("summary",{style:{cursor:"pointer"}},"Check results"),
              ...checks.map((state,i)=>h("div",{key:i,style:{...flex,justifyContent:"space-between"}},["Deduplication","Clamping","Filtering","Python repair"][i],h("strong",null,state))))),
          toggle("Enable local delegation",draft.enabled,v=>change("enabled",v)),
          toggle("Automatic Plan and Act switching",draft.auto_switch,v=>change("auto_switch",v))),
        h("div",{style:{position:"sticky",top:0,zIndex:2,padding:"9px 0",background:"var(--vscode-sideBar-background,var(--vscode-editor-background,Canvas))",borderBottom:border}},
          h("div",{style:flex},data&&button("Save settings",()=>send("save"),!!busy||(!dirty&&!data.changed),true),button(dirty?"Discard edits":"Reload",()=>send("load"),!!busy)),
          h("div",{role:error?"alert":"status",style:{marginTop:4,color:error?"var(--vscode-errorForeground,#c54e45)":"inherit"}},error||busy||note||(dirty?"Unsaved changes":""))),
        data&&groups.map(([title,fields,help],i)=>h("details",{key:title,open:i===0||undefined,style:{borderBottom:border,padding:"12px 0"}},
          h("summary",{style:{fontWeight:600,cursor:"pointer"}},title),
          ...fields.map(row),h("div",{style:muted},help),
          i===2&&h("div",{style:{marginTop:10}},h("strong",null,"Eligible tasks"),...data.kinds.map(k=>h("div",{key:k},toggle(k[0].toUpperCase()+k.slice(1),draft.categories.includes(k),v=>change("categories",v?[...draft.categories,k]:draft.categories.filter(x=>x!==k)))))))),
        data&&h("p",{style:muted},"The model and endpoint follow API Configuration → Act Mode. Local Delegate never starts a server. Evaluation uses the values shown here. Save settings to apply edits.")));
  }
  return {Panel,Icon,Link};
}
module.exports=localDelegateComponents;

