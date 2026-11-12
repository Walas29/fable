# Traderoom Page Inspection Script

## Purpose

Run this script on `https://broker.worbit.io/traderoom` **after successful login** to inspect the trading interface: modals, buttons, active asset, time/expiration inputs, and bot-related elements.

## Script

```js
(() => {
  const txt = e => (e.textContent || '').trim().slice(0, 40);
  const sel = e => e.id ? '#' + e.id
    : '.' + (e.className || '').toString().split(/\s+/).filter(Boolean).slice(0, 3).join('.');
  const modal = [...document.querySelectorAll(
    '[class*=tour],[class*=onboard],[class*=modal],[role=dialog],[class*=popover],[class*=joyride]')]
    .filter(e => e.offsetParent).map(e => ({ sel: sel(e), txt: txt(e) })).slice(0, 8);
  const botones = [...document.querySelectorAll('button,[role=button]')]
    .filter(e => e.offsetParent)
    .map(e => ({ sel: sel(e), txt: txt(e), aria: e.getAttribute('aria-label') || '' }))
    .slice(0, 40);
  const activo = [...document.querySelectorAll('[class*=asset],[class*=symbol],[class*=instrument],[class*=ticker]')]
    .filter(e => e.offsetParent).map(e => ({ sel: sel(e), txt: txt(e) })).slice(0, 10);
  const plazo = [...document.querySelectorAll('input,[class*=time],[class*=expir],[class*=duration]')]
    .filter(e => e.offsetParent).map(e => ({ sel: sel(e), txt: txt(e), val: e.value || '' })).slice(0, 12);
  const bot = [...document.querySelectorAll('*')].filter(e => e.offsetParent &&
    /\bbot\b/i.test(e.textContent || '') && e.children.length === 0).map(e => ({ sel: sel(e), txt: txt(e) })).slice(0, 8);
  return JSON.stringify({ url: location.href, modal, botones, activo, plazo, bot }, null, 1);
})()
```

## Usage in browser_exec

```python
js_code = """ ... script above ... """
result = js(js_code)
print(result)
```

## Returns

JSON with:
- `url`: current page URL
- `modal`: tour/onboard/modal/popover elements (visible only)
- `botones`: all visible buttons with selector, text, aria-label
- `activo`: asset/symbol/instrument/ticker elements
- `plazo`: time/expiration/duration inputs with values
- `bot`: leaf elements containing "bot" in text

## Important

- **Must run on `/traderoom` after login confirmed** (URL `https://broker.worbit.io/traderoom`, title "Worbit broker")
- If run on `/auth/login`, returns only login form elements (empty arrays for traderoom-specific items)
- No clicks, no form submissions, no trading actions — read-only inspection
- Real money account: never interact with trading controls

## Known Selectors (measured 2026-11-04)

| Element | Selector | Notes |
|---|---|---|
| Active asset button (header) | `.platform-symbol-button` | role=button, tabindex=0, data-active=true when current |
| Add asset button | `button[data-guide-add-asset]` | aria-label="Añadir activo", opens asset list modal |
| Asset list items | (dynamic) | Click text matching asset name (e.g. "Bitcoin (OTC)") |
| Timeframe input | `input[aria-label="Horario"]` | readonly, value like "01:00" |
| Timeframe minus | `button[aria-label="− Horario"]` | Cycles: 01:00 → 05:00 → 02:00 → 01:00... |
| Timeframe plus | `button[aria-label="+ Horario"]` | Reverse cycle |
| Sidebar nav | `.platform-navigation` | Items: Operaciones, Descubrir, Recomienda y gana, Billetera, Trader Vip |
| Descubrir → Script | text "Script" | Opens script editor for custom analysis (not bot loading) |