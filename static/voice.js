/* AETHER voice add-on: speaks replies out loud. Works alongside app.js (no edits to it). */
(function () {
  const synth = window.speechSynthesis;
  const chatEl = document.getElementById('chat');
  const formEl = document.getElementById('form');
  const settingsBtn = document.getElementById('settingsBtn');
  if (!synth || !chatEl || !formEl) return;

  const KEY = 'aether-voice-on';
  let on = true;
  try { on = localStorage.getItem(KEY) !== '0'; } catch (e) {}
  let pendingUntil = 0;
  let voice = null;

  const ICON_ON = '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M11 5 6 9H3v6h3l5 4z"/><path d="M15.5 8.5a5 5 0 0 1 0 7"/><path d="M18.5 5.5a9 9 0 0 1 0 13"/></svg>';
  const ICON_OFF = '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M11 5 6 9H3v6h3l5 4z"/><path d="m16 9 5 6M21 9l-5 6"/></svg>';

  function pickVoice() {
    const all = synth.getVoices();
    if (!all.length) return;
    const lang = (navigator.language || 'en').slice(0, 2).toLowerCase();
    const same = all.filter(v => v.lang.toLowerCase().startsWith(lang));
    const pool = same.length ? same : all;
    voice = pool.find(v => /female|zira|samantha|aria|jenny|heera|veena|neural|google/i.test(v.name)) || pool[0] || null;
  }
  pickVoice();
  synth.addEventListener('voiceschanged', pickVoice);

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
    if (cur.trim()) out.push(cur);
    return out;
  }

  function setState(s) {
    const cur = document.body.dataset.aetherState;
    if (s === 'responding' || cur === 'responding') document.body.dataset.aetherState = s;
  }

  function stop() {
    synth.cancel();
    setState('idle');
  }

  function speak(raw) {
    if (!on) return;
    const text = clean(raw);
    if (!text) return;
    synth.cancel();
    const list = chunks(text);
    list.forEach((part, i) => {
      const u = new SpeechSynthesisUtterance(part.trim());
      if (voice) { u.voice = voice; u.lang = voice.lang; }
      u.pitch = 1.15;
      u.rate = 1;
      if (i === 0) u.onstart = () => setState('responding');
      if (i === list.length - 1) { u.onend = () => setState('idle'); u.onerror = () => setState('idle'); }
      synth.speak(u);
    });
  }

  /* Mute / unmute button in the top bar */
  const btn = document.createElement('button');
  btn.type = 'button';
  btn.id = 'voiceToggle';
  btn.className = 'refresh-btn';
  function paint() {
    btn.innerHTML = on ? ICON_ON : ICON_OFF;
    btn.title = on ? 'Voice on (tap to mute)' : 'Voice off (tap to unmute)';
    btn.setAttribute('aria-label', btn.title);
    btn.setAttribute('aria-pressed', String(on));
  }
  paint();
  btn.addEventListener('click', () => {
    on = !on;
    try { localStorage.setItem(KEY, on ? '1' : '0'); } catch (e) {}
    if (!on) stop();
    paint();
  });
  if (settingsBtn && settingsBtn.parentNode) settingsBtn.parentNode.insertBefore(btn, settingsBtn);

  /* Know when a fresh reply is coming (not old chat history) */
  formEl.addEventListener('submit', () => { stop(); pendingUntil = Date.now() + 30000; });
  chatEl.addEventListener('click', e => {
    const a = e.target.closest('[data-action="regenerate"]');
    if (!a) return;
    const msg = a.closest('.message');
    if (!msg) return;
    stop();
    msg.dataset.live = '1';
    msg.dataset.spoken = (msg.querySelector('.message-content') || {}).textContent || '';
  }, true);
  ['clear', 'homeBtn'].forEach(id => {
    const el = document.getElementById(id);
    if (el) el.addEventListener('click', stop);
  });
  window.addEventListener('pagehide', () => synth.cancel());

  function check() {
    const msgs = chatEl.querySelectorAll('.message.assistant');
    msgs.forEach(el => {
      if (!el.dataset.live || el.classList.contains('typing')) return;
      const t = (el.querySelector('.message-content') || {}).textContent || '';
      if (!t || t === el.dataset.spoken) return;
      el.dataset.spoken = t;
      if (/^AETHER could not reply/.test(t)) return;
      speak(t);
    });
  }

  new MutationObserver(muts => {
    for (const m of muts) {
      m.addedNodes.forEach(n => {
        if (n.nodeType === 1 && n.classList.contains('message') && n.classList.contains('assistant') && Date.now() < pendingUntil) {
          n.dataset.live = '1';
          pendingUntil = 0;
        }
      });
    }
    check();
  }).observe(chatEl, { childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: ['class'] });
})();
