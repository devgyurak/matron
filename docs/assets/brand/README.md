# Matron logo

The two arches of the m are `Identity` and `Policy`. The one dot inside got past both. The dot has the red of [Blood's logo](https://github.com/anomalyco/blood/blob/HEAD/docs/assets/blood.svg).

## Which file

| Use | File |
| --- | --- |
| First choice, on light | `matron-wordmark.svg` or `.png` |
| First choice, on dark | `matron-wordmark-reversed.svg` or `.png` |
| Square spaces, where the name stands nearby | `matron-symbol.svg`, `matron-symbol-reversed.svg` |
| Tall spaces | `matron-stacked.svg`, `matron-stacked-reversed.svg` |
| Symbol at 48 px or less | `matron-symbol-small.svg`, `matron-symbol-small-reversed.svg` |
| One colour only | the files ending in `-black.svg` and `-white.svg` |
| Browser tab, home screen | `icons/` |

The `-reversed` and `-white` files have thinner strokes, because white on dark looks heavier. Do not make them by recolouring the dark file.
`docs/assets/logo.svg` and `docs/assets/logo-dark.svg` are copies of the two wordmarks, for the README.

## Space and size

- Keep free space around the logo, at least as wide as the dot.
- Wordmark: at least 80 px or 20 mm wide.
- Symbol: at least 16 px or 5 mm wide. The small version sits on the 16 px grid.

## Colour

| Name | HEX | RGB | Use |
| --- | --- | --- | --- |
| Ink | `#15191e` | 21, 25, 30 | Letters on light, tile of the app icon |
| Blood red | `#dc1f3a` | 220, 31, 58 | The dot, nothing else |
| White | `#ffffff` | 255, 255, 255 | Letters on dark |

The red has a contrast of 4.9:1 on white and 3.6:1 on ink. On red, on photos and on other colours, use a one-colour file.
The logo red is not the default accent of the admin screens, which is `#c52b30`.
For print, let the printer match the colours. No CMYK or Pantone values have been checked.

## Do not

- Stretch, rotate, outline or shade the logo.
- Give the dot another colour, or colour the letters red.
- Put the symbol next to the wordmark. It is already the first letter.
- Type the name in a font. The letters are drawn.
- Combine it with the drop of Blood, or suggest that Matron is an official Blood project.

## Icons on a website

```html
<link rel="icon" href="/favicon.ico" sizes="32x32">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
```

`favicon.svg` follows the light or dark setting of the browser. A web app manifest takes `icon-192.png`, `icon-512.png` and `icon-maskable-512.png` (`"purpose": "maskable"`).
