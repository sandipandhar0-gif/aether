/* Shows AETHER replies with headings, lists, bold text and code boxes.
   Builds DOM nodes only (never innerHTML), so reply text cannot run as HTML. */
function copyText(text){
  if(navigator.clipboard&&window.isSecureContext)return navigator.clipboard.writeText(text);
  const t=document.createElement('textarea');t.value=text;t.style.cssText='position:fixed;opacity:0';
  document.body.appendChild(t);t.select();const ok=document.execCommand('copy');t.remove();
  return ok?Promise.resolve():Promise.reject();
}
function addInline(node,text){
  text.split(/(`[^`\n]+`|\*\*[^\n]+?\*\*)/).forEach(part=>{
    if(!part)return;
    let tag=null,body=part;
    if(/^`[^`]+`$/.test(part)){tag='code';body=part.slice(1,-1);}
    else if(/^\*\*.+\*\*$/.test(part)){tag='strong';body=part.slice(2,-2);}
    if(!tag){node.append(body);return;}
    const el=document.createElement(tag);el.textContent=body;node.append(el);
  });
}
function codeBox(code,lang){
  const box=document.createElement('div');box.className='code-box';
  const head=document.createElement('div');head.className='code-head';
  const name=document.createElement('span');name.textContent=lang||'code';
  const btn=document.createElement('button');btn.type='button';btn.textContent='Copy code';
  btn.addEventListener('click',()=>copyText(code).then(()=>btn.textContent='Copied',()=>btn.textContent='Copy failed')
    .finally(()=>setTimeout(()=>btn.textContent='Copy code',1500)));
  const pre=document.createElement('pre');pre.textContent=code;
  head.append(name,btn);box.append(head,pre);return box;
}
function renderRich(el,text){
  text=String(text??'');el.dataset.raw=text;el.textContent='';el.classList.add('rich');
  const lines=text.split('\n');let para=[],list=null;
  const flush=()=>{if(!para.length)return;const p=document.createElement('p');addInline(p,para.join('\n'));el.append(p);para=[];};
  for(let i=0;i<lines.length;i++){
    const line=lines[i];let m;
    if((m=line.match(/^\s*```\s*([\w+#-]*)\s*$/))){
      flush();list=null;const code=[];
      while(++i<lines.length&&!/^\s*```\s*$/.test(lines[i]))code.push(lines[i]);
      el.append(codeBox(code.join('\n'),m[1]));
    }else if((m=line.match(/^#{1,4}\s+(.*)$/))){
      flush();list=null;const h=document.createElement('h4');addInline(h,m[1]);el.append(h);
    }else if((m=line.match(/^\s*(?:([-*•])|(\d+)[.)])\s+(.*)$/))){
      flush();const tag=m[2]?'OL':'UL';
      if(!list||list.tagName!==tag){list=document.createElement(tag);if(m[2])list.start=Number(m[2]);el.append(list);}
      const li=document.createElement('li');addInline(li,m[3]);list.append(li);
    }else if(!line.trim()){flush();list=null;}
    else{list=null;para.push(line);}
  }
  flush();
}

/* Live typing: shows the reply while it is written, then hands back a normal response. */
async function streamChat(bubbleEl,options){
  const res=await fetch('/api/chat/stream',options);
  if(!res.ok||!res.body)return res;
  const content=bubbleEl.querySelector('.message-content');
  const reader=res.body.getReader(),decoder=new TextDecoder();
  let buffer='',text='',pending=false,finished=false;
  const draw=()=>{
    pending=false;if(finished)return;
    const list=bubbleEl.parentElement;
    const atEnd=list.scrollHeight-list.scrollTop-list.clientHeight<80;
    bubbleEl.classList.remove('typing');renderRich(content,text);
    if(atEnd)list.scrollTop=list.scrollHeight;
  };
  const reply=(body,status)=>{finished=true;return new Response(JSON.stringify(body),{status,headers:{'Content-Type':'application/json'}});};
  for(;;){
    const {value,done}=await reader.read();
    buffer+=decoder.decode(value||new Uint8Array(),{stream:!done});
    const lines=buffer.split('\n');buffer=lines.pop();
    for(const line of lines){
      if(!line)continue;const event=JSON.parse(line);
      if(event.done)return reply(event.done,200);
      if(event.error)return reply({detail:event.error},event.status);
      if(event.status){
        const label=bubbleEl.querySelector('.typing-label');
        const messages={searching:'AETHER is exploring the web...',composing:'AETHER is shaping your answer...'};
        const next=messages[event.status];
        if(label&&next){label.textContent=next;bubbleEl.setAttribute('aria-label',next.replace(/\.\.\.$/,''));}
        bubbleEl.dataset.phase=event.status;
        continue;
      }
      if(typeof event.delta==='string'){text+=event.delta;if(!pending){pending=true;requestAnimationFrame(draw);}}
    }
    if(done)return reply({detail:'Connection lost. Reopen the chat to see the reply.'},502);
  }
}
