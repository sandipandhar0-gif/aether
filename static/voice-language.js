/* AETHER multilingual voice layer: uses the installed Android TTS engine, no extra API key. */
(function () {
  const SCRIPT_LOCALES = [
    [/[\u0980-\u09ff]/g, 'bn-IN'],
    [/[\u0900-\u097f]/g, 'hi-IN'],
    [/[\u0b80-\u0bff]/g, 'ta-IN'],
    [/[\u0c00-\u0c7f]/g, 'te-IN'],
    [/[\u0c80-\u0cff]/g, 'kn-IN'],
    [/[\u0d00-\u0d7f]/g, 'ml-IN'],
    [/[\u0a80-\u0aff]/g, 'gu-IN'],
    [/[\u0a00-\u0a7f]/g, 'pa-IN'],
    [/[\u0b00-\u0b7f]/g, 'or-IN'],
    [/[\u0600-\u06ff]/g, 'ur-PK'],
    [/[\u3040-\u30ff]/g, 'ja-JP'],
    [/[\u4e00-\u9fff]/g, 'zh-CN'],
    [/[\uac00-\ud7af]/g, 'ko-KR'],
    [/[\u0400-\u04ff]/g, 'ru-RU']
  ];
  const BENGALI_LATIN = new Set('ami tumi tui apni amra tomra ora amar tomar amader tomader kemon acho achho achi achis achen bhalo valo khub keno ki kothay kokhon kivabe korbo korchi korchho korcho hocche hochhe hobe hoye geche jabo jachhi bolchi bolo shono dekho bhai bon baba ma didi dada eta ota kintu bujhte parchi'.split(' '));
  const HINDI_LATIN = new Set('main mujhe mera meri tum tumhe tera teri aap hum hamara kya kyu kyun kaise kaha kab hai hain ho hun nahi nahin haan acha accha theek thik kar karo raha rahi rahe karna karunga batao bata bolo suno dekho chalo yaar mein mujheko aapko kyunki'.split(' '));
  let languageCache = null;

  function detectLanguage(text) {
    const value = String(text || '');
    let best = { count: 0, lang: 'en-IN' };
    for (const [pattern, lang] of SCRIPT_LOCALES) {
      const matches = value.match(pattern);
      const count = matches ? matches.length : 0;
      if (count > best.count) best = { count, lang };
    }
    if (best.count) return best.lang;
    const words = value.toLowerCase().match(/[a-z]+/g) || [];
    let bengali = 0, hindi = 0;
    for (const word of words) {
      if (BENGALI_LATIN.has(word)) bengali++;
      if (HINDI_LATIN.has(word)) hindi++;
    }
    if (bengali >= 2 && bengali > hindi) return 'bn-IN';
    if (hindi >= 2 && hindi > bengali) return 'hi-IN';
    return 'en-IN';
  }

  async function supportedLanguages(plugin) {
    if (!plugin || typeof plugin.getSupportedLanguages !== 'function') return [];
    if (!languageCache) {
      languageCache = plugin.getSupportedLanguages()
        .then(result => Array.isArray(result?.languages) ? result.languages : [])
        .catch(() => []);
    }
    return languageCache;
  }

  async function resolveLanguage(plugin, requested) {
    const languages = await supportedLanguages(plugin);
    if (!languages.length) return requested;
    const exact = languages.find(lang => String(lang).toLowerCase() === requested.toLowerCase());
    if (exact) return exact;
    const base = requested.split('-')[0].toLowerCase();
    const sameLanguage = languages.find(lang => String(lang).toLowerCase().split('-')[0] === base);
    if (sameLanguage) return sameLanguage;
    return languages.find(lang => /^en(-|$)/i.test(lang)) || requested;
  }

  function cleanSpeech(text) {
    return String(text || '')
      .replace(/\x60{3}[\s\S]*?\x60{3}/g, ' code is on screen. ')
      .replace(/https?:\/\/\S+/g, ' link ')
      .replace(/[*#_>|~]/g, ' ')
      .replace(/[\u{1F000}-\u{1FFFF}\u{2600}-\u{27BF}\u{FE0F}]/gu, '')
      .replace(/\s+/g, ' ')
      .trim()
      .slice(0, 2200);
  }

  function sentenceParts(text) {
    const sentences = text.match(/[^.!?।॥]+[.!?।॥]?/gu) || [text];
    const parts = [];
    for (const sentence of sentences) {
      let rest = sentence.trim();
      while (rest.length > 210) {
        let cut = rest.lastIndexOf(' ', 210);
        if (cut < 80) cut = 210;
        parts.push(rest.slice(0, cut).trim());
        rest = rest.slice(cut).trim();
      }
      if (rest) parts.push(rest);
    }
    return parts;
  }

  async function speak(text, plugin) {
    if (!plugin || typeof plugin.speak !== 'function') return;
    const clean = cleanSpeech(text);
    if (!clean) return;
    await plugin.stop().catch(() => {});
    const parts = sentenceParts(clean);
    for (let i = 0; i < parts.length; i++) {
      const lang = await resolveLanguage(plugin, detectLanguage(parts[i]));
      await plugin.speak({ text: parts[i], lang, rate: 0.96, pitch: 1.0, volume: 1.0 });
      if (i < parts.length - 1) await new Promise(resolve => window.setTimeout(resolve, 110));
    }
  }

  window.AETHERVoice = { detectLanguage, speak, resetLanguageCache: () => { languageCache = null; } };
})();