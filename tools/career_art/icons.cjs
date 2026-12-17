// CAREER's plain line icons (client/acr_daily/careerart/icon-<name>.png), drawn for ACR Daily.
// The press: a newspaper, beside the question (the user, 17 Dec 2026, on the photo that was behind it: "I cant even read the
// question. Make the banner for press minimalistic, maybe an icon of a newspaper").
// From the repository's root: node tools/career_art/icons.cjs
const path = require('path');
const sharp = require(path.join(__dirname, '../../server/node_modules/sharp'));

const ICONS = {
  press: `<g fill="none" stroke="#f4f4f5" stroke-width="6" stroke-linejoin="round" stroke-linecap="round">
    <path d="M22 26H122V122Q122 134 134 134H34Q22 134 22 122Z"/><path d="M122 54H146V122Q146 134 134 134"/>
    <path d="M40 92H104M40 110H104M78 58H104M78 74H104" stroke="#a1a1aa" stroke-width="5"/></g>
    <rect x="40" y="38" width="64" height="9" fill="#f4f4f5"/><rect x="40" y="56" width="27" height="22" fill="#e30613"/>`,
};
(async () => {
  for (const [k, body] of Object.entries(ICONS)) {
    const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 168 160" width="336" height="320">${body}</svg>`;
    await sharp(Buffer.from(svg)).png({ compressionLevel: 9 }).toFile(path.join(__dirname, `../../client/acr_daily/careerart/icon-${k}.png`));
  }
})();
