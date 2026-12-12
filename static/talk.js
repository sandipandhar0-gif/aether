/* AETHER talk mode: tap once, speak, and AETHER answers out loud.
   Website only. Loaded after app.js. Does not change the 🎙 voice input button. */
(function () {
  if (window.AETHER_APP === true || document.documentElement.classList.contains('is-app')) return;
  const form = document.getElementById('form');
  const input = document.getElementById('input');
  const chatEl = document.getElementById('chat');
  const statusEl = document.getElementById('voice-status');
  const micBtn = document.getElementById('voice-input');
  const composer = document.querySelector('.composer-bottom');
  if (!form || !input || !chatEl || !composer) return;

  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  const synth = window.speechSynthesis;
  const btn = document.createElement('button');
  btn.type = 'button';
  btn.id = 'talk-mode';
  btn.className = 'talk-btn';
  btn.setAttribute('aria-pressed', 'false');
  btn.setAttribute('aria-label', 'Talk mode');
  btn.title = 'Talk mode';
  btn.innerHTML = '<span aria-hidden="true">🗣</span>';
  if (micBtn && micBtn.parentNode === composer) composer.insertBefore(btn, micBtn);
  else composer.appendChild(btn);

  if (!SR) {
    btn.disabled = true;
    btn.title = 'Talk mode needs Chrome or Edge speech support';
    btn.setAttribute('aria-label', btn.title);
    return;
  }

  let talkOn = false;
  let rec = null;
  let sent = false;
  let speakToken = 0;
  let replyTimer = null;
  let guardTimer = null;

  function status(text) {
    if (statusEl) statusEl.textContent = text || '';
  }

  function paint() {
    btn.classList.toggle('is-talking', talkOn);
    btn.setAttribute('aria-pressed', String(talkOn));
    btn.title = talkOn ? 'Talk mode on (tap to stop)' : 'Talk mode';
    btn.setAttribute('aria-label', btn.title);
  }

  function clean(text) {
    return String(text || '')
      .replace(/```[\s\S]*?```/g, ' code block. ')
      .replace(/https?:\/\/\S+/g, ' link ')
      .replace(/[\u{1F000}-\u{1FFFF}\u{2600}-\u{27BF}\u{FE0F}]/gu, '')
      .replace(/[*_`#>~|]+/g, ' ')
      .replace(/\s+/g, ' ')
      .trim();
  }

  function chunks(text) {
    const parts = text.match(/[^.!?\n]+[.!?]*\s*/g) || [text];
    const out = [];
    let cur = '';
    for (const p of parts) {
      if ((cur + p).length > 180 && cur) { out.push(cur); cur = p; } else cur += p;
    }
    if (cur.trim()) out.push(cur.trim());
    return out;
  }

  function listen() {
    if (!talkOn) return;
    if (synth && synth.speaking) return;
    if (!rec) {
      rec = new SR();
      rec.lang = navigator.language || 'en-IN';
      rec.continuous = false;
      rec.interimResults = true;
      rec.onstart = () => {
        if (talkOn) status('Talk mode · listening…');
      };
      rec.onresult = (event) => {
        let finalText = '', interim = '';
        for (let i = 0; i < event.results.length; i++) {
          const part = event.results[i][0]?.transcript || '';
          if (event.results[i].isFinal) finalText += part;
          else interim += part;
        }
        if (interim.trim()) status('Hearing: ' + interim.trim());
        if (finalText.trim()) {
          const text = finalText.trim();
          try { rec.stop(); } catch (e) {}
          sendText(text);
        }
      };
      rec.onerror = (event) => {
        const err = event.error || 'unknown';
        if (err === 'no-speech') { status('I did not hear you · listening again…'); return; }
        if (err === 'aborted') return;
        if (err === 'not-allowed' || err === 'service-not-allowed') {
          stopTalk('Microphone is blocked · allow it in the site settings');
          return;
        }
        status('Talk mode paused · ' + err);
      };
      rec.onend = () => {
        if (!talkOn || sent) return;
        window.setTimeout(() => { if (talkOn && !sent) listen(); }, 300);
      };
    }
    try { rec.start(); } catch (e) {}
  }

  function sendText(text) {
    sent = true;
    input.value = text;
    input.dispatchEvent(new Event('input', { bubbles: true }));
    status('Sent: ' + text);
    form.requestSubmit();
  }

  function answer(raw) {
    const text = clean(raw);
    const token = ++speakToken;
    sent = false;
    if (guardTimer) { clearTimeout(guardTimer); guardTimer = null; }
    if (!synth || !text) {
      status('Listening again…');
      window.setTimeout(() => { if (talkOn) listen(); }, 600);
      return;
    }
    synth.cancel();
    const parts = chunks(text);
    if (!parts.length) { listen(); return; }
    status('AETHER is talking… tap 🗣 to stop');
    parts.forEach((part, i) => {
      const u = new SpeechSynthesisUtterance(part);
      u.pitch = 1.05;
      u.rate = 1;
      u.onend = u.onerror = () => {
        if (token !== speakToken) return;
        if (i !== parts.length - 1) return;
        if (guardTimer) { clearTimeout(guardTimer); guardTimer = null; }
        status('Listening…');
        window.setTimeout(() => { if (talkOn) listen(); }, 350);
      };
      synth.speak(u);
    });
    // Safety: some browsers stop sending speech events on long replies.
    guardTimer = window.setTimeout(() => {
      if (token !== speakToken || !talkOn) return;
      if (synth.speaking) { synth.cancel(); status('Listening…'); window.setTimeout(() => { if (talkOn) listen(); }, 350); }
    }, 120000);
  }

  const spoken = new WeakSet();
  new MutationObserver(() => {
    if (!talkOn || !sent) return;
    const replies = chatEl.querySelectorAll('.message.assistant:not(.typing)');
    const last = replies[replies.length - 1];
    if (!last || spoken.has(last)) return;
    const text = (last.querySelector('.message-content') || {}).textContent || '';
    if (!text.trim()) return;
    spoken.add(last);
    if (replyTimer) clearTimeout(replyTimer);
    replyTimer = window.setTimeout(() => answer(text), 150);
  }).observe(chatEl, { childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: ['class'] });

  function stopTalk(message) {
    talkOn = false;
    sent = false;
    speakToken++;
    if (replyTimer) { clearTimeout(replyTimer); replyTimer = null; }
    if (guardTimer) { clearTimeout(guardTimer); guardTimer = null; }
    if (synth) synth.cancel();
    try { if (rec) rec.stop(); } catch (e) {}
    paint();
    status(message || '');
  }

  btn.addEventListener('click', () => {
    if (talkOn) { stopTalk('Talk mode off'); return; }
    talkOn = true;
    sent = false;
    paint();
    listen();
  });

  window.addEventListener('pagehide', () => { if (talkOn) stopTalk(''); });
})();
