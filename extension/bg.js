// Takes the picture of the search tab for content.js, passes it to Cube (127.0.0.1 only) and closes the tab.
chrome.runtime.onMessage.addListener((msg, sender, reply) => {
  if (!msg || !sender.tab) return;
  const tabId = sender.tab.id;
  if (msg.type === "cube-capture") {          // only our own content script on a search Cube opened can ask for this
    chrome.tabs.update(tabId, { active: true })
      .then(() => chrome.tabs.captureVisibleTab(sender.tab.windowId, { format: "png" }))
      .then(reply).catch(() => reply(null));
    return true;                              // answered later
  }
  if (msg.type !== "cube-overview") return;
  fetch("http://127.0.0.1:47653/overview", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ id: msg.id, found: msg.found, image: msg.image, kind: msg.kind, debug: msg.debug })
  }).catch(() => {}).finally(() => { if (msg.found) chrome.tabs.remove(tabId).catch(() => {}); });   // no Google answer: leave the results open for you
});
