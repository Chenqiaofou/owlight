# How to mend it, by the way the project writes its colours

Read the part that fits. The first lines of the report say which one it is.

## In every project

**`color-scheme` first.** It turns the scrollbars, fields, menus of `<select>`, date pickers and default colours at once.

```css
:root { color-scheme: light dark; }        /* the app follows the computer */
:root { color-scheme: light; }             /* the app has a button: */
.dark { color-scheme: dark; }              /* the same selector that carries the dark colours */
```

**The mark belongs on `<html>`**, not on `<body>` or a `<div>`. Menus, dialogs and toasts are often put into `<body>`, outside of the app, and only `<html>` is there before the page is drawn.

**Lighter means nearer.** In the dark a shadow cannot be seen. What lies on top gets a slightly lighter surface: page, card, pop-up, each a small step up, and a thin line (`rgb(255 255 255 / .1)`) where two surfaces are the same.

**Lines stay quiet.** A border that is hardly seen on white (`#e5e5ea`) is the brightest thing on a dark page. Give every line colour a dark value too, about 1.3 to 1.6:1 on its surface.

**Soft, not pure.** A page near `#111`, words near `#e8e8ea`. Pure white on pure black is tiring. Strong colours need a lighter tone for text: a blue `#1d4ed8` becomes something like `#8ab4ff`.

## CSS variables

```css
:root { --page: #fff; --surface: #f6f7f9; --text: #1f2937; --muted: #5b6472; --line: #d5d9e0; --accent: #1d4ed8; }
.dark { --page: #101216; --surface: #1a1d23; --text: #e8eaee; --muted: #a3aab6; --line: #343946; --accent: #8ab4ff; }
```

Replace the colour in the rule with the variable. A variable that has the same value in both themes is the usual reason for a whole row of problems. If the app follows the computer *and* has a button, write the dark values once and reach them both ways:

```css
@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) { /* dark values */ } }
:root[data-theme="dark"] { /* the same dark values */ }
```

`light-dark(#fff, #101216)` does it in one line, for browsers from 2024 on.

## Tailwind

Put the dark class next to the light one: `bg-white dark:bg-gray-900`, `text-gray-600 dark:text-gray-400`, `border-gray-200 dark:border-gray-800`, `hover:bg-gray-100 dark:hover:bg-gray-800`. The same three classes in twenty files are one component, or one variable in the theme.

If the button sets a class but `dark:` does not react, `dark:` is listening to the computer:

- Tailwind 4, in the main CSS file: `@custom-variant dark (&:where(.dark, .dark *));` (or `[data-theme=dark]`)
- Tailwind 3, in `tailwind.config`: `darkMode: 'class'` (or `['class', '[data-theme="dark"]']`)

shadcn/ui: change the variables under `.dark` in the main CSS file, and use its names (`bg-background`, `text-muted-foreground`, `border-border`) instead of `bg-white` and `text-gray-500`.

## A component library

Change its theme, not single components.

- **MUI**: `createTheme({ colorSchemes: { dark: true } })`, `<CssBaseline />`, and `sx={{ color: 'text.secondary', bgcolor: 'background.paper' }}` instead of colours. The hook is `useColorScheme()`.
- **Bootstrap 5.3**: `data-bs-theme="dark"` on `<html>`. Take `bg-white`, `text-dark` and `bg-light` out: they never change. Use `bg-body`, `text-body`, `bg-body-tertiary`.
- **Chakra UI 3**: `bg="bg.panel"`, `color="fg.muted"`. **Mantine**: `var(--mantine-color-body)`, `light-dark()`. **Ant Design**: `<ConfigProvider theme={{ algorithm: theme.darkAlgorithm }}>`, and `theme.useToken()` for colours of your own.

## styled-components, Emotion, inline styles

Take the colour from the theme object, or better, from a CSS variable: `color: var(--muted)` works inside all of them, and nothing has to be drawn again when the theme changes. `style={{ background: '#fff' }}` becomes `style={{ background: 'var(--surface)' }}`.

## Pictures and drawings

- **Icons**: `stroke="currentColor"` or `fill="currentColor"`, and no colour on the button around them.
- **A logo file with dark letters**: a second file.
  `<picture><source srcset="logo-dark.svg" media="(prefers-color-scheme: dark)"><img src="logo.svg" alt="..."></picture>`. If the app has a button, `media` does not know about it: use two `<img>` and hide one (`dark:hidden`, `hidden dark:block`).
- **A picture with a white background**: a version without it. If there is none, a small light frame with round corners looks meant.

## Charts

A canvas does not know CSS. Read the colours when it is drawn, and draw it again when the theme changes.

```js
const css = getComputedStyle(document.documentElement), ink = css.getPropertyValue('--muted'), line = css.getPropertyValue('--line');
// Chart.js: options.scales.x = { ticks: { color: ink }, grid: { color: line } }, plugins.legend.labels.color = ink, then chart.update()
new MutationObserver(redraw).observe(document.documentElement, { attributes: true, attributeFilter: ['class', 'data-theme'] });
matchMedia('(prefers-color-scheme: dark)').addEventListener('change', redraw);
```

Recharts and other SVG charts: `stroke="var(--line)"`, `tick={{ fill: 'var(--muted)' }}`, and a style for the tooltip, which is white by default. ECharts: `echarts.init(el, isDark ? 'dark' : null)`. ApexCharts: `theme: { mode: 'dark' }`, also when the page is opened with the dark on, and `chart: { background: 'transparent' }`.

## Code blocks

The colours come from a theme file of the highlighter. highlight.js and Prism: load a dark theme as well, inside `@media (prefers-color-scheme: dark)` or under `.dark`. Shiki: `themes: { light: 'github-light', dark: 'github-dark' }`, and the few lines of CSS from its guide.

## The white flash

See "Before the page is drawn" in `add-dark-mode.md`. If it still flashes, the app takes the theme off again when it starts: let its first value come from the page (`document.documentElement.classList.contains('dark')`), not from `false`.
