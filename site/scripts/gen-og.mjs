// Генерация OG-изображений (1200x630 PNG) для всех статей + дефолтного.
// SVG рендерится в PNG через sharp (librsvg). Запуск: node scripts/gen-og.mjs
import sharp from 'sharp';
import { readFileSync, writeFileSync, mkdirSync, existsSync, rmSync } from 'node:fs';
import { resolve, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const site = resolve(here, '..');
const registry = JSON.parse(readFileSync(resolve(site, 'src/data/registry.json'), 'utf8'));
const outDir = resolve(site, 'public/og');
if (existsSync(outDir)) rmSync(outDir, { recursive: true });
mkdirSync(outDir, { recursive: true });

const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');

function svgFor({ title, id, status, year, brand = 'HABRFOREVER · АРХИВ' }) {
  const clean = String(title).replace(' (актуализация 2026)', '').trim();
  // перенос по словам, до 3 строк
  const words = clean.split(/\s+/);
  const lines = [];
  let cur = '';
  for (const w of words) {
    if (cur.length + w.length + 1 > 27 && cur) { lines.push(cur); cur = w; }
    else cur = (cur ? cur + ' ' : '') + w;
  }
  if (cur) lines.push(cur);
  const shown = lines.slice(0, 3);
  if (lines.length > 3) shown[2] = shown[2].slice(0, 26) + '…';

  const statusColor = status === 'hidden' ? '#f0565b' : '#43b580';
  const statusText = status === 'hidden' ? 'СКРЫТА НА HABR' : 'СОХРАНЕНА';
  const fontSize = shown.some(l => l.length > 24) ? 46 : 52;

  const body = shown.map((l, i) =>
    `<text x="64" y="${246 + i * 72}" font-family="Arial, Helvetica, sans-serif" font-size="${fontSize}" font-weight="700" fill="#e8e8f0">${esc(l)}</text>`
  ).join('');

  return `<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630" viewBox="0 0 1200 630">
<rect width="1200" height="630" fill="#0a0a0f"/>
<rect x="28" y="28" width="1144" height="574" rx="18" fill="none" stroke="#f5a623" stroke-width="3" stroke-dasharray="10 8"/>
<text x="64" y="118" font-family="Menlo, monospace" font-size="26" fill="#f5a623" letter-spacing="4">${esc(brand)}</text>
${body}
<circle cx="76" cy="546" r="9" fill="${statusColor}"/>
<text x="98" y="554" font-family="Menlo, monospace" font-size="22" fill="#a6a6bb">${esc(statusText)} · ${esc(year || '')} · id ${esc(id ?? '')}</text>
</svg>`;
}

const jobs = registry.map((e) => ({
  file: resolve(outDir, `${e.id}.png`),
  svg: svgFor(e),
}));
jobs.push({
  file: resolve(outDir, 'default.png'),
  svg: svgFor({
    title: 'Архив скрытых VPN-статей Хабра',
    id: '110',
    status: 'hidden',
    year: '2009—2026',
    brand: 'HABRFOREVER',
  }),
});

let done = 0;
for (const job of jobs) {
  await sharp(Buffer.from(job.svg)).png({ compressionLevel: 9 }).toFile(job.file);
  done++;
}
console.log(`[gen-og] ${done} OG-картинок → public/og/`);
