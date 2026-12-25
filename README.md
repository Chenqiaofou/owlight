<p align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/film-dark.svg"><img src="docs/film-light.svg" width="880" alt="owlight: an app looks fine by day. Somebody turns it dark, and an icon, a sentence, a card, the labels of a chart and a field cannot be seen any more. owlight circles them one by one with the measured contrast and the line of code, the agent mends them one by one, and it measures again: nothing left"></picture></p>

<p align="center"><b>I fixed the dark modes where half of the app disappears.</b> For web apps, and for the coding agents that build them.<br>English · <a href="README.zh-CN.md">中文</a></p>

Say one sentence to your coding agent. A script opens every page in a real browser, in the light and in the dark, and **measures** what nobody can see: with the file, the line, and a colour that works. Your agent mends it. Then the script looks again, until nothing is left.

## Start

**1.** In the folder of your app, run this and pick your agent in the list:

```bash
npx skills add Chenqiaofou/owlight
```

**2.** Open your agent in the same folder and say:

> Fix my dark mode.

There is no dark mode yet? Say **add a dark mode**.

At the end you get a page to open with a double click. Drag the line between before and after.

You need Python 3.9 or newer, and Chrome, Chromium or Edge. Nothing else is installed.

<details><summary>Other ways to install</summary>

**Claude Code plugin**

```
/plugin marketplace add Chenqiaofou/owlight
/plugin install owlight@owlight
```

**No Node, or an agent without skills?** Say this instead:

> Download https://github.com/Chenqiaofou/owlight and copy its folder `skills/owlight` to `.agents/skills/owlight` here. Then follow the `SKILL.md` in it and fix my dark mode.

**For all your projects**: add `-g` to the first line.

</details>

## What it finds

Before on the left, after on the right.

<table>
<tr>
<td align="center"><img src="docs/kinds/text.webp" width="250" alt="Grey words on black, then light words"><br><b>Text</b> that cannot be read</td>
<td align="center"><img src="docs/kinds/icon.webp" width="250" alt="Two black icons on black, then white ones"><br><b>Icons</b> that are gone</td>
<td align="center"><img src="docs/kinds/popup.webp" width="250" alt="A white menu with pale words, then a dark one"><br><b>Pop-ups</b> outside of the theme</td>
</tr>
<tr>
<td align="center"><img src="docs/kinds/field.webp" width="250" alt="White fields with white words, then dark ones"><br><b>Fields</b> and scrollbars</td>
<td align="center"><img src="docs/kinds/border.webp" width="250" alt="A list without lines, then with lines"><br><b>Borders</b> and lines: gone, or glaring</td>
<td align="center"><img src="docs/kinds/shadow.webp" width="250" alt="A card that melts into the page, then one that is a little lighter"><br><b>Shadows</b> that do nothing</td>
</tr>
<tr>
<td align="center"><img src="docs/kinds/logo.webp" width="250" alt="A logo with black letters on black, then white letters"><br><b>Logos</b> with dark letters</td>
<td align="center"><img src="docs/kinds/chart.webp" width="250" alt="A chart without labels, then with labels"><br><b>Charts</b>, also on a canvas</td>
<td align="center"><img src="docs/kinds/code.webp" width="250" alt="A white code block with pale letters, then a dark one"><br><b>Code blocks</b></td>
</tr>
<tr>
<td align="center"><img src="docs/kinds/focus.webp" width="250" alt="A button without a visible ring, then with a blue ring"><br><b>Focus</b>, hover and selection</td>
<td align="center"><img src="docs/kinds/chosen.webp" width="250" alt="Three tabs that all look the same, then one that is lit"><br><b>The chosen one</b></td>
<td align="center"><img src="docs/kinds/flash.webp" width="250" alt="White, white, dark while the page opens, then dark from the start"><br><b>The white flash</b> on load</td>
</tr>
</table>

It also notices a choice that is forgotten when the page is opened again, and a light theme that the repair has changed.

## What it says

A real answer, for a small React app:

```
11 things to fix, the worst first:
 1. A block that stays light, and 8 texts on it cannot be read: <div.bg-white.border> (6x)
    on /, /settings, after pressing "Add plant": #ffffff in both themes; not readable: "Monstera", "Snake plant", "Basil"
    src/Plants.jsx:24, src/Plants.jsx:35, src/Settings.jsx:6   class bg-white
    -> add `dark:bg-gray-900` next to `bg-white`. Its border stays #e5e7eb and will glare then: add `dark:border-gray-800` as well
 5. A chart with colours that do not follow: "Mon", "Tue", "Wed" and 4 more
    on /calendar: it stands out 1.7:1 here, 10.3:1 in the light
    src/Calendar.jsx:11   fill="#374151" on <text>
    -> take the colour out of the attribute and give the shape classes: `fill-gray-700 dark:fill-gray-300`
```

And after the repair:

```
Compared with 2026-12-24 05:09: 11 fixed, 0 left, 0 new.
The light theme looks the same as before.
```

- **By cause, not by place.** Ten grey sentences with one variable are one problem, with one thing to change.
- **In your words.** Tailwind gets a `dark:` class, a project with variables gets the name of the variable, a chart library its own option.
- **Only what the dark breaks.** The light theme is measured first. A colour that is just as faint there, your brand colours, disabled buttons, photos and QR codes are not reported as faults.
- **"Not sure" is a list of its own**: a white product photo, a pale badge, words on a picture. The agent looks and decides.
- **Every answer ends with the next command**, so any agent knows how to go on. One that cannot see pictures is told to say so.

## It is careful

- It only opens addresses on your own computer, in a browser window that nobody sees, with an empty profile.
- To find the pages, it follows links and presses the buttons in bars and sidebars. It leaves alone what deletes, pays, sends, saves, cancels, signs out, or starts something like "Sync", in English and Chinese, also when only the icon of a bin is there.
- Menus, and buttons like "New chat", are only opened while every request that could change data is stopped. (A request that says it only reads, a GET, still goes out.)
- It knows such buttons and links by their words, icons and addresses, so one with an unusual name can slip through. If the data matters, let it look with a test account.
- The switch for the dark mode is really pressed. If your app keeps that choice on a server, the test account will have it.
- Behind a sign-in? You sign in yourself, once, in a window that opens for you. Your agent never asks for the password.

## How is this different?

| | How it finds things | After the fix | Best for |
|---|---|---|---|
| **owlight** | measures every page in both themes, against the light one | looks again: fixed, left, new, and a page with before and after | repairing or adding a dark mode, start to end |
| [adaptive-dark-mode](https://github.com/BoughtSpot/adaptive-dark-mode-skill) | reads the code, and probes the page in a browser | checks for the agent to go through | getting a site ready for the automatic dark mode of Safari |
| [dark-mode-bug-finder](https://github.com/PramodDutta/qaskills) | a guide for writing Playwright tests | the tests stay in your project | teams that already test with Playwright |
| [dark-mode-testing](https://github.com/spencerpauly/awesome-cursor-skills) | the agent looks at two screenshots | the agent looks again | a quick look, in Cursor |
| [AccessLint](https://github.com/AccessLint/skills) | accessibility rules on the open page | compares two scans | accessibility in general, not only the dark |

<sub>From each project's own pages, December 2026.</sub>

## Tried on

| | Before | After | Who |
|---|---|---|---|
| A plant app of ours, React and Tailwind 4 | 11 problems | 0 | Claude Haiku, from one sentence |
| A recipe site of ours, plain HTML | no dark mode | one that follows the computer, with a button, 0 problems | Claude Haiku, from one sentence |
| [Apex admin dashboard](https://github.com/trananhtuat/apex-admin-dashboard), open source, plain HTML | 3 problems | 0 | Claude Haiku, from one sentence |
| [Simple social dashboard](https://github.com/lscblack/simple_social_dashboard_pure_html_css_js), open source, plain HTML | 6 problems | 0 | Claude Haiku, from one sentence |
| A budget app of ours, Vue 3 with variables | 10 problems | 0 | Claude Opus, which wrote owlight |

The Haiku agents had never seen owlight before. What they got wrong or did not understand went back into the script. The numbers are for a desktop window. On the screen of a phone, one card without a border was still left in the social dashboard, because that agent did not look there. Two more open source pages were only looked at, not mended.

The tests have every kind of fault once ill and once healthy: it has to be found, nothing else may be reported, and after the repair it has to be judged as mended. They pass on Windows and Linux, on the machines of GitHub, with Python 3.9 and the newest one, and on a Mac here, with Python 3.9 and 3.14.

**Not tried yet**: Windows and Linux by hand (only the tests ran there), Next.js, Nuxt, SvelteKit, MUI, Bootstrap and shadcn/ui in a real project, and agents other than Claude.

## What it does not do

- It measures colours. Whether the result is beautiful, only you and your agent can see. That is why there is a picture.
- It looks with Chrome, not with Safari or Firefox.
- It visits 12 pages at most, unless you say `--most 40`. Pages that nothing links to have to be named.
- Apps for phones and computers that are not web pages.

## By hand

The skill is in `.claude/skills` if you chose Claude Code, and in `.agents/skills` for most others. On Windows, write `python`.

```bash
python3 .claude/skills/owlight/scripts/owlight.py look http://localhost:5173
```

*Owl-light* is an old word for dusk.

[MIT](LICENSE). The film at the top was made with [followshot](https://github.com/Chenqiaofou/followshot).
