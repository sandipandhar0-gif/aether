/* AETHER Jarvis mode (app only): phone commands by typing or voice, and spoken replies. */
(function(){
  if(!window.AETHER_APP)return;
  const input=document.getElementById('input'),form=input.form,send=document.getElementById('send');
  const chatBox=document.getElementById('chat'),status=document.getElementById('voice-status');
  const apps={youtube:'https://www.youtube.com/',whatsapp:'https://wa.me/',instagram:'https://www.instagram.com/',
    facebook:'https://www.facebook.com/',telegram:'https://t.me/',snapchat:'https://www.snapchat.com/',
    spotify:'https://open.spotify.com/',gmail:'https://mail.google.com/',maps:'https://maps.google.com/',
    google:'https://www.google.com/',github:'https://github.com/'};
  const names={'यूट्यूब':'youtube','ইউটিউব':'youtube','व्हाट्सएप':'whatsapp','হোয়াটসঅ্যাপ':'whatsapp','इंस्टाग्राम':'instagram','ইনস্টাগ্রাম':'instagram'};
  const q=encodeURIComponent;
  function parse(raw){
    const text=raw.trim().replace(/[.!?।]+$/,'').replace(/^(hey |ok |okay )?(aether|jarvis)[, ]+/i,'').replace(/^(please |can you |could you )+/i,'').replace(/ please$/i,'');
    let m;
    if((m=text.match(/^(?:open|launch|start)\s+(.+?)(?:\s+app)?$/i))||(m=text.match(/^(.+?)\s+(?:kholo|khulo|khol do|खोलो|খোলো|খুলো)$/i))){
      const word=m[1].trim(),key=names[word]||word.toLowerCase().replace(/\s+/g,'');
      if(key==='camera')return{say:'Opening the camera.',run:()=>document.getElementById('camera-btn').click()};
      if(apps.hasOwnProperty(key))return{say:'Opening '+key+'.',url:apps[key]};
      return null;
    }
    if((m=text.match(/^(?:play|search)\s+(.+?)\s+on\s+youtube$/i))||(m=text.match(/^search youtube for\s+(.+)$/i)))
      return{say:'Searching YouTube for '+m[1]+'.',url:'https://www.youtube.com/results?search_query='+q(m[1])};
    if((m=text.match(/^(?:search google for|google)\s+(.+)$/i)))return{say:'Searching Google for '+m[1]+'.',url:'https://www.google.com/search?q='+q(m[1])};
    if((m=text.match(/^(?:navigate to|directions to)\s+(.+)$/i)))return{say:'Showing the way to '+m[1]+'.',url:'https://www.google.com/maps/dir/?api=1&destination='+q(m[1])};
    if((m=text.match(/^(?:call|dial)\s+(\+?[\d ]{5,})$/i)))return{say:'Number is ready. Tap call to confirm.',url:'tel:'+m[1].replace(/ /g,'')};
    return null;
  }
  const tts=()=>window.Capacitor?.Plugins?.TextToSpeech;
  function speak(text){
    const plugin=tts();if(!plugin)return Promise.resolve();
    const clean=String(text).replace(/```[\s\S]*?```/g,' code is on screen. ').replace(/https?:\/\/\S+/g,'').replace(/[*#`_]/g,'').slice(0,700);
    const lang=/[\u0980-\u09ff]/.test(clean)?'bn-IN':/[\u0900-\u097f]/.test(clean)?'hi-IN':'en-IN';
    const state=on=>window.dispatchEvent(new CustomEvent('aether-speaking',{detail:on}));
    return plugin.stop().catch(()=>{}).then(()=>{state(true);return plugin.speak({text:clean,lang,rate:1,pitch:1});}).catch(()=>{}).finally(()=>state(false));
  }
  let byVoice=false,waiting=false;
  document.addEventListener('submit',e=>{
    if(e.target!==form)return;
    const spoken=byVoice||window.AETHER_ORB===true;byVoice=false;
    tts()?.stop().catch(()=>{});
    const text=input.value,command=document.querySelector('#attachment-tray')?.children.length?null:parse(text);
    if(!command){waiting=spoken;return;}
    e.preventDefault();e.stopImmediatePropagation();
    hideWelcome();bubble('user',text,new Date());bubble('assistant',command.say,new Date());
    input.value='';input.style.height='auto';chatBox.scrollTop=chatBox.scrollHeight;
    const go=()=>{if(command.run)command.run();else location.href=command.url;};
    if(spoken&&tts())Promise.race([speak(command.say),new Promise(r=>setTimeout(r,2500))]).then(go);else go();
  },true);
  // A finished voice message is sent straight away.
  new MutationObserver(()=>{
    if(status.textContent.startsWith('Voice captured')&&input.value.trim()&&!send.disabled){status.textContent='';byVoice=true;form.requestSubmit();}
  }).observe(status,{childList:true,characterData:true,subtree:true});
  // In orb voice sessions, speak the completed answer and then reopen the mic.
  // The next recording uses the same transcription endpoint and normal chat submit path.
  function listenAgain(){
    if(!window.AETHER_VOICE_LOOP||!window.AETHER_ORB||send.disabled)return;
    const mic=document.getElementById('voice-input');
    if(!mic||mic.classList.contains('is-listening'))return;
    window.setTimeout(()=>{
      if(window.AETHER_VOICE_LOOP&&window.AETHER_ORB&&!send.disabled&&!mic.classList.contains('is-listening'))mic.click();
    },450);
  }
  new MutationObserver(()=>{
    if(!waiting||send.disabled)return;waiting=false;
    const all=chatBox.querySelectorAll('.message-content'),last=all[all.length-1];
    if(last)speak(last.textContent).finally(listenAgain);
    else listenAgain();
  }).observe(send,{attributes:true,attributeFilter:['disabled']});
  window.AETHER_VOICE_LISTEN_AGAIN=listenAgain;
})();
