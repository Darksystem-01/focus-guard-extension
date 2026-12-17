const OLD_SCRIPT_IDS = ['tabs-test-focus-guard', 'tabs-test-focus-bridge'];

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

async function removeOldScripts() {
  const existing = await chrome.scripting.getRegisteredContentScripts({ids: OLD_SCRIPT_IDS});
  if (existing.length) {
    await chrome.scripting.unregisterContentScripts({ids: existing.map(script => script.id)});
  }
}

async function setBadge(enabled) {
  await chrome.action.setBadgeText({text: enabled ? 'ON' : 'OFF'});
  await chrome.action.setBadgeBackgroundColor({color: enabled ? '#19b895' : '#566174'});
}

chrome.runtime.onInstalled.addListener(() => {
  queue(async () => {
    await removeOldScripts();
    await setBadge(await isEnabled());
  }).catch(console.error);
});

chrome.runtime.onStartup.addListener(() => {
  queue(async () => {
    await removeOldScripts();
    await setBadge(await isEnabled());
  }).catch(console.error);
});

chrome.runtime.onMessage.addListener((message, _sender, respond) => {
  if (!message || !['get-status', 'set-status'].includes(message.type)) return false;
  queue(async () => {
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
