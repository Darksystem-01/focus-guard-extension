(() => {
  if (window.__focusGuardInstalledV15) return;
  Object.defineProperty(window, '__focusGuardInstalledV15', {value: true});
  // Keep listeners installed in every tab. OFF lets browser events through.
  let enabled = true;
  const nativeAdd = EventTarget.prototype.addEventListener;
  const windowSignals = ['blur', 'focus', 'pageshow', 'pagehide'];
  const documentSignals = ['visibilitychange', 'freeze', 'resume'];

  nativeAdd.call(window, '__focus_guard_state_v14__', event => {
    if (typeof event.detail === 'boolean') enabled = event.detail;
  }, true);

  for (const name of windowSignals) {
    nativeAdd.call(window, name, event => {
      if (enabled) event.stopImmediatePropagation();
    }, true);
  }
  for (const name of documentSignals) {
    nativeAdd.call(document, name, event => {
      if (enabled) event.stopImmediatePropagation();
    }, true);
  }
  nativeAdd.call(window, 'mouseout', event => {
    if (enabled && !event.relatedTarget && !event.toElement) {
      event.stopImmediatePropagation();
    }
  }, true);

  for (const [name, guardedValue] of [
    ['hidden', false],
    ['visibilityState', 'visible'],
    ['webkitHidden', false],
    ['webkitVisibilityState', 'visible'],
  ]) {
    const descriptor = Object.getOwnPropertyDescriptor(Document.prototype, name);
    if (!descriptor?.configurable || typeof descriptor.get !== 'function') continue;
    Object.defineProperty(Document.prototype, name, {
      configurable: true,
      enumerable: descriptor.enumerable,
      get() { return enabled ? guardedValue : descriptor.get.call(this); },
    });
  }

  const focus = Object.getOwnPropertyDescriptor(Document.prototype, 'hasFocus');
  if (focus?.configurable && typeof focus.value === 'function') {
    Object.defineProperty(Document.prototype, 'hasFocus', {
      configurable: true,
      enumerable: focus.enumerable,
      writable: true,
      value: function hasFocus() {
        return enabled ? true : focus.value.call(this);
      },
    });
  }

  if (location.hostname === 'udityaprakash.github.io' &&
      location.pathname.startsWith('/tab-switch-counter/')) {
    nativeAdd.call(document, 'DOMContentLoaded', () => {
      const original = window.increment;
      if (typeof original === 'function') {
        window.increment = function (...args) {
          if (!enabled) return original.apply(this, args);
        };
      }
    }, {once: true});
  }

  window.dispatchEvent(new Event('__focus_guard_ready_v14__'));
})();
