Cube - Google answers (browser extension)
==============================================
What it does: when you ask Cube something it does not understand, Cube opens a Google search.
This extension takes a PICTURE of Google's answer box on that page (AI Overview, or the first answer card such as match times),
sends it to Cube on your own computer (127.0.0.1, nothing leaves your machine), and closes the tab.
If Google has no answer box, the tab stays open with the normal results.

Permissions: Chrome only lets an extension take a picture of a tab if it has "access to all sites". The code uses it only for that picture,
on search pages Cube opened (the address has &cube=...).

Snap Chromium (Ubuntu) cannot open hidden folders, so load it from a normal folder such as ~/cube-extension.
After updating the files, press "Reload" on the extension in chrome://extensions.

Install (Chrome / Edge / Brave):  open chrome://extensions  ->  turn on "Developer mode"  ->  "Load unpacked"  ->  choose this "extension" folder.
Install (Firefox):  open about:debugging#/runtime/this-firefox  ->  "Load Temporary Add-on"  ->  choose manifest.json
                    (Firefox removes temporary add-ons when it closes; a signed version is needed to keep it.)

Limits: Google changes its page often, so the reader may stop finding the box; it only works on the Google domains listed in manifest.json
(add yours under "matches"). Google shows the AI Overview only for some searches and some regions.

Debug: after every search Cube saves the page STRUCTURE (tags, class names, the first few words of each block) to ~/.cache/cube-companion/last_search_debug.json
on your own computer. It is only used to fix the reader when Google changes its layout.
