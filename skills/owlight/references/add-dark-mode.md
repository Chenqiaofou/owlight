# Add a dark mode from nothing

The report lists the colours that are on the pages, and a value for each that works in the dark. The first look has already kept the "before".

## 1. Name the colours

Put the list into the main CSS file as variables: the light value is the colour that is there now, so nothing changes in the light. Merge names that mean the same (`--surface` and `--surface-2` only if they are different on purpose). Then replace the colours in the code with the variables, file by file. In a Tailwind project add `dark:` classes instead, or put the variables into `@theme`. With a component library, switch its own dark theme on (`fixes.md`).

```css
:root {
  color-scheme: light;
  --page: #f9fafb; --surface: #fff; --text: #111827; --muted: #6b7280; --line: #e5e7eb; --accent: #2563eb;
}
:root[data-theme="dark"] {
  color-scheme: dark;
  --page: #111215; --surface: #1b1d21; --text: #e6e8ec; --muted: #a0a6b1; --line: #33363d; --accent: #7aa7ff;
}
```

If the project has a way of its own already (`.dark`, `data-bs-theme`, next-themes), use that instead of `data-theme`.

## 2. Before the page is drawn

The theme follows the computer until somebody chooses. This goes into `<head>`, **before** the CSS and without `defer` or `type="module"`. Anywhere later, and the page shines white for a moment.

```html
<meta name="color-scheme" content="light dark">
<script>
  (function () {
    var saved; try { saved = localStorage.getItem('theme') } catch (e) {}
    var dark = saved ? saved === 'dark' : matchMedia('(prefers-color-scheme: dark)').matches;
    document.documentElement.dataset.theme = dark ? 'dark' : 'light';
  })();
</script>
```

- **Vite**: `index.html`. **Plain HTML**: every page, each with the same few lines. The button and its script can go into one file that all pages load.
- **Next.js**: `next-themes` if it is there already. If not, in `app/layout.tsx`: `<html suppressHydrationWarning>`, and as the first thing in `<head>` `<script dangerouslySetInnerHTML={{ __html: '...' }} />`.
- **Nuxt**: `app.head.script` in `nuxt.config`. **SvelteKit**: `src/app.html`. **Astro**: `<script is:inline>` in the layout.
- **Rails, Django, Laravel, PHP**: the layout or base template.

## 3. The button

Put it where people look for it: in the header next to the account or the search, or in the settings if there is such a page. One small button with a moon or a sun, the size of its neighbours, made from the button the project has already. Not in the middle of the page, and not floating over it.

```js
function setTheme(theme) {
  document.documentElement.dataset.theme = theme;
  try { localStorage.setItem('theme', theme) } catch (e) {}
}
button.onclick = () => setTheme(document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark');
// Nobody has chosen yet: go on following the computer.
matchMedia('(prefers-color-scheme: dark)').addEventListener('change', e => {
  let saved; try { saved = localStorage.getItem('theme') } catch (e) {}
  if (!saved) document.documentElement.dataset.theme = e.matches ? 'dark' : 'light';
});
```

Give it words for screen readers: `aria-label="Dark mode"` and `aria-pressed`, in the language of the app. The app must not take the theme off again when it starts: a `useState(false)` with an effect that sets the class does just that. Without a server, `useState(() => document.documentElement.dataset.theme === 'dark')`. With one (Next.js, Remix), read it inside an effect, or the server and the browser will not agree.

The next look presses this button as well, and says whether it works and whether the choice is still there afterwards.

## 4. What the variables do not reach

Icons and logos in files, charts, code blocks, pictures with a white background, maps, and everything with a colour in a `style` attribute. The next look lists them.
