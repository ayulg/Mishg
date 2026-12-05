// External navigation replaces only the current history entry.
export const NEUTRAL_URL = 'https://www.tiktok.com/';
let leaving = false;
const cleanupCallbacks = new Set();

// Future forms and authenticated sessions should register synchronous cleanup
// (clear drafts, revoke object URLs, abort requests, clear in-memory credentials).
export function registerExitCleanup(callback) {
  cleanupCallbacks.add(callback);
  return () => cleanupCallbacks.delete(callback);
}

export function quickExit() {
  if (leaving) return;
  leaving = true;
  // Remove sensitive content before navigating, even if the destination is slow.
  document.body.style.visibility = 'hidden';
  document.title = 'Search';
  for (const cleanup of [...cleanupCallbacks]) {
    try { cleanup(); } catch { /* Exit must proceed even if cleanup fails. */ }
  }
  cleanupCallbacks.clear();
  document.body.replaceChildren();
  window.location.replace(NEUTRAL_URL);
}

// If a browser restores this exited document from its back/forward cache,
// keep it blank and immediately repeat the replacement navigation.
export function installExitRestoreGuard() {
  window.addEventListener('pageshow', () => {
    if (leaving) {
      document.body.replaceChildren();
      window.location.replace(NEUTRAL_URL);
    }
  });
}
