# ACR Daily logo

A, C and R step down beside a red D that is also a rally car diving nose-first: the D's straight side is the
car's floor with the two wheels, its counter is the side window, speed lines trail behind. Letters are Barlow
Condensed Black Italic (SIL Open Font License), converted to outlines.

| File | Use |
| --- | --- |
| `acr-daily-logo.svg` | the logo on black or dark grounds (red car, white letters) |
| `acr-daily-logo-black.svg` | one colour, on ACR red or white |
| `acr-daily-logo-white.svg` | one colour, on photos and video |
| `acr-daily-icon.svg` | app icon, 48 px and up |
| `acr-daily-icon-small.svg` | app icon and favicon, 32 px and below (no speed lines) |
| `acr-daily-banner-4k-clean.png` | the banner at 3840 x 1461, no background picture (red light, speed lines) |
| `acr-daily-banner-4k-scene.png` | the banner at 3840 x 1461, with the night stage behind it |
| `acr-daily-banner-4k-transparent.png` | the banner at 3840 x 1461, logo and words only on a transparent ground (white words: dark grounds) |

The app's own banner is still `client/acr_daily/photos/banner.webp` (1640 x 624); the 4K ones are for sharing.

Colours: ACR red `#E30613` (as in the Assetto Corsa Rally logo), white `#F4F4F5`, black `#0A0A0B`.

The same drawing is in `server/src/logo.js` (website header and favicon) and `client/make_icon.py` (the app's
`icon.ico` and header `logo-*.png`); change all three together.
