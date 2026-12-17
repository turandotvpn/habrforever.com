import { defineCollection, z } from 'astro:content';
import { glob } from 'astro/loaders';

const articles = defineCollection({
  loader: glob({ pattern: '**/index.md', base: './src/content/articles' }),
  schema: z.object({
    id: z.string(),
    title: z.string(),
    description: z.string().default(''),
    topic: z.string(),
    author: z.string().default(''),
    year: z.string().default(''),
    datePublished: z.string().default('2020-01-01'),
    url: z.string().default(''),
    wayback: z.string().default(''),
    status: z.enum(['hidden', 'live']).default('live'),
    bespoke: z.boolean().default(false),
    images: z.number().default(0),
  }),
});

export const collections = { articles };
