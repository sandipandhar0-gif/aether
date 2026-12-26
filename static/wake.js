/* App only: show a friendly screen while the free server is waking up. */
(function(){
  if(!window.AETHER_APP)return;
  let box=null;
  const ready=()=>{
    const stop=new AbortController();const t=setTimeout(()=>stop.abort(),5000);
    return fetch('/healthz',{cache:'no-store',signal:stop.signal}).then(r=>r.json()).then(d=>d.status==='ok').catch(()=>false).finally(()=>clearTimeout(t));
  };
  const show=()=>{
    box=document.createElement('div');
    box.style.cssText='position:fixed;inset:0;z-index:9999;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:14px;padding:30px;text-align:center;background:#07080c;color:#eee6d9;font-family:system-ui,sans-serif';
    const title=document.createElement('strong');title.textContent='AETHER is waking up…';
    const note=document.createElement('span');note.textContent='This can take about a minute.';note.style.opacity='.65';
    const skip=document.createElement('button');skip.type='button';skip.textContent='Continue anyway';
    skip.style.cssText='margin-top:14px;padding:10px 18px;border-radius:12px;border:1px solid rgba(255,255,255,.2);background:none;color:inherit';
    skip.onclick=()=>{box.remove();box=null;};
    box.append(title,note,skip);document.body.append(box);
  };
  (async()=>{
    const first=ready();
    const quick=await Promise.race([first,new Promise(r=>setTimeout(()=>r(false),2500))]);
    if(quick)return;
    show();
    let ok=await first;
    while(box&&!ok){await new Promise(r=>setTimeout(r,3000));ok=await ready();}
    if(box&&ok)location.reload();
  })();
})();
