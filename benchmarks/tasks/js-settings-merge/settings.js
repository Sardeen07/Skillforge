// settings.js: user settings arrive as JSON from the browser and are merged over defaults.
const DEFAULTS = { theme: { mode: "light", accent: "blue" }, notifications: { email: true, sms: false }, tags: [] };

// Today the merge is shallow, so {"theme": {"mode": "dark"}} loses the default accent.
function mergeSettings(defaults, user) {
  return Object.assign({}, defaults, user);
}

function settingsFor(userJson) {
  return mergeSettings(DEFAULTS, JSON.parse(userJson));
}

module.exports = { DEFAULTS, mergeSettings, settingsFor };
