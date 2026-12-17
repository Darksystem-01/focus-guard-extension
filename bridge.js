// Storage is available in this isolated world. Send updates to the MAIN world.
(() => {
  if (window.__focusGuardBridgeInstalledV15) return;
  window.__focusGuardBridgeInstalledV15 = true;
  const STATE_EVENT = '__focus_guard_state_v14__';
  let currentState;

  function applyState(enabled) {
    currentState = enabled;
    window.dispatchEvent(new CustomEvent(STATE_EVENT, {detail: enabled}));
  }

  window.addEventListener('__focus_guard_ready_v14__', () => {
    if (typeof currentState === 'boolean') applyState(currentState);
  });

  chrome.storage.local.get({enabled: true}).then(({enabled}) => {
    applyState(enabled === true);
  });

  chrome.storage.onChanged.addListener((changes, area) => {
    if (area === 'local' && changes.enabled) {
      applyState(changes.enabled.newValue === true);
    }
  });
})();
