// Redirects legacy hash URLs (#metrics, #metrics/<sub>, #algorithm?..., #log?...) to the path routes
// before the prerendered page hydrates. Kept in sync with src/lib/legacyHash.ts (the in-app fallback).
(function () {
  var m = /^#(metrics|algorithm|log)(?:\/([^?]*))?(?:\?(.*))?$/.exec(location.hash);
  if (!m) return;
  location.replace((m[1] === 'metrics' ? '/' : '/' + m[1]) + (m[3] ? '?' + m[3] : ''));
})();
