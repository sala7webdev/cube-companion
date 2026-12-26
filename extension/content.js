// Runs only on a Google results page that Cube opened (the URL carries &cube=<id>).
(function () {
  const id = new URLSearchParams(location.search).get("cube");
  if (!id) return;
  const HEAD = /(^|\s)(AI Overview|نظرة عامة (مقدّمة |مقدمة |)(من|بواسطة) الذكاء الاصطناعي|لمحة (عامة )?(من|بالذكاء)[^\n]{0,20}الذكاء الاصطناعي|نظرة عامة بالذكاء الاصطناعي|Aperçu IA|KI-Überblick|Resumen creado por IA)/i;
  const NOISE = /^(feedback|see more|more|all times are in|إرسال ملاحظات|المزيد|show more|show less|thank you|your feedback|ai responses may include mistakes|learn more|عرض المزيد|عرض أقل|شكرًا|قد تتضمّن|مزيد من المعلومات|\d+ sites?)/i;

  function findOverview() {
    const heads = [...document.querySelectorAll("h1,h2,h3,div[role=heading],span,div")]
      .filter(e => e.children.length <= 2 && e.textContent.trim().length < 60 && HEAD.test(e.textContent.trim()));
    for (const h of heads) {
      let n = h;
      for (let i = 0; i < 9 && n && n.parentElement; i++) {
        n = n.parentElement;
        const t = (n.innerText || "").trim();
        if (t.length > 6000) break;
        if (t.length > 200 && !n.querySelector("#search, #rso, #main")) return n;
      }
    }
    return null;
  }

  // No AI Overview? Take the first rich answer on the page (a sports card, weather, a featured snippet, a knowledge panel...).
  const RICH = ".sports-app,[data-sports-app],[data-attrid],.xpdopen,.kp-wholepage,.vk_c,g-card-section,.ifM9O,[data-hveid][jscontroller] .card-section";
  function blocks(root) {                                          // the list of result blocks, in page order
    let c = root;
    while (c && c.children.length === 1) c = c.children[0];
    return c ? [...c.children] : [];
  }
  const isAd = n => !!n.closest("#tads,#bottomads,[data-text-ad]");
  function findCard() {
    const root = document.querySelector("#rso") || document.querySelector("#center_col") || document.querySelector("#main");
    if (!root) return null;
    const ok = n => { if (!n || isAd(n)) return false; const t = (n.innerText || "").trim(); return t.length > 40 && t.length < 4000; };
    for (const n of root.querySelectorAll(RICH)) if (ok(n) && !n.parentElement.closest(RICH)) return n;     // outermost rich block, first in page order
    for (const b of blocks(root)) {                                 // else: the very first block, if it is not just a link result
      if (!ok(b)) continue;
      if (/^(people also ask|related searches|videos|images|short videos|ai mode)/i.test((b.innerText || "").trim())) continue;
      return b;
    }
    const h = [...root.querySelectorAll("a h3")].find(x => !isAd(x));    // else: the first ordinary result, its title and snippet
    return h ? h.closest(".g, [data-hveid]") || h.closest("a").parentElement : null;
  }
  function describe() {                                             // structure only (tags, classes, first words): helps fix the reader when Google changes its page
    const root = document.querySelector("#rso") || document.querySelector("#center_col") || document.querySelector("#main");
    const bl = root ? blocks(root).slice(0, 8).map(b => ({ tag: b.tagName, id: b.id, cls: String(b.className).slice(0, 80), attrs: [...b.attributes].map(a => a.name).filter(n => /^(data-|jsname|jscontroller)/.test(n)).slice(0, 6), len: (b.innerText || "").length, head: (b.innerText || "").trim().slice(0, 60), rich: !!b.querySelector(RICH), h3: b.querySelectorAll("a h3").length })) : [];
    return { url: location.hostname, root: root ? root.id : null, blocks: bl, hasOverview: !!findOverview() };
  }
  function clean(node) {
    const lines = (node.innerText || "").split(/\n+/).map(s => s.trim()).filter(Boolean);
    const out = [];
    for (const l of lines) {
      if (HEAD.test(l) && l.length < 60) continue;
      if (NOISE.test(l) || l.length < 2) continue;
      if (/^https?:\/\/| › /.test(l)) continue;          // the address line above a result
      out.push(l);
    }
    return out.join("\n").slice(0, 5000);
  }
  function expand(node) {                // open "Show more" once so the text is complete
    const b = [...node.querySelectorAll("[role=button],button")].find(x => /^(show more|عرض المزيد)/i.test((x.innerText || "").trim()));
    if (b) b.click();
  }

  let tries = 0, last = "", stable = 0, expanded = false, done = false, cardLast = "", cardStable = 0;
  function finish(node, kind) {
    if (done) return; done = true;
    let debug = null, text = "";
    try { debug = describe(); debug.kind = kind; debug.found = !!node; } catch (e) {}
    if (node) try { text = clean(node); } catch (e) { if (debug) debug.error = String(e); }
    chrome.runtime.sendMessage({ type: "cube-overview", id, found: !!text, text, kind, debug });
  }
  const timer = setInterval(() => {
    tries++;
    const node = findOverview();
    let card = null;
    if (node) {
      if (!expanded) { expanded = true; expand(node); }
      const t = clean(node);
      stable = (t && t === last) ? stable + 1 : 0; last = t;
      if (t.length > 80 && stable >= 2) { clearInterval(timer); finish(node, "overview"); return; }
    } else if (tries >= 8) {                                        // ~3 s and still no AI Overview: look for the first rich result
      card = findCard();
      const t = card ? clean(card) : "";
      cardStable = (t && t === cardLast) ? cardStable + 1 : 0; cardLast = t;
      if (t.length > 20 && cardStable >= 2) { clearInterval(timer); finish(card, "card"); return; }
    }
    if (tries > 24) {                                               // ~10 s, then give up
      clearInterval(timer);
      finish(node || card, node ? "overview" : "card");
    }
  }, 400);
})();
