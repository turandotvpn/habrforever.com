// @ts-check
import { defineConfig } from 'astro/config';
import sitemap from '@astrojs/sitemap';

/** Картинкам без alt даёт осмысленный текст (a11y: Astro выкидывает пустой
 *  alt, а Lighthouse требует атрибут у каждого img). */
function remarkImgAlt() {
  return (tree) => {
    const walk = (node) => {
      if (node.type === 'image' && !node.alt) {
        node.alt = 'Иллюстрация из оригинала статьи';
      }
      for (const child of node.children ?? []) walk(child);
    };
    walk(tree);
  };
}

export default defineConfig({
  site: 'https://habrforever.com',          // canonical, sitemap, OG
  output: 'static',                          // SSG = 0 JS по умолчанию
  trailingSlash: 'always',

  integrations: [
    sitemap({
      // lastmod — честный: весь сайт сгенерирован этой сборкой
      serialize: (item) => {
        item.lastmod = new Date().toISOString().split('T')[0];
        return item;
      },
    }),
  ],

  markdown: {
    remarkPlugins: [remarkImgAlt],
  },

  build: {
    inlineStylesheets: 'always',             // CSS инлайнится → 0 render-blocking
  },

  compressHTML: true,

  prefetch: {
    prefetchAll: true,
    defaultStrategy: 'viewport',
  },

  vite: {
    build: {
      cssMinify: 'lightningcss',
    },
  },
});
