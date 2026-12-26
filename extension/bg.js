// Passes the text content.js read on Cube's search tab to Cube (127.0.0.1 only) and closes the tab.
chrome.runtime.onMessage.addListener((msg, sender) => {
  if (!msg || !sender.tab || msg.type !== "cube-overview") return;
  const tabId = sender.tab.id;
  fetch("http://127.0.0.1:47653/overview", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ id: msg.id, found: msg.found, text: msg.text, kind: msg.kind, debug: msg.debug })
  }).catch(() => {}).finally(() => { if (msg.found) chrome.tabs.remove(tabId).catch(() => {}); });   // nothing read: leave the results open for you
});
