/* New home screen : greeting and falling snow, rain or stars by season. */
(function(){
  if(window.AETHER_TEAL)return; /* app uses the 2.0 sample screen */
  const chatBox=document.getElementById('chat');
  const month=new Date().getMonth();
  const kind=(month>=10||month<=1)?'snow':(month>=5&&month<=8)?'rain':'stars';
  const canvas=document.createElement('canvas');canvas.id='snow';
  const toggle=document.createElement('button');toggle.id='snow-toggle';toggle.type='button';
  toggle.textContent={snow:'❄',rain:'☂',stars:'✦'}[kind];toggle.setAttribute('aria-label','Animation on or off');
  document.body.append(canvas,toggle);
  const ctx=canvas.getContext('2d');
  let on=!matchMedia('(prefers-reduced-motion: reduce)').matches;
  try{const saved=localStorage.getItem('aether-anim');if(saved)on=saved==='on';}catch(e){}
  let frame=0,last=0;
  const drops=Array.from({length:window.AETHER_APP?30:55},()=>({x:Math.random(),y:Math.random(),r:.7+Math.random()*2.2,s:.4+Math.random()}));
  const app=!!window.AETHER_APP;
  const resize=()=>{canvas.width=innerWidth;canvas.height=innerHeight;};
  addEventListener('resize',resize);resize();
  function draw(time){
    frame=requestAnimationFrame(draw);
    if(time-last<(app?41:33))return;last=time;
    const w=canvas.width,h=canvas.height;ctx.clearRect(0,0,w,h);
    for(const d of drops){
      if(kind!=='stars'){d.y+=d.s*(kind==='rain'?.018:.0022)*(app?1.25:1);if(d.y>1){d.y=0;d.x=Math.random();}}
      const x=d.x*w+(kind==='snow'?Math.sin(time/900+d.r*9)*10:0),y=d.y*h;
      ctx.globalAlpha=kind==='stars'?.25+.5*Math.abs(Math.sin(time/1100*d.s+d.x*9)):.65;
      if(kind==='rain'){ctx.fillStyle='#9fd4ff';ctx.fillRect(x,y,1,9+d.r*3);}
      else{ctx.fillStyle='#fff';ctx.beginPath();ctx.arc(x,y,d.r,0,7);ctx.fill();}
    }
  }
  function greetingForNow(){
    const hour=new Date().getHours();
    if(hour>=0&&hour<6)return 'Night owl';
    if(hour>=6&&hour<12)return 'Good morning';
    if(hour>=12&&hour<17)return 'Good afternoon';
    return 'Good evening';
  }
  function refresh(){
    const welcome=chatBox.querySelector('.welcome'),home=!!welcome;
    if(welcome){
      const target=welcome.querySelector('.welcome-copy')||welcome;
      let hello=target.querySelector('.home-hello');
      if(!hello){hello=document.createElement('div');hello.className='home-hello';target.prepend(hello);}
      hello.textContent=greetingForNow();
    }
    toggle.hidden=!home;
    const run=home&&on&&!document.hidden;canvas.hidden=!run;
    if(run&&!frame)frame=requestAnimationFrame(draw);
    if(!run&&frame){cancelAnimationFrame(frame);frame=0;}
  }
  toggle.onclick=()=>{on=!on;try{localStorage.setItem('aether-anim',on?'on':'off');}catch(e){}refresh();};
  new MutationObserver(refresh).observe(chatBox,{childList:true});
  document.addEventListener('visibilitychange',refresh);
  refresh();
  window.setInterval(refresh,60*1000);
})();
