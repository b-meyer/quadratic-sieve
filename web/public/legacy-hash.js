// Redirects legacy hash URLs (#metrics, #metrics/<sub>, #algorithm?..., #log?...) to the path routes
// before the prerendered page hydrates. #metrics opens Home in Detailed mode (?detailed=1). Kept in sync with src/lib/legacyHash.ts (the in-app fallback).
(function () {
  var m = /^#(metrics|algorithm|log)(?:\/([^?]*))?(?:\?(.*))?$/.exec(location.hash);
  if (!m) return;
  if (m[1] === 'metrics') {
    location.replace('/?' + (m[3] ? m[3] + '&' : '') + 'detailed=1');
    return;
  }
  location.replace('/' + m[1] + (m[3] ? '?' + m[3] : ''));
})();
