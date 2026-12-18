#!/usr/bin/env node
import { readFileSync, writeFileSync, existsSync, copyFileSync, mkdirSync } from 'node:fs';
import { createRequire } from 'node:module';
import { basename, dirname, resolve, join, extname } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const require = createRequire(import.meta.url);
const core = require('./runtime/deck-core.js');

const args = process.argv.slice(2);
const outFlag = args.indexOf('-o');
const output = outFlag >= 0 ? args[outFlag + 1] : null;
const input = args.find((a, i) => !a.startsWith('-') && args[i - 1] !== '-o');
if (!input) {
  console.error('usage: node build.mjs cards.json [-o out.html]');
  process.exit(2);
}

const inPath = resolve(input);
let deck;
try {
  deck = JSON.parse(readFileSync(inPath, 'utf8'));
} catch (e) {
  console.error('Cannot read ' + inPath + ': ' + e.message);
  process.exit(1);
}

const errors = core.validateDeck(deck);
if (errors.length) {
  console.error('The deck has ' + errors.length + ' problem' + (errors.length > 1 ? 's' : '') + ':');
  errors.forEach((e) => console.error('  - ' + e));
  process.exit(1);
}

const outPath = resolve(output || join(dirname(inPath), 'deck.html'));
const mediaDir = join(dirname(outPath), deck.deckId + '-media');

const IMAGE_MIME = { '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.gif': 'image/gif', '.webp': 'image/webp' };
const VIDEO_MIME = { '.mp4': 'video/mp4', '.webm': 'video/webm' };
const mediaErrors = [];
// Videos are copied beside deck.html under their file name, so two different files cannot share one.
const videoFiles = new Map();
deck.cards.forEach((card, ci) => {
  (card.evidence || []).forEach((ev, ei) => {
    if ((ev.kind !== 'image' && ev.kind !== 'video') || !ev.path) return;
    const where = 'Card ' + (ci + 1) + ' (' + card.id + '): evidence ' + (ei + 1) + ' ' + ev.kind;
    const file = resolve(dirname(inPath), ev.path);
    const mime = (ev.kind === 'image' ? IMAGE_MIME : VIDEO_MIME)[extname(file).toLowerCase()];
    if (!mime) {
      mediaErrors.push(where + ' must be ' + (ev.kind === 'image' ? 'png, jpg, gif or webp.' : 'mp4 or webm.'));
      return;
    }
    if (!existsSync(file)) {
      mediaErrors.push(where + ' file not found: ' + ev.path);
      return;
    }
    if (ev.kind === 'image') {
      ev.src = 'data:' + mime + ';base64,' + readFileSync(file).toString('base64');
    } else {
      const name = basename(file);
      if (videoFiles.has(name) && videoFiles.get(name) !== file) {
        mediaErrors.push(where + ': another video is also named ' + name + '. Rename one of them.');
        return;
      }
      videoFiles.set(name, file);
      ev.src = deck.deckId + '-media/' + name;
    }
    delete ev.path;
  });
});
if (mediaErrors.length) {
  console.error('The deck has ' + mediaErrors.length + ' media problem' + (mediaErrors.length > 1 ? 's' : '') + ':');
  mediaErrors.forEach((e) => console.error('  - ' + e));
  process.exit(1);
}
if (videoFiles.size) mkdirSync(mediaDir, { recursive: true });
for (const [name, file] of videoFiles) copyFileSync(file, join(mediaDir, name));

const read = (name) => readFileSync(join(here, 'runtime', name), 'utf8');

// The glossary pieces are copied here by `npm run sync-deck` in markdown-hover-glossary.
let glossaryCore;
try {
  glossaryCore = await import(pathToFileURL(join(here, 'runtime', 'vendor', 'glossary-core.node.mjs')).href);
} catch (e) {
  console.error('Cannot load runtime/vendor/glossary-core.node.mjs: ' + e.message);
  console.error('Run `npm run build && npm run sync-deck` in your markdown-hover checkout.');
  process.exit(1);
}

// Every deck in a folder shares that folder's glossary.md.
const shared = glossaryCore.readSharedGlossary(dirname(inPath));
if (shared && shared.error) {
  console.error('The shared glossary has a problem: ' + shared.error);
  process.exit(1);
}
const visibleTerms = glossaryCore.partitionDismissed(
  shared ? shared.terms : [],
  glossaryCore.readDismissedTerms()
).kept;
deck.glossaryTerms = glossaryCore.toPayloadTerms(visibleTerms);
deck.cards.forEach((card) => {
  if (card.context) card.contextHtml = glossaryCore.renderMarkdownFragment(card.context);
});
const hasGlossary = deck.glossaryTerms.length > 0;
const embedJs = hasGlossary ? read('vendor/glossary-embed.js') : '';
if (/<\/script/i.test(embedJs)) {
  console.error('runtime/vendor/glossary-embed.js contains a closing script tag and cannot be inlined.');
  process.exit(1);
}
const data = JSON.stringify(deck)
  .replace(/</g, '\\u003c')
  .replace(/\u2028/g, '\\u2028')
  .replace(/\u2029/g, '\\u2029');

const parts = {
  TITLE: core.esc(deck.title),
  CSS: read('deck.css'),
  DATA: data,
  GLOSSARY_CSS: hasGlossary ? read('vendor/glossary-embed.css') : '',
  GLOSSARY_JS: embedJs,
  CORE: read('deck-core.js'),
  APP: read('deck.js'),
};
const html = read('deck.html').replace(
  /\{\{(TITLE|CSS|DATA|GLOSSARY_CSS|GLOSSARY_JS|CORE|APP)\}\}/g,
  (m, key) => parts[key]
);

writeFileSync(outPath, html);
console.log('Wrote ' + outPath + ' (' + deck.cards.length + ' cards, ' + deck.glossaryTerms.length + ' glossary terms)');
if (videoFiles.size) console.log('Copied ' + videoFiles.size + ' video' + (videoFiles.size > 1 ? 's' : '') + ' to ' + mediaDir + ' (keep it beside deck.html)');
