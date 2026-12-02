// settings.js: user settings arrive as JSON from the browser and are merged over defaults.
const DEFAULTS = { theme: { mode: "light", accent: "blue" }, notifications: { email: true, sms: false }, tags: [] };
const FORBIDDEN = new Set(["__proto__", "constructor", "prototype"]);

function isPlainObject(v) {
  return v !== null && typeof v === "object" && !Array.isArray(v);
}

// Deep merge: nested objects merge, arrays and other values replace. Keys that could reach
// Object.prototype are dropped, because `user` is untrusted input.
function mergeSettings(defaults, user) {
  const out = {};
  for (const [k, v] of Object.entries(defaults)) out[k] = isPlainObject(v) ? mergeSettings(v, {}) : v;
  if (!isPlainObject(user)) return out;
  for (const k of Object.keys(user)) {
    if (FORBIDDEN.has(k)) continue;
    const v = user[k];
    out[k] = isPlainObject(v) && isPlainObject(out[k]) ? mergeSettings(out[k], v) : v;
  }
  return out;
}

function settingsFor(userJson) {
  return mergeSettings(DEFAULTS, JSON.parse(userJson));
}

module.exports = { DEFAULTS, mergeSettings, settingsFor };
