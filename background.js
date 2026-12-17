const MATCHES = ['http://*/*', 'https://*/*'];
const SCRIPTS = [
  {id: 'tabs-test-focus-guard', js: ['guard.js'], world: 'MAIN'},
  {id: 'tabs-test-focus-bridge', js: ['bridge.js'], world: 'ISOLATED'},
];

let pending = Promise.resolve();
function queue(task) {
  const result = pending.then(task);
  pending = result.catch(() => {});
  return result;
}

async function isEnabled() {
  const stored = await chrome.storage.local.get({enabled: true});
  return stored.enabled === true;
}

async function ensureScripts() {
  const existing = await chrome.scripting.getRegisteredContentScripts({ids: SCRIPTS.map(s => s.id)});
  const byId = new Map(existing.map(s => [s.id, s]));
  for (const script of SCRIPTS) {
    const definition = {
      ...script,
      matches: MATCHES,
      runAt: 'document_start',
      persistAcrossSessions: true,
      allFrames: true,
      matchOriginAsFallback: true,
    };
    const current = byId.get(script.id);
    if (!current) {
      await chrome.scripting.registerContentScripts([definition]);
    } else if (JSON.stringify([...current.matches].sort()) !== JSON.stringify([...MATCHES].sort()) ||
               !current.allFrames || !current.matchOriginAsFallback || current.world !== script.world) {
      await chrome.scripting.updateContentScripts([definition]);
    }
  }
}

async function setBadge(enabled) {
  await chrome.action.setBadgeText({text: enabled ? 'ON' : 'OFF'});
  await chrome.action.setBadgeBackgroundColor({color: enabled ? '#19b895' : '#566174'});
}

chrome.runtime.onInstalled.addListener(() => {
  queue(async () => {
    await ensureScripts();
    await setBadge(await isEnabled());
  }).catch(console.error);
});

chrome.runtime.onStartup.addListener(() => {
  queue(async () => {
    await ensureScripts();
    await setBadge(await isEnabled());
  }).catch(console.error);
});

chrome.runtime.onMessage.addListener((message, _sender, respond) => {
  if (!message || !['get-status', 'set-status'].includes(message.type)) return false;
  queue(async () => {
    await ensureScripts();
    if (message.type === 'get-status') {
      const enabled = await isEnabled();
      await setBadge(enabled);
      return {enabled};
    }
    if (typeof message.enabled !== 'boolean') throw new Error('Invalid toggle state');
    await chrome.storage.local.set({enabled: message.enabled});
    await setBadge(message.enabled);
    return {enabled: message.enabled};
  }).then(data => respond({ok: true, ...data}))
    .catch(error => respond({ok: false, error: String(error)}));
  return true;
});
