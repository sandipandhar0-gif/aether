/* AETHER 2.0 sample home screen (app only) with animated dot art. */
(function(){
  if(!window.AETHER_APP)return;
  window.AETHER_TEAL=true;
  const chatBox=document.getElementById('chat'),input=document.getElementById('input');
  const still=matchMedia('(prefers-reduced-motion: reduce)').matches;
  const rays=Array.from({length:70},(_,i)=>({a:(-105+i*3)*Math.PI/180,r:.75+Math.random()*.25,p:Math.random()*6.3,s:.5+Math.random()}));
  let canvas=null,frame=0,last=0;
  function draw(t){
    if(!canvas.isConnected||document.hidden){frame=0;return;}
    if(!still)frame=requestAnimationFrame(draw);
    if(t-last<33&&!still)return;last=t;
    const w=canvas.width=canvas.clientWidth,h=canvas.height=canvas.clientHeight,c=canvas.getContext('2d');
    const ox=w*.2,oy=h/2,len=Math.min(w*.5,h*.43);
    c.strokeStyle='rgba(47,211,208,.28)';c.fillStyle='#bffcf8';
    for(const d of rays){
      const a=d.a+Math.sin(t/2600+d.a*3)*.09,r=len*d.r*(1+.07*Math.sin(t/900+d.p));
      const x=ox+r*1.45*Math.cos(a),y=oy+r*Math.sin(a);
      const mx=(ox+x)/2+10,my=(oy+y)/2-8*Math.sin(t/1400+d.p);
      c.beginPath();c.moveTo(ox,oy);c.quadraticCurveTo(mx,my,x,y);c.stroke();
      c.fillRect(x-1.2,y-1.2,2.4,2.4);
      const k=(t/2400*d.s+d.p)%1,u=1-k;
      c.fillRect(u*u*ox+2*u*k*mx+k*k*x-1,u*u*oy+2*u*k*my+k*k*y-1,2,2);
    }
    c.fillStyle='#fff';c.beginPath();c.arc(ox,oy,3.5,0,7);c.fill();
  }
  const ask=text=>{input.value=text;input.focus();input.dispatchEvent(new Event('input',{bubbles:true}));};
  const cards=[['Snap & solve','Questions, notes',()=>document.getElementById('camera-btn')?.click()],
    ['Test yourself','Any topic',()=>ask('Quiz me on ')],
    ['Study plan','Exam dates',()=>ask('Make me a study plan for my exam on ')],
    ['Talk it out','Speak to Aether',()=>document.getElementById('voice-input')?.click()]];
  // The phone's own clock, so it follows each user's time zone.
  const hello=()=>{const h=new Date().getHours();return h<5?'Up late?':h<12?'Good morning':h<17?'Good afternoon':'Good evening';};
  const greet=()=>{const el=chatBox.querySelector('.teal-hello');if(el)el.textContent=hello();};
  setInterval(greet,60000);document.addEventListener('visibilitychange',greet);
  function build(){
    const welcome=chatBox.querySelector('.welcome');
    if(!welcome||welcome.querySelector('.teal'))return;
    const box=document.createElement('div');box.className='teal';
    box.innerHTML='<div class="teal-hello"></div><h2>What are we studying?</h2><div class="teal-panel"><span class="teal-tag">● READY</span><canvas aria-hidden="true"></canvas><div class="teal-foot"><span>Ask anything, any subject</span><span>AETHER 2.0</span></div></div><div class="teal-grid"></div>';
    for(const [title,note,run] of cards){
      const b=document.createElement('button'),small=document.createElement('small');b.type='button';
      small.textContent=note;b.append(title,small);
      b.addEventListener('click',e=>{e.stopPropagation();run();});
      box.querySelector('.teal-grid').append(b);
    }
    welcome.append(box);greet();canvas=box.querySelector('canvas');
    cancelAnimationFrame(frame);frame=requestAnimationFrame(draw);
  }
  new MutationObserver(build).observe(chatBox,{childList:true});
  document.addEventListener('visibilitychange',()=>{if(!document.hidden&&canvas?.isConnected&&!still){cancelAnimationFrame(frame);frame=requestAnimationFrame(draw);}});
  build();
})();
