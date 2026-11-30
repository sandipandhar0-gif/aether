const chat=document.getElementById('chat'),form=document.getElementById('form'),input=document.getElementById('input'),send=document.getElementById('send');
let activeChatId=null, currentUser=null;
function bubble(role,text){const el=document.createElement('div');el.className='message '+role;el.textContent=text;chat.appendChild(el);requestAnimationFrame(()=>{chat.scrollTop=chat.scrollHeight});return el}
function hideWelcome(){const w=chat.querySelector('.welcome');if(w)w.remove()}
const welcomeMarkup=document.querySelector('.welcome').outerHTML;
function showWelcome(){chat.innerHTML=welcomeMarkup;}
async function authRequest(mode){const username=document.getElementById('auth-user').value.trim(),password=document.getElementById('auth-pass').value,msg=document.getElementById('auth-msg');if(!username||!password){msg.textContent='Enter both username and password.';return;}msg.textContent='Please wait…';try{const r=await fetch('/api/auth/'+mode,{method:'POST',headers:{'Content-Type':'application/json'},credentials:'same-origin',body:JSON.stringify({username,password})});const d=await r.json();if(!r.ok){msg.textContent=d.detail||'Authentication failed';return;}currentUser=d;document.getElementById('auth-overlay').classList.add('hidden');await boot();}catch(e){msg.textContent='Cannot reach AETHER server.';}}
document.getElementById('auth-login').addEventListener('click',()=>authRequest('login'));
document.getElementById('auth-register').addEventListener('click',()=>authRequest('register'));
document.getElementById('accountBtn').addEventListener('click',()=>document.getElementById('auth-overlay').classList.remove('hidden'));
document.getElementById('auth-guest').addEventListener('click',()=>{document.getElementById('auth-overlay').classList.add('hidden');boot();});
async function checkAuth(){try{const r=await fetch('/api/auth/me',{credentials:'same-origin'});if(!r.ok)return false;currentUser=await r.json();document.getElementById('auth-overlay').classList.add('hidden');return true;}catch{return false;}}
async function refreshChatList(){const box=document.getElementById('chat-list');try{const r=await fetch('/api/chats',{credentials:'same-origin'});if(!r.ok)throw new Error('list failed');const chats=await r.json();box.innerHTML='';const visible=chats.filter(c=>c.message_count>0);if(!visible.length){box.innerHTML='<div class="chat-list-empty">Your chats will appear here</div>';return;}visible.forEach(c=>{const b=document.createElement('button');b.className='conversation-item'+(c.id===activeChatId?' selected':'');b.title=c.title;b.textContent=c.title||'New chat';b.addEventListener('click',()=>openChat(c.id));box.appendChild(b);});}catch(e){box.innerHTML='<div class="chat-list-empty">Chat history unavailable</div>';}}
async function startNewChat(){try{const r=await fetch('/api/chats',{method:'POST',credentials:'same-origin'});if(!r.ok)throw new Error('create chat failed');const data=await r.json();activeChatId=data.id;showWelcome();input.value='';input.style.height='auto';document.getElementById('sidebar').classList.remove('open');await refreshChatList();input.focus();}catch(e){document.getElementById('history-status').textContent='Could not create a new chat · Check AETHER server';}}
async function openChat(id){activeChatId=id;chat.innerHTML='';document.getElementById('sidebar').classList.remove('open');input.value='';try{const r=await fetch('/api/history?chat_id='+encodeURIComponent(id),{credentials:'same-origin'});if(!r.ok)throw new Error('history failed');const items=await r.json();if(!items.length)chat.insertAdjacentHTML('beforeend',welcomeMarkup);else items.forEach(x=>bubble(x.role==='user'?'user':'assistant',x.content));document.getElementById('history-status').textContent='Conversation restored · Account memory enabled';}catch(e){showWelcome();document.getElementById('history-status').textContent='Chat history could not load';}await refreshChatList();}
form.addEventListener('submit',async e=>{e.preventDefault();const text=input.value.trim();if(!text||!activeChatId)return;hideWelcome();bubble('user',text);input.value='';input.style.height='auto';send.disabled=true;const typ=bubble('assistant','AETHER is thinking…');typ.classList.add('typing');try{const res=await fetch('/api/chat',{method:'POST',headers:{'Content-Type':'application/json'},credentials:'same-origin',body:JSON.stringify({content:text,chat_id:activeChatId})});if(res.status===401){document.getElementById('auth-overlay').classList.remove('hidden');throw new Error('Session expired');}if(!res.ok){let detail='HTTP '+res.status;try{const errData=await res.json();if(errData.detail)detail+=': '+errData.detail;}catch{}throw new Error(detail);}const data=await res.json();typ.textContent=data.reply;typ.classList.remove('typing');await refreshChatList();}catch(err){typ.textContent='AETHER could not reply: '+(err?.message||'Unknown error')+'. Please try again.';typ.classList.remove('typing');}finally{send.disabled=false;input.focus();chat.scrollTop=chat.scrollHeight}});
input.addEventListener('input',()=>{input.style.height='auto';input.style.height=Math.min(input.scrollHeight,120)+'px'});
input.addEventListener('keydown',e=>{if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();form.requestSubmit()}});
document.getElementById('clear').addEventListener('click',startNewChat);
document.getElementById('menuBtn').addEventListener('click',()=>document.getElementById('sidebar').classList.toggle('open'));
document.getElementById('homeBtn').addEventListener('click',startNewChat);
document.querySelectorAll('.suggestion').forEach(btn=>btn.addEventListener('click',()=>{input.value=btn.dataset.prompt;input.focus();input.style.height='auto';input.style.height=Math.min(input.scrollHeight,120)+'px'}));
async function boot(){
  try{
    const r=await fetch('/api/chats',{credentials:'same-origin'});
    if(!r.ok)throw new Error('chat list unavailable');
    const chats=await r.json();
    await refreshChatList();
    // Restore the most recently used conversation after a browser reload.
    // Prefer a conversation with messages over an unused empty draft.
    const latest=chats.find(c=>Number(c.message_count)>0)||chats[0];
    if(latest)await openChat(latest.id);else await startNewChat();
  }catch(e){
    showWelcome();
    document.getElementById('history-status').textContent='Could not restore chats · Check your connection';
  }
}
if('serviceWorker'in navigator)window.addEventListener('load',()=>navigator.serviceWorker.register('/static/sw.js').catch(console.warn));
(async()=>{if(await checkAuth())await boot();else boot();})();