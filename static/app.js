const chat=document.getElementById('chat'),form=document.getElementById('form'),input=document.getElementById('input'),send=document.getElementById('send');
let activeChatId=null, currentUser=null;
const AI_ERROR_HINTS={
  'groq-quota':"AETHER's AI usage limit is exhausted — it resets automatically. Try again later.",
  'groq-key':"AETHER's AI credentials need attention — the Groq API key may be invalid or missing on the server.",
  'network':"AETHER can't reach its AI service right now — try again in a moment.",
  'ai-unavailable':"The AI service is temporarily unavailable — try again in a moment."
};
function setOrbState(state){document.body.dataset.aetherState=state;}
const orbMoodLabels={calm:'AETHER is calm',excited:'AETHER is excited',supportive:'AETHER is offering a softer, supportive presence',curious:'AETHER is curious',focused:'AETHER is focused'};
function classifyOrbMood(message){
  const value=String(message||'').toLowerCase();
  if(/\b(sad|upset|lonely|worried|anxious|stressed|frustrated|angry|tired|hurt|scared|overwhelmed|rough day|bad day|miss you|feeling down)\b/.test(value))return 'supportive';
  if(/\b(excited|amazing|awesome|fantastic|great news|so happy|let's go|lets go|yay|won|victory|love it|worked|finally)\b/.test(value))return 'excited';
  if(/[?？]/.test(value)||/\b(why|how|what|when|where|who|explain|teach me|wonder)\b/.test(value))return 'curious';
  if(/\b(code|coding|debug|implement|build|fix|deploy|test|project|plan|analyze|analyse|calculate)\b/.test(value))return 'focused';
  return 'calm';
}
function setOrbMood(mood){
  const safeMood=Object.hasOwn(orbMoodLabels,mood)?mood:'calm';
  document.body.dataset.aetherMood=safeMood;
  document.querySelectorAll('.bigorb,.mini-orb,.brand-orb').forEach(orb=>{orb.title=orbMoodLabels[safeMood];});
}
setOrbState('idle');
setOrbMood('calm');
function parseMessageDate(value){if(!value)return new Date();const raw=value instanceof Date?value.toISOString():String(value);const normalized=(raw.endsWith('Z')||raw.endsWith('z')||/[+-][0-9]{2}:?[0-9]{2}$/.test(raw))?raw:raw+'Z';const parsed=new Date(normalized);return Number.isNaN(parsed.getTime())?new Date():parsed}
function localDateKey(date){return [date.getFullYear(),String(date.getMonth()+1).padStart(2,'0'),String(date.getDate()).padStart(2,'0')].join('-')}
function dateSeparatorLabel(date){const today=new Date();const todayKey=localDateKey(today);const yesterday=new Date(today);yesterday.setDate(yesterday.getDate()-1);const key=localDateKey(date);if(key===todayKey)return 'Today';if(key===localDateKey(yesterday))return 'Yesterday';return new Intl.DateTimeFormat(undefined,{weekday:'long',month:'long',day:'numeric',...(date.getFullYear()!==today.getFullYear()?{year:'numeric'}:{})}).format(date)}
function setMessageTime(el,value){if(!el)return;const date=parseMessageDate(value);el.dataset.dateKey=localDateKey(date);let stamp=el.querySelector('.message-time');if(!stamp){stamp=document.createElement('time');stamp.className='message-time';el.appendChild(stamp)}stamp.dateTime=date.toISOString();stamp.textContent=new Intl.DateTimeFormat(undefined,{hour:'numeric',minute:'2-digit'}).format(date);stamp.title=date.toLocaleString()}
function bubble(role,text,created=null){const date=parseMessageDate(created);const key=localDateKey(date);const messages=chat.querySelectorAll('.message');const previous=messages[messages.length-1];if(!previous||previous.dataset.dateKey!==key){const separator=document.createElement('div');separator.className='date-separator';separator.setAttribute('role','separator');separator.textContent=dateSeparatorLabel(date);chat.appendChild(separator)}const el=document.createElement('div');el.className='message '+role;el.dataset.dateKey=key;const content=document.createElement('div');content.className='message-content';if(role==='assistant')renderRich(content,text);else content.textContent=text;el.appendChild(content);if(created!==null&&created!==undefined)setMessageTime(el,created);chat.appendChild(el);requestAnimationFrame(()=>{chat.scrollTop=chat.scrollHeight});return el}
function typingBubble(){const el=bubble('assistant','');el.classList.add('typing');el.setAttribute('role','status');el.setAttribute('aria-live','polite');el.setAttribute('aria-label','AETHER is connecting the dots');const content=el.querySelector('.message-content');const label=document.createElement('span');label.className='typing-label';label.textContent='AETHER is connecting the dots...';const dots=document.createElement('span');dots.className='typing-dots';dots.setAttribute('aria-hidden','true');for(let i=0;i<3;i++){const dot=document.createElement('span');dot.className='typing-dot';dots.appendChild(dot);}content.append(label,dots);return el;}
function settleTypingBubble(el,text){const content=el?.querySelector('.message-content');if(!content)return;renderRich(content,text);setMessageTime(el,new Date());el.classList.remove('typing');el.removeAttribute('role');el.removeAttribute('aria-live');el.removeAttribute('aria-label');}
function addMessageActions(el,canRegenerate=false){if(!el||el.querySelector('.message-actions'))return;const actions=document.createElement('div');actions.className='message-actions';const copy=document.createElement('button');copy.type='button';copy.className='message-action';copy.dataset.action='copy';copy.setAttribute('aria-label','Copy AETHER reply');copy.textContent='Copy';actions.appendChild(copy);if(canRegenerate){const regen=document.createElement('button');regen.type='button';regen.className='message-action';regen.dataset.action='regenerate';regen.setAttribute('aria-label','Regenerate latest AETHER reply');regen.textContent='Regenerate';actions.appendChild(regen);}el.appendChild(actions)}
function disablePreviousRegenerate(){chat.querySelectorAll('[data-action="regenerate"]').forEach(button=>button.remove());}
function extractLegacySources(text){const marker='\n\nSources:\n';const idx=text.indexOf(marker);if(idx<0)return {clean:text,sources:[]};const sources=[];for(const line of text.slice(idx+marker.length).split('\n')){const m=line.match(/^-\s+(.+?):\s+(https?:\/\/\S+)\s*$/);if(m)sources.push({title:m[1].trim().slice(0,200),url:m[2]});}if(!sources.length)return {clean:text,sources:[]};return {clean:text.slice(0,idx),sources};}
function renderMessageSearch(el,{searched,sources}={}){if(!el)return;el.querySelectorAll('.message-sources').forEach(node=>node.remove());const list=(Array.isArray(sources)?sources:[]).filter(s=>s&&typeof s.url==='string'&&/^https?:\/\//.test(s.url)).slice(0,6);if(!searched&&!list.length)return;const box=document.createElement('div');box.className='message-sources';if(searched){const badge=document.createElement('span');badge.className='search-badge';badge.textContent='🌐 Web search';box.appendChild(badge);}for(const s of list){const a=document.createElement('a');a.className='source-chip';a.href=s.url;a.target='_blank';a.rel='noopener noreferrer';a.textContent=String(s.title||s.url).slice(0,90);a.title=s.url;box.appendChild(a);}const actions=el.querySelector('.message-actions');if(actions)actions.before(box);else el.appendChild(box);}
async function copyReply(button,el){const node=el.querySelector('.message-content');const value=node?.dataset.raw||node?.textContent||'';if(!value)return;try{if(navigator.clipboard&&window.isSecureContext){await navigator.clipboard.writeText(value);}else{const temp=document.createElement('textarea');temp.value=value;temp.style.position='fixed';temp.style.opacity='0';document.body.appendChild(temp);temp.select();const ok=document.execCommand('copy');temp.remove();if(!ok)throw new Error('Clipboard unavailable');}const old=button.textContent;button.textContent='Copied';button.classList.add('copied');window.setTimeout(()=>{button.textContent=old;button.classList.remove('copied');},1400);}catch{button.textContent='Copy unavailable';window.setTimeout(()=>{button.textContent='Copy';},1600);}}
async function regenerateReply(button,el){if(button.disabled||!activeChatId)return;const content=el.querySelector('.message-content');if(!content)return;button.disabled=true;button.textContent='Regenerating…';setOrbState('thinking');try{const res=await fetch('/api/chat/regenerate',{method:'POST',headers:{'Content-Type':'application/json'},credentials:'same-origin',body:JSON.stringify({chat_id:activeChatId,web_search:webSearchMode==='on'?true:null})});if(res.status===401){document.getElementById('auth-overlay').classList.remove('hidden');throw new Error('Session expired');}const data=await res.json();const errCode=res.headers.get('x-aether-error-code');if(!res.ok)throw new Error((data.detail||'Regeneration failed')+(errCode&&AI_ERROR_HINTS[errCode]?' — '+AI_ERROR_HINTS[errCode]:''));renderRich(content,data.reply);renderMessageSearch(el,{searched:data.searched,sources:data.sources});setOrbState('responding');window.setTimeout(()=>{if(document.body.dataset.aetherState==='responding')setOrbState('idle');},1500);button.textContent='Regenerate';button.disabled=false;}catch(err){button.textContent='Try again';button.disabled=false;setOrbState('offline');document.getElementById('history-status').textContent=err.message||'Could not regenerate reply';}}
function isImageGenerationPrompt(value){
 const prompt=String(value||'').trim();
 if(/^\/image\b/i.test(prompt))return true;
 const action=/\b(generate|create|make|draw|paint|design|illustrate)\b/i.test(prompt);
 const imageNoun=/\b(image|picture|illustration|artwork|wallpaper|logo|poster|thumbnail|portrait|landscape artwork)\b/i.test(prompt);
 if(action&&imageNoun)return true;
 return /^(?:please\s+)?(?:generate|draw|paint|illustrate)\b/i.test(prompt)&&
   !/\b(report|summary|code|plan|text|list|essay|table|document|email)\b/i.test(prompt);
}
function hideWelcome(){const w=chat.querySelector('.welcome');if(w)w.remove()}
const welcomeMarkup=document.querySelector('.welcome').outerHTML;
function showWelcome(){chat.innerHTML=welcomeMarkup;setOrbState('idle');}
async function authRequest(mode){const username=document.getElementById('auth-user').value.trim(),password=document.getElementById('auth-pass').value,msg=document.getElementById('auth-msg');if(!username||!password){msg.textContent='Enter both username and password.';return;}msg.textContent='Please wait…';try{const r=await fetch('/api/auth/'+mode,{method:'POST',headers:{'Content-Type':'application/json'},credentials:'same-origin',body:JSON.stringify({username,password})});const d=await r.json();if(!r.ok){msg.textContent=(typeof d.detail==='string'&&d.detail)||'Authentication failed';return;}currentUser=d;document.getElementById('auth-pass').value='';try{localStorage.removeItem('aether-guest-dismissed');}catch{}document.getElementById('auth-overlay').classList.add('hidden');refreshAccountChrome();await boot();}catch(e){msg.textContent='Cannot reach AETHER server.';}}
document.getElementById('auth-login').addEventListener('click',()=>authRequest('login'));
document.getElementById('auth-register').addEventListener('click',()=>authRequest('register'));
['auth-user','auth-pass'].forEach(id=>document.getElementById(id).addEventListener('keydown',event=>{if(event.key==='Enter'){event.preventDefault();document.getElementById('auth-login').click();}}));
document.getElementById('accountBtn').addEventListener('click',()=>document.getElementById('auth-overlay').classList.remove('hidden'));
const logoutBtn=document.getElementById('logoutBtn');
function refreshAccountChrome(){if(logoutBtn)logoutBtn.style.display=currentUser?'block':'none';}
logoutBtn?.addEventListener('click',async()=>{try{await fetch('/api/auth/logout',{method:'POST',credentials:'same-origin'});}catch{}currentUser=null;try{localStorage.removeItem('aether-guest-dismissed');}catch{}location.reload();});
const personalityOverlay=document.getElementById('personality-overlay');
const personalityFields={tone:'personality-tone',warmth:'personality-warmth',humor:'personality-humor',response_length:'personality-length'};
function setPersonalityStatus(message,isError=false){const el=document.getElementById('personality-status');el.textContent=message;el.classList.toggle('error',isError);}
async function loadPersonalitySettings(){
  try{
    const response=await fetch('/api/personality',{credentials:'same-origin'});
    if(!response.ok)throw new Error('Could not load preferences');
    const settings=await response.json();
    Object.entries(personalityFields).forEach(([key,id])=>{const field=document.getElementById(id);if(field&&settings[key])field.value=settings[key];});
    return true;
  }catch(error){setPersonalityStatus('Could not load settings. Try again when connected.',true);return false;}
}
document.getElementById('settingsBtn').addEventListener('click',async()=>{personalityOverlay.classList.remove('hidden');setPersonalityStatus('Loading your preferences…');if(await loadPersonalitySettings())setPersonalityStatus('Changes apply to your next reply.');});
document.getElementById('personality-cancel').addEventListener('click',()=>personalityOverlay.classList.add('hidden'));
personalityOverlay.addEventListener('click',event=>{if(event.target===personalityOverlay)personalityOverlay.classList.add('hidden');});
document.addEventListener('keydown',event=>{if(event.key==='Escape'&&!personalityOverlay.classList.contains('hidden'))personalityOverlay.classList.add('hidden');});
document.getElementById('personality-save').addEventListener('click',async()=>{
  const button=document.getElementById('personality-save');button.disabled=true;setPersonalityStatus('Saving preferences…');
  const settings=Object.fromEntries(Object.entries(personalityFields).map(([key,id])=>[key,document.getElementById(id).value]));
  try{
    const response=await fetch('/api/personality',{method:'PUT',headers:{'Content-Type':'application/json'},credentials:'same-origin',body:JSON.stringify(settings)});
    const data=await response.json();if(!response.ok)throw new Error(data.detail||'Could not save preferences');
    setPersonalityStatus('Saved. AETHER will use these preferences in your next reply.');
  }catch(error){setPersonalityStatus(error.message||'Could not save preferences. Try again.',true);}
  finally{button.disabled=false;}
});

document.getElementById('auth-guest').addEventListener('click',()=>{try{localStorage.setItem('aether-guest-dismissed','1');}catch{}document.getElementById('auth-overlay').classList.add('hidden');boot();});
async function checkAuth(){try{const r=await fetch('/api/auth/me',{credentials:'same-origin'});if(!r.ok)return false;currentUser=await r.json();document.getElementById('auth-overlay').classList.add('hidden');refreshAccountChrome();return true;}catch{return false;}}
async function refreshChatList(){
  const box=document.getElementById('chat-list');
  try{
    const r=await fetch('/api/chats',{credentials:'same-origin'});
    if(!r.ok)throw new Error('list failed');
    const chats=await r.json();
    box.innerHTML='';
    const visible=chats.filter(c=>c.message_count>0);
    if(!visible.length){box.innerHTML='<div class="chat-list-empty">Your chats will appear here</div>';return;}
    const pinned=visible.filter(c=>c.is_pinned);
    const regular=visible.filter(c=>!c.is_pinned);
    const renderGroup=(label,items)=>{
      if(!items.length)return;
      const heading=document.createElement('div');
      heading.className='chat-group-label';
      heading.textContent=label;
      box.appendChild(heading);
      items.forEach(c=>{
        const row=document.createElement('div');
        row.className='conversation-row'+(c.id===activeChatId?' selected':'');
        const open=document.createElement('button');
        open.type='button';
        open.className='conversation-item'+(c.id===activeChatId?' selected':'');
        open.title=c.title||'New chat';
        open.textContent=(c.is_pinned?'★ ':'')+(c.title||'New chat');
        open.addEventListener('click',()=>openChat(c.id));
        const actions=document.createElement('div');
        actions.className='conversation-actions';
        const action=(label,glyph,handler)=>{
          const button=document.createElement('button');
          button.type='button';
          button.className='conversation-action';
          button.title=label;
          button.setAttribute('aria-label',label);
          button.textContent=glyph;
          button.addEventListener('click',handler);
          actions.appendChild(button);
        };
        action('Rename conversation','✎',()=>renameChat(c));
        action(c.is_pinned?'Unpin conversation':'Pin conversation',c.is_pinned?'★':'☆',()=>togglePinChat(c));
        action('Delete conversation','×',()=>deleteChat(c));
        row.append(open,actions);
        box.appendChild(row);
      });
    };
    renderGroup('PINNED',pinned);
    renderGroup('ALL CHATS',regular);
  }catch(e){box.innerHTML='<div class="chat-list-empty">Chat history unavailable</div>';}
}
async function renameChat(chatItem){
  const next=window.prompt('Rename conversation',chatItem.title||'New chat');
  if(next===null)return;
  const title=next.trim();
  if(!title){document.getElementById('history-status').textContent='Chat title cannot be empty';return;}
  try{
    const r=await fetch('/api/chats/'+encodeURIComponent(chatItem.id),{method:'PATCH',headers:{'Content-Type':'application/json'},credentials:'same-origin',body:JSON.stringify({title})});
    const data=await r.json();
    if(!r.ok)throw new Error(data.detail||'Could not rename conversation');
    await refreshChatList();
    document.getElementById('history-status').textContent='Conversation renamed';
  }catch(e){document.getElementById('history-status').textContent=e.message||'Could not rename conversation';}
}
async function togglePinChat(chatItem){
  try{
    const r=await fetch('/api/chats/'+encodeURIComponent(chatItem.id),{method:'PATCH',headers:{'Content-Type':'application/json'},credentials:'same-origin',body:JSON.stringify({is_pinned:!chatItem.is_pinned})});
    const data=await r.json();
    if(!r.ok)throw new Error(data.detail||'Could not update pinned chat');
    await refreshChatList();
    document.getElementById('history-status').textContent=data.is_pinned?'Conversation pinned':'Conversation unpinned';
  }catch(e){document.getElementById('history-status').textContent=e.message||'Could not update pinned chat';}
}
async function deleteChat(chatItem){
  const confirmed=window.confirm('Delete "'+(chatItem.title||'this conversation')+'"? Its messages will be permanently deleted. Saved personal memories will not be deleted.');
  if(!confirmed)return;
  try{
    const r=await fetch('/api/chats/'+encodeURIComponent(chatItem.id),{method:'DELETE',credentials:'same-origin'});
    const data=await r.json();
    if(!r.ok)throw new Error(data.detail||'Could not delete conversation');
    if(activeChatId===chatItem.id){activeChatId=null;showWelcome();input.value='';input.style.height='auto';}
    await refreshChatList();
    document.getElementById('history-status').textContent='Conversation deleted · Personal memories were kept';
  }catch(e){document.getElementById('history-status').textContent=e.message||'Could not delete conversation';}
}
async function startNewChat(){setOrbState('idle');try{const r=await fetch('/api/chats',{method:'POST',credentials:'same-origin'});if(!r.ok)throw new Error('create chat failed');const data=await r.json();activeChatId=data.id;showWelcome();input.value='';input.style.height='auto';document.getElementById('sidebar').classList.remove('open');await refreshChatList();if(!window.AETHER_APP)input.focus();}catch(e){document.getElementById('history-status').textContent='Could not create a new chat · Check AETHER server';}}
let inflightAbort=null;
function beginRequest(){if(inflightAbort)inflightAbort.abort();inflightAbort=new AbortController();return inflightAbort;}
async function openChat(id){const ctl=beginRequest();activeChatId=id;setOrbState('idle');chat.innerHTML='';document.getElementById('sidebar').classList.remove('open');input.value='';try{const r=await fetch('/api/history?chat_id='+encodeURIComponent(id),{credentials:'same-origin',signal:ctl.signal});if(!r.ok)throw new Error('history failed');const items=await r.json();if(!items.length)chat.insertAdjacentHTML('beforeend',welcomeMarkup);else{const prepared=items.map(x=>{if(x.role==='user')return x;let content=x.content,search=x.search||null;if(!search){const legacy=extractLegacySources(content);if(legacy.sources.length){content=legacy.clean;search={searched:true,sources:legacy.sources};}}return {...x,content,search};});const rendered=prepared.map(x=>({x,el:bubble(x.role==='user'?'user':'assistant',x.content,x.created)}));const replies=rendered.filter(r=>r.x.role!=='user').map(r=>r.el);const latestIsAssistant=prepared[prepared.length-1]?.role==='assistant';replies.forEach((el,index)=>addMessageActions(el,latestIsAssistant&&index===replies.length-1));rendered.forEach(r=>{if(r.x.role!=='user')renderMessageSearch(r.el,{searched:!!(r.x.search&&r.x.search.searched),sources:(r.x.search&&r.x.search.sources)||[]});});}document.getElementById('history-status').textContent='Conversation restored · Account memory enabled';}catch(e){if(e.name==='AbortError')return;showWelcome();document.getElementById('history-status').textContent='Chat history could not load';}finally{if(inflightAbort===ctl)inflightAbort=null;}await refreshChatList();}
const attachmentQueue=[];
const cameraPicker=document.getElementById('camera-picker'),filePicker=document.getElementById('file-picker');
const attachmentTray=document.getElementById('attachment-tray');
const MAX_ATTACHMENT_COUNT=4,MAX_ATTACHMENT_BYTES=5*1024*1024,MAX_ATTACHMENT_TOTAL_BYTES=12*1024*1024;
function renderAttachmentTray(){
 attachmentTray.replaceChildren();
 attachmentQueue.forEach((file,index)=>{
  const chip=document.createElement('div');chip.className='attachment-chip';
  if(file.type.startsWith('image/')){const thumb=document.createElement('img');thumb.src=file.previewUrl;thumb.alt='';chip.appendChild(thumb);}
  const name=document.createElement('span');name.textContent=file.name;name.title=file.name;
  const remove=document.createElement('button');remove.type='button';remove.textContent='×';remove.setAttribute('aria-label','Remove '+file.name);
  remove.addEventListener('click',()=>{if(file.previewUrl)URL.revokeObjectURL(file.previewUrl);attachmentQueue.splice(index,1);renderAttachmentTray();});
  chip.append(name,remove);attachmentTray.appendChild(chip);
 });
 attachmentTray.hidden=!attachmentQueue.length;
}
function queueFiles(files){
 for(const file of Array.from(files||[])){
  if(attachmentQueue.length>=MAX_ATTACHMENT_COUNT){document.getElementById('history-status').textContent='You can attach up to 4 files per message.';break;}
  if(file.size>MAX_ATTACHMENT_BYTES){document.getElementById('history-status').textContent=file.name+' is larger than 5 MB.';continue;}
  const queuedBytes=attachmentQueue.reduce((sum,item)=>sum+item.size,0);
  if(queuedBytes+file.size>MAX_ATTACHMENT_TOTAL_BYTES){document.getElementById('history-status').textContent='Attachments have a 12 MB combined limit.';continue;}
  if(attachmentQueue.some(item=>item.name===file.name&&item.size===file.size))continue;
  attachmentQueue.push(Object.assign(file,{previewUrl:file.type.startsWith('image/')?URL.createObjectURL(file):''}));
 }
 renderAttachmentTray();
}
function fileAsDataUrl(file){return new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(String(reader.result||''));reader.onerror=()=>reject(new Error('Could not read '+file.name));reader.readAsDataURL(file);});}
document.getElementById('camera-btn').addEventListener('click',()=>cameraPicker.click());
document.getElementById('file-btn').addEventListener('click',()=>filePicker.click());
cameraPicker.addEventListener('change',()=>{queueFiles(cameraPicker.files);cameraPicker.value='';});
filePicker.addEventListener('change',()=>{queueFiles(filePicker.files);filePicker.value='';});
form.addEventListener('submit',async e=>{
 e.preventDefault();const text=input.value.trim();if(!text&&!attachmentQueue.length)return;
 const files=[...attachmentQueue],labels=files.map(file=>file.name);
 const generateImage=!files.length&&isImageGenerationPrompt(text);
 const imagePrompt=text.replace(/^\/image\s*/i,'').trim();
 setOrbMood(classifyOrbMood(text||'Review these attachments'));
 if(generateImage&&!imagePrompt){document.getElementById('history-status').textContent='Describe the image you want to create.';return;}
 if(!activeChatId)await startNewChat();if(!activeChatId)return;
 hideWelcome();disablePreviousRegenerate();bubble('user',[text,labels.length?'📎 '+labels.join(' · '):''].filter(Boolean).join('\n'),new Date());
 input.value='';input.style.height='auto';send.disabled=true;document.getElementById('camera-btn').disabled=true;document.getElementById('file-btn').disabled=true;
 setOrbState('thinking');const typ=typingBubble();const ctl=beginRequest();
 try{
  let data;
  if(generateImage){
   const res=await fetch('/api/images/generate',{method:'POST',headers:{'Content-Type':'application/json'},credentials:'same-origin',body:JSON.stringify({prompt:imagePrompt,chat_id:activeChatId,width:1024,height:1024}),signal:ctl.signal});
   if(res.status===401){document.getElementById('auth-overlay').classList.remove('hidden');throw new Error('Session expired');}
   const responseText=await res.text();
   try{data=JSON.parse(responseText);}catch{throw new Error('The image service returned an unreadable response. Please try again.');}
   if(!res.ok)throw new Error(data.detail||'Image generation failed');
   if(typeof data.image_data!=='string'||!/^data:image\/(png|jpeg|webp|gif);base64,[A-Za-z0-9+/=]+$/.test(data.image_data))throw new Error('The image service returned an unsupported image. Please try again.');
   settleTypingBubble(typ,data.message||"Here's your generated image.");
   const content=typ.querySelector('.message-content');
   const image=document.createElement('img');image.className='generated-image';image.alt='Generated image: '+imagePrompt;image.loading='lazy';image.src=data.image_data;content.appendChild(image);
   const caption=document.createElement('p');caption.className='generated-image-caption';caption.textContent='Created with Cloudflare Workers AI';content.appendChild(caption);
   addMessageActions(typ,false);
   document.getElementById('history-status').textContent='Image generated · '+data.remaining_today+' generations left today';
  }else{
   const attachments=await Promise.all(files.map(async file=>({name:file.name,mime_type:file.type||'application/octet-stream',data:await fileAsDataUrl(file)})));
   const prompt=text||(files.length?'Please review the attached file'+(files.length>1?'s':'')+' and help me understand them.':'');
   const res=await streamChat(typ,{method:'POST',headers:{'Content-Type':'application/json'},credentials:'same-origin',body:JSON.stringify({content:prompt,attachments,chat_id:activeChatId,web_search:webSearchMode==='on'?true:null}),signal:ctl.signal});
   if(res.status===401){document.getElementById('auth-overlay').classList.remove('hidden');throw new Error('Session expired');}
   if(!res.ok){let detail='HTTP '+res.status;try{const errData=await res.json();if(errData.detail)detail+=': '+errData.detail;}catch{}throw new Error(detail);}
   data=await res.json();settleTypingBubble(typ,data.reply);addMessageActions(typ,files.length===0);renderMessageSearch(typ,{searched:data.searched,sources:data.sources});
   if(data.error_code&&AI_ERROR_HINTS[data.error_code])document.getElementById('history-status').textContent=AI_ERROR_HINTS[data.error_code];
  }
  setOrbState('responding');window.setTimeout(()=>{if(document.body.dataset.aetherState==='responding')setOrbState('idle');},1500);await refreshChatList();
 }catch(err){if(err&&err.name==='AbortError')return;settleTypingBubble(typ,'AETHER could not reply: '+(err?.message||'Unknown error')+'. Please try again.');setOrbState('offline');}
 finally{
  if(inflightAbort===ctl)inflightAbort=null;
  if(!ctl.signal.aborted){files.forEach(file=>{if(file.previewUrl)URL.revokeObjectURL(file.previewUrl);});attachmentQueue.splice(0,files.length);renderAttachmentTray();send.disabled=false;document.getElementById('camera-btn').disabled=false;document.getElementById('file-btn').disabled=false;if(!window.AETHER_APP)input.focus();chat.scrollTop=chat.scrollHeight;}
 }
});
input.addEventListener('input',()=>{input.style.height='auto';input.style.height=Math.min(input.scrollHeight,120)+'px'});
const voiceButton=document.getElementById('voice-input');
const voiceStatus=document.getElementById('voice-status');
const SpeechRecognitionAPI=window.SpeechRecognition||window.webkitSpeechRecognition;
// App detection lives only in /static/app-mode.js. The app uses recording + server transcription.
const nativeApp=window.AETHER_APP===true||document.documentElement.classList.contains('is-app');
let voiceRecognition=null,voiceBaseText='',voiceLastError='',voiceRecorder=null,voiceStream=null,voiceChunks=[],voiceTimer=null,voiceVadTimer=null,voiceAudioContext=null,voiceBusy=false;
function setVoiceStatus(message){if(voiceStatus)voiceStatus.textContent=message||'';}
function setVoiceListening(listening){
  voiceButton?.classList.toggle('is-listening',listening);
  voiceButton?.setAttribute('aria-pressed',String(listening));
  voiceButton?.setAttribute('aria-label',listening?'Stop voice input':'Start voice input');
  voiceButton?.setAttribute('title',listening?'Stop voice input':'Start voice input');
}
function cleanupVoiceStream(){
  if(voiceTimer){clearTimeout(voiceTimer);voiceTimer=null;}
  if(voiceVadTimer){clearInterval(voiceVadTimer);voiceVadTimer=null;}
  if(voiceAudioContext){const context=voiceAudioContext;voiceAudioContext=null;if(context.state!=='closed')context.close().catch(()=>{});}
  if(voiceStream){voiceStream.getTracks().forEach(track=>track.stop());voiceStream=null;}
  voiceRecorder=null;
  setVoiceListening(false);
}
async function microphonePermissionState(){
  try{
    if(!navigator.permissions?.query)return 'unknown';
    const permission=await navigator.permissions.query({name:'microphone'});
    return permission.state||'unknown';
  }catch{return 'unknown';}
}
async function startRecorderVoice(){
  if(!window.isSecureContext){
    setVoiceStatus('Microphone requires a secure HTTPS connection · open the official AETHER link in Chrome');
    return;
  }
  if(!navigator.mediaDevices?.getUserMedia){
    setVoiceStatus(nativeApp?'Microphone unavailable · update Android System WebView':'This browser does not expose microphone access · open AETHER in Chrome and refresh');
    return;
  }
  if(!window.MediaRecorder){
    setVoiceStatus('Audio recording is not supported by this browser · update Chrome and try again');
    return;
  }
  const policy=document.permissionsPolicy||document.featurePolicy;
  if(policy?.allowsFeature&&!policy.allowsFeature('microphone')){
    setVoiceStatus('The browser policy is blocking this page from using the microphone · refresh AETHER or reopen it in Chrome');
    return;
  }
  try{
    // Start with the least restrictive audio request for Android compatibility.
    voiceStream=await navigator.mediaDevices.getUserMedia({audio:true});
    const candidates=['audio/webm;codecs=opus','audio/webm','audio/mp4','audio/ogg;codecs=opus'];
    const selected=candidates.find(type=>MediaRecorder.isTypeSupported(type));
    voiceRecorder=selected?new MediaRecorder(voiceStream,{mimeType:selected}):new MediaRecorder(voiceStream);
    voiceChunks=[];
    voiceRecorder.ondataavailable=event=>{if(event.data?.size)voiceChunks.push(event.data);};
    voiceRecorder.onerror=()=>{cleanupVoiceStream();setVoiceStatus('Recording failed · please try again');};
    voiceRecorder.onstop=async()=>{
      const recordedType=voiceRecorder?.mimeType||'audio/webm';
      const blob=new Blob(voiceChunks,{type:recordedType});
      cleanupVoiceStream();
      if(!blob.size){setVoiceStatus('No audio captured · tap the mic and try again');return;}
      if(blob.size>8*1024*1024){setVoiceStatus('Recording too large · please speak for a shorter time');return;}
      setVoiceStatus('Transcribing your voice…');
      voiceBusy=true;
      try{
        const response=await fetch('/api/voice/transcribe',{method:'POST',credentials:'same-origin',headers:{'Content-Type':blob.type||'audio/webm'},body:blob});
        const data=await response.json().catch(()=>({}));
        if(!response.ok)throw new Error(data.detail||'Transcription failed');
        const transcript=String(data.text||'').trim();
        if(!transcript){setVoiceStatus('I couldn’t hear clear speech · try again');return;}
        input.value=[voiceBaseText,transcript].filter(Boolean).join(voiceBaseText?' ':'');
        input.dispatchEvent(new Event('input',{bubbles:true}));
        setVoiceStatus('Voice captured · review and send');
      }catch(error){setVoiceStatus(error.message||'Could not transcribe audio · try again');}
      finally{voiceBusy=false;}
    };
    voiceRecorder.start();
    setVoiceListening(true);
    setVoiceStatus('Listening… speak naturally; pause when you are done');
    // Detect the end of an utterance after speech followed by a short silence.
    // Audio remains in memory and continues through AETHER's existing Groq STT route.
    try{
      const AudioContextClass=window.AudioContext||window.webkitAudioContext;
      if(AudioContextClass){
        voiceAudioContext=new AudioContextClass();
        await voiceAudioContext.resume();
        const analyser=voiceAudioContext.createAnalyser();
        analyser.fftSize=512;
        const source=voiceAudioContext.createMediaStreamSource(voiceStream);
        source.connect(analyser);
        const samples=new Uint8Array(analyser.fftSize);
        let speechStarted=false,quietSince=0,speechStartedAt=0;
        // Android input levels vary substantially. Use a lower speech threshold
        // with hysteresis so quiet voices are detected without triggering on tiny noise.
        voiceVadTimer=window.setInterval(()=>{
          if(voiceRecorder?.state!=='recording')return;
          analyser.getByteTimeDomainData(samples);
          let sum=0;
          for(let i=0;i<samples.length;i++){const value=(samples[i]-128)/128;sum+=value*value;}
          const rms=Math.sqrt(sum/samples.length);
          if(rms>0.010){
            if(!speechStarted){speechStarted=true;speechStartedAt=Date.now();}
            quietSince=0;
          }else if(speechStarted&&Date.now()-speechStartedAt>=350&&rms<0.008){
            if(!quietSince)quietSince=Date.now();
            if(Date.now()-quietSince>=1450){
              setVoiceStatus('Speech finished · transcribing…');
              voiceRecorder.stop();
            }
          }else if(rms>=0.008){quietSince=0;}
        },100);
      }
    }catch(error){console.warn('AETHER voice activity detection unavailable',error);}
    voiceTimer=window.setTimeout(()=>{if(voiceRecorder?.state==='recording'){setVoiceStatus('Recording limit reached · transcribing…');voiceRecorder.stop();}},45000);
  }catch(error){
    cleanupVoiceStream();
    const name=error?.name||'UnknownError';
    if(name==='NotAllowedError'||name==='SecurityError'){
      const permission=await microphonePermissionState();
      if(nativeApp){
        setVoiceStatus('Allow mic in Settings › Apps › AETHER');
      }else if(!window.isSecureContext){
        setVoiceStatus('Microphone blocked: AETHER is not running in a secure HTTPS context');
      }else if(permission==='denied'){
        setVoiceStatus('Android/Chrome reports microphone permission denied · open AETHER site settings and allow Microphone');
      }else if(permission==='granted'){
        setVoiceStatus('Android reports microphone permission allowed, but the system blocked capture · check the phone-wide Mic access switch and close other apps using the mic');
      }else{
        setVoiceStatus('Microphone permission was not granted to this app context · reopen AETHER in Chrome and allow the prompt');
      }
      console.warn('AETHER microphone access rejected', {name, permission, secureContext:window.isSecureContext, origin:location.origin});
    }else if(name==='NotFoundError'||name==='DevicesNotFoundError'){
      setVoiceStatus('No microphone was found on this device');
    }else if(name==='NotReadableError'||name==='TrackStartError'){
      setVoiceStatus('The microphone is busy or unavailable · close other apps using it and try again');
    }else if(name==='OverconstrainedError'){
      setVoiceStatus('The microphone does not support the requested audio settings · try again');
    }else{
      setVoiceStatus('Microphone error ('+name+') · '+(error?.message||'please try again'));
    }
  }
}
if(!nativeApp&&SpeechRecognitionAPI){
  voiceRecognition=new SpeechRecognitionAPI();
  voiceRecognition.lang=navigator.language||'en-IN';
  voiceRecognition.continuous=false;
  voiceRecognition.interimResults=true;
  voiceRecognition.onstart=()=>{
    voiceLastError='';
    voiceBaseText=input.value.trimEnd();
    setVoiceListening(true);
    setVoiceStatus('Listening… speak now');
  };
  voiceRecognition.onresult=event=>{
    let finalText='',interimText='';
    for(let i=0;i<event.results.length;i++){
      const part=event.results[i][0]?.transcript||'';
      if(event.results[i].isFinal)finalText+=part;
      else interimText+=part;
    }
    if(finalText.trim()){
      input.value=[voiceBaseText,finalText.trim()].filter(Boolean).join(voiceBaseText?' ':'');
      input.dispatchEvent(new Event('input',{bubbles:true}));
      setVoiceStatus('Voice captured · review and send');
    }else if(interimText.trim())setVoiceStatus('Hearing: '+interimText.trim());
  };
  voiceRecognition.onerror=event=>{
    voiceLastError=event.error||'unknown';
    if(['not-allowed','service-not-allowed'].includes(voiceLastError)){
      setVoiceStatus('Speech recognition unavailable · switching to audio recording…');
      startRecorderVoice();
      return;
    }
    const messages={'no-speech':'No speech detected · tap the mic to try again','audio-capture':'No microphone detected','network':'Speech recognition network error · try again'};
    setVoiceStatus(messages[voiceLastError]||'Voice input error · please try again');
  };
  voiceRecognition.onend=()=>{
    if(voiceRecorder?.state==='recording')return;
    setVoiceListening(false);
    if(!voiceLastError&&!voiceStatus.textContent.startsWith('Voice captured'))setVoiceStatus('Voice input ready');
  };
}
voiceButton?.addEventListener('click',()=>{
  if(voiceBusy){setVoiceStatus('Still writing your last recording…');return;}
  if(voiceRecorder?.state==='recording'){voiceRecorder.stop();return;}
  if(voiceRecognition){
    try{setVoiceStatus('Starting microphone…');voiceRecognition.start();}
    catch(error){voiceBaseText=input.value.trimEnd();startRecorderVoice();}
    return;
  }
  voiceBaseText=input.value.trimEnd();
  startRecorderVoice();
});
// Search is automatic. The former Always On implementation is preserved on
// backup/always-on-web-search-2026-12-28 for safe rollback if ever needed.
const webSearchBtn=null;let webSearchMode='auto',searchEngine='';
function refreshWebSearchBtn(){/* Search control intentionally removed; Smart Auto remains active. */}
refreshWebSearchBtn();
input.addEventListener('keydown',e=>{if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();form.requestSubmit()}});
document.getElementById('clear').addEventListener('click',startNewChat);
document.getElementById('menuBtn').addEventListener('click',()=>document.getElementById('sidebar').classList.toggle('open'));
document.getElementById('homeBtn').addEventListener('click',startNewChat);
chat.addEventListener('click',e=>{const action=e.target.closest('[data-action]');if(action&&chat.contains(action)){const message=action.closest('.message');if(action.dataset.action==='copy'){copyReply(action,message);return;}if(action.dataset.action==='regenerate'){regenerateReply(action,message);return;}}const btn=e.target.closest('.suggestion');if(!btn||!chat.contains(btn))return;const prompt=btn.dataset.prompt;if(!prompt)return;input.value=prompt;input.style.height='auto';input.style.height=Math.min(input.scrollHeight,120)+'px';form.requestSubmit();});
async function boot(){
  activeChatId=null;
  await loadPersonalitySettings();
  await showWhatsNewIfNeeded();
  showWelcome();
  try{
    // Report which search backend is active so 'why is my search not Tavily?'
    // is answerable right in the app, without visiting /readyz.
    const rr=await fetch('/readyz',{credentials:'same-origin'});
    if(rr.ok){const rd=await rr.json();searchEngine=rd.web_search_engine||'';refreshWebSearchBtn();}
  }catch{}
  try{
    const r=await fetch('/api/chats',{credentials:'same-origin'});
    if(!r.ok)throw new Error('chat list unavailable');
    await refreshChatList();
    document.getElementById('history-status').textContent=(searchEngine&&searchEngine!=='tavily')
      ? 'Welcome back · Web search is on Google grounding — add TAVILY_API_KEY in Render to switch to Tavily'
      : 'Welcome back · Your conversations are saved';
  }catch(e){
    document.getElementById('history-status').textContent='Chat history unavailable · You can still start a new chat';
  }
}
if('serviceWorker'in navigator)window.addEventListener('load',()=>navigator.serviceWorker.register('/static/sw.js?v=45').catch(console.warn));
(async()=>{const authed=await checkAuth();if(authed){await boot();return;}boot();let dismissed=false;try{dismissed=localStorage.getItem('aether-guest-dismissed')==='1';}catch{}if(!dismissed)document.getElementById('auth-overlay').classList.remove('hidden');})();
/* AETHER What's New — first-time welcome vs latest release notes. */
async function showWhatsNewIfNeeded(){
  const overlay=document.getElementById('whats-new-overlay');
  if(!overlay)return;
  try{
    const res=await fetch('/static/whats-new.json?fresh='+Date.now(),{cache:'no-store'});
    if(!res.ok)return;
    const release=await res.json();
    if(!release.version)return;
    let seenVersion='',hasSeenWelcome=false;
    try{
      seenVersion=localStorage.getItem('aether-whats-new-version')||'';
      hasSeenWelcome=localStorage.getItem('aether-whats-new-first-run')==='1';
    }catch{}
    if(seenVersion===release.version)return;
    const isFirstTime=!hasSeenWelcome&&!seenVersion;
    const items=isFirstTime?(release.welcomeItems||[]): (release.items||[]);
    document.getElementById('whats-new-title').textContent=isFirstTime?(release.welcomeTitle||'Welcome to AETHER'):(release.title||"What's new");
    document.getElementById('whats-new-subtitle').textContent=isFirstTime?(release.welcomeSubtitle||'Here are a few things you can do.'):(release.subtitle||'AETHER just got better.');
    document.getElementById('whats-new-version').textContent='Version '+release.version;
    const list=document.getElementById('whats-new-items');
    list.innerHTML='';
    items.slice(0,8).forEach(item=>{
      const row=document.createElement('div');row.className='whats-new-item';
      const mark=document.createElement('span');mark.className='whats-new-mark';mark.textContent='✦';
      const copy=document.createElement('div');copy.className='whats-new-copy';
      const title=document.createElement('strong');title.textContent=item.title||'Update';
      const desc=document.createElement('span');desc.textContent=item.description||'';
      copy.append(title,desc);row.append(mark,copy);list.appendChild(row);
    });
    const close=()=>{
      try{
        localStorage.setItem('aether-whats-new-version',release.version);
        localStorage.setItem('aether-whats-new-first-run','1');
      }catch{}
      overlay.classList.add('hidden');
    };
    document.getElementById('whats-new-close').onclick=close;
    overlay.onclick=e=>{if(e.target===overlay)close();};
    document.addEventListener('keydown',function onEscape(e){if(e.key==='Escape'&&!overlay.classList.contains('hidden')){close();document.removeEventListener('keydown',onEscape);}});
    overlay.classList.remove('hidden');
  }catch(e){console.warn('WhatsNew unavailable',e);}
}
