# Cube (كيوب)

A free desktop companion for office workers, speaking funny Egyptian Arabic. Cube is a small animated robot that walks around your screen,
reminds you to drink water, stand up and rest your eyes, keeps your tasks, shows prayer times, plays short games and opens sites for you.

- **Family:** call Cube's big and little brother and watch them play ping-pong, tennis, volleyball, basketball, football and three-player games.
- **Styles:** Cube and his brothers each have their own look. The brothers start as Cube in other colours, and there are ready-made sports outfits.
- **Sleep:** pick a time and he pulls a bed out of his backpack; no reminders until he wakes.
- **Reactions:** furious, in love, proud, crying, hot, cold, shy and bored, each with its own colour and animation (the brothers keep their colours).
- **Prayer popup:** a big popup at the time of the adhan.
- **Dominoes:** against one, two or three of the family; with four players each takes a side of the table.
- **Stays out of the way:** any cube stops while the mouse is on it, and can be dragged. Hide Cube and it stays hidden until you call it back; "go home" sends all three away but keeps the program running, so timed tasks and the adhan still pop up.
- **Friends (optional, off by default):** add each other by username or invite code, send short messages that your Cube carries to their screen, and play X-O. See the privacy page; the relay is in `relay/`.
- **One-click update:** once a day Cube asks GitHub for the newest version number. Press the button and Cube downloads it, checks it, installs it and restarts; nothing is downloaded before you press. A source checkout (a folder with `.git`) only gets the download page. The check can be switched off in the settings.
- **Snooze countdown:** a snoozed reminder shows a small timer and stays quiet until it ends.

Linux first (tested on Ubuntu 24.04, GNOME, Wayland through XWayland). The Windows build is experimental.

**Website:** https://sala7webdev.github.io/cube-companion/

## Download

- **Windows** (experimental): [CubeSetup.exe](https://github.com/sala7webdev/cube-companion/releases/latest/download/CubeSetup.exe)
- **Linux**: [Cube-linux.tar.gz](https://github.com/sala7webdev/cube-companion/releases/latest/download/Cube-linux.tar.gz), then follow "Run" below.

## Run

```bash
sudo apt install python3-gi python3-gi-cairo python3-cairo gir1.2-gtk-3.0 gir1.2-rsvg-2.0 fonts-noto-core ffmpeg
```

```bash
bash run_cube.sh
```

Click any cube for its menu, right-click for quick actions, drag one up and let go to watch it fall. The shortcut Ctrl+Alt+C opens the request box and calls a hidden Cube back; so does starting the program again. To close it completely use «اقفل البرنامج» in the menu.

## Questions and answers

Ask a question and Cube answers in its own window, with numbered sources and their dates. No browser extension, key or account.

- Exchange rates ([Rates By Exchange Rate API](https://www.exchangerate-api.com)), latest software versions (nodejs.org, python.org, php.net, npm, PyPI) and "who / where is" (Wikipedia) come straight from the source.
- Other questions: Cube searches (DuckDuckGo, or Bing), reads the best pages and asks [Pollinations](https://pollinations.ai), a free AI service, to sum them up. It allows one reply every 45 seconds per network; in between, Cube shows sentences from the pages.
- AI answers can be wrong. Your question and extracts from the pages are sent to Pollinations, so do not type secrets.

## Adhan sound

No recording ships with this repository; Cube plays a calm chime. Put your own audio files in `adhan/` (see [adhan/README.txt](adhan/README.txt)).

## Editing what Cube says

`python3 lines_sheet.py export` writes `lines_sheet.csv`; edit it, then `python3 lines_sheet.py import`.

## License

[MIT](LICENSE)
