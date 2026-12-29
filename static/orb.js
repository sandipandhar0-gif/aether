/* AETHER orb screen (app only): opens first; talk or type and Jarvis mode does the work. */
(function(){
  if(!window.AETHER_APP)return;
  const $=id=>document.getElementById(id);
  const input=$('input'),form=input.form,send=$('send'),mic=$('voice-input'),status=$('voice-status'),chatBox=$('chat');
  const screen=document.createElement('div');screen.id='orb-screen';screen.setAttribute('role','dialog');screen.setAttribute('aria-label','Aether orb');
  screen.innerHTML='<div class="orb-top"><span>AETHER</span><button type="button" id="orb-close">Open app ›</button></div>'+
    '<button type="button" id="orb" aria-label="Tap to talk"></button><div id="orb-status" aria-live="polite"></div><div id="orb-reply"></div>'+
    '<form class="orb-bar"><input id="orb-input" placeholder="Type a command…" autocomplete="off" aria-label="Command"><button type="submit" aria-label="Send">↑</button></form>';
  document.body.append(screen);
  const openBtn=document.createElement('button');openBtn.type='button';openBtn.id='orb-open';openBtn.setAttribute('aria-label','Open Aether orb');
  $('clear')?.before(openBtn);
  let speaking=false,before=null;
  const contents=()=>chatBox.querySelectorAll('.message-content');
  function refresh(){
    const state=speaking?'speaking':mic.classList.contains('is-listening')?'listening':send.disabled?'thinking':'idle';
    screen.dataset.state=state;
    const note=status.textContent.startsWith('Voice captured')?'':status.textContent;
    $('orb-status').textContent=state==='speaking'?'Speaking… tap the orb to stop':state==='listening'?'Listening… tap the orb when done':state==='thinking'?'Thinking…':note||'Tap the orb and speak';
    if(before!==null){
      const all=contents();
      if(all.length>=before+2){const text=all[all.length-1].innerText.trim();if(text)$('orb-reply').textContent=text;}
    }
  }
  const show=on=>{screen.hidden=!on;window.AETHER_ORB=on;if(!on){before=null;window.AETHER_VOICE_LOOP=false;stopVoice();}else refresh();};
  const stopVoice=()=>{window.AETHER_VOICE_LOOP=false;window.Capacitor?.Plugins?.TextToSpeech?.stop().catch(()=>{});speaking=false;if(mic.classList.contains('is-listening'))mic.click();};
  // Remember where the chat was, so only the new reply is shown on the orb screen.
  window.addEventListener('submit',e=>{if(e.target===form&&!screen.hidden){before=contents().length;$('orb-reply').textContent='';}},true);
  screen.querySelector('form').addEventListener('submit',e=>{
    e.preventDefault();e.stopPropagation();
    const box=$('orb-input'),text=box.value.trim();if(!text)return;
    if(send.disabled){$('orb-status').textContent='Still working on the last one…';return;}
    box.value='';box.blur();input.value=text;form.requestSubmit();
  });
  $('orb').addEventListener('click',()=>{
    if(speaking){stopVoice();refresh();return;}
    if(send.disabled){$('orb-status').textContent='Still working on the last one…';return;}
    // Start a voice session; tap again while listening to finish the current utterance.
    // After AETHER speaks its reply, Jarvis mode automatically starts the next turn.
    window.AETHER_VOICE_LOOP=true;
    mic.click();
  });
  $('orb-close').addEventListener('click',()=>show(false));
  openBtn.addEventListener('click',()=>show(true));
  window.addEventListener('aether-speaking',e=>{speaking=e.detail;refresh();});
  const watch=new MutationObserver(refresh);
  watch.observe(status,{childList:true,characterData:true,subtree:true});
  watch.observe(mic,{attributes:true,attributeFilter:['class']});
  watch.observe(send,{attributes:true,attributeFilter:['disabled']});
  watch.observe(chatBox,{childList:true,characterData:true,subtree:true});
  show(true);
})();
