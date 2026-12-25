---
name: owlight
description: Fix the dark mode of a web app, or add one. A script opens every page in a real browser, in the light and in the dark, and measures what cannot be seen - unreadable text, vanished icons, vanished or glaring borders, white pop-ups, a white flash on load, charts, fields, focus rings - with the file, the line and a colour that works. After the fix it looks again and makes a before-and-after page. Use when someone says "fix my dark mode", "add dark mode" or "dark theme", or that text, icons, menus or charts cannot be seen or stay white at night.
license: MIT
compatibility: Python 3.9 or newer, standard library only. Chrome, Chromium or Edge to look at the pages.
metadata:
  version: "0.1.3"
---

# owlight

A script does the looking. You mend the causes, and the script looks again. **Do not guess from the code which colours are wrong, and do not say it is fixed before the script has seen it.**

`SKILL` below means the folder this file is in. Write its full path instead. Run the commands from the folder of the app, in any shell. **On Windows write `python` instead of `python3`** (or `py -3`). Nothing needs to be installed. If there is no Python 3.9 or newer, tell the user and stop: do not install it without asking.

**Every command ends with a suggested next step**, with the paths filled in for this machine. Follow it. What the user says comes first. No questions are needed: decide, do it, and say what you did.

## 1. Look

Start the app the way the project does it (`npm run dev`), in the background, and leave it running. Then give its address. Plain HTML files need no server: give the folder.

```bash
python3 "SKILL/scripts/owlight.py" look http://localhost:5173
```

It takes about ten seconds to a minute. It follows the links, opens the menus, and lists the problems by cause: where it is, how it was measured, which line does it, what would mend it. **Open the picture it names**: the numbers in it are the numbers of the list. Exit code 1 means that there is something to mend, 0 that nothing is left, 3 that nobody has seen the pages.

Do this **before you change anything**. The first visit is the "before" that all later ones are compared with.

- If it says how the app turns dark and that is wrong, tell it: `--dark "click:Appearance"`, `--dark class:dark` or `--dark attr:data-theme=dark`.
- Pages it could not find: `--pages /,/settings,/orders/3`. A window that only one button opens: `--press "Add task"`.
- It looks at 12 pages at most. If it says "Not looked at yet", look at them as well before you call it done, with the command it names.
- A sign-in page: never ask for the password. `signin` opens a window where the user signs in by hand.
- It says "NOT SEEN" if there is no browser, if a sandbox stops it, or if the browser gave no picture of a page. Try once more outside the sandbox. If that is not possible, work from the list it makes of the code, and tell the user that nobody has opened the pages.

## 2. Mend the causes, not the places

Read `SKILL/references/fixes.md` for the way this project writes its colours. If there is no dark mode at all, read `SKILL/references/add-dark-mode.md` instead.

- **Go for what is shared.** Ten grey texts are usually one variable or one class. If colours are written straight into many files, give them names first (`--page`, `--surface`, `--text`, `--muted`, `--line`, `--accent`), with a value for the light and one for the dark, and use those.
- **Write it the way the project does**: its variables, its `dark:` classes, its theme file. No second system next to the first, no `!important`, no `filter: invert()`, no new package.
- **The light theme must stay exactly as it is.** The value for the light is the colour that is there now.
- **One of a kind means all of them.** The list shows what was on the screen. If the same class or colour is also in a part that was not open (an empty list, an error, a badge of another colour), mend it there too.
- The colours in the list are measured, not chosen with taste. Take them as the limit, and pick what fits the rest of the theme.
- Look at what is under "Not sure" in the picture, and decide. If something is meant to be so, say `--leave 7,9` the next time.

## 3. Look again

The same command. It says what is fixed, what is left, what is new, and whether the light theme has changed. Go on until nothing is left to fix. Usually that takes two or three rounds. Then open the picture and **look at every page yourself**: the script only measures colours, and only eyes find what is ugly, squashed or in the wrong place. Never say you looked when you did not.

## 4. Tell the user

Short: what was wrong and is fixed, what you left and why, which pages or windows were not opened. Give them `owlight/before-after.html`: a double click opens it, and they can drag between before and after. The folder `owlight` is not part of the project, git ignores it, and it can be deleted.
