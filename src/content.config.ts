import { defineCollection } from 'astro:content';
import { glob, file } from 'astro/loaders';
import { z } from 'astro/zod';

const members = defineCollection({
  loader: glob({ pattern: '**/*.md', base: './src/content/members' }),
  schema: z.object({
    slug: z.string(),
    order: z.number().int().default(100),
    category: z.enum(['faculty', 'postdoc', 'phd', 'collaborator', 'alumni']),
    isDirector: z.boolean().default(false),
    nameEl: z.string(),
    nameEn: z.string(),
    roleEl: z.string(),
    roleEn: z.string(),
    email: z.string().email().optional().or(z.literal('')),
    phone: z.string().optional().default(''),
    officeHoursEl: z.string().optional().default(''),
    officeHoursEn: z.string().optional().default(''),
    photo: z.string().optional().default(''),
    photoFallbackUrl: z.string().url().optional().or(z.literal('')),
    bioEl: z.string(),
    bioEn: z.string(),
    interestsEl: z.array(z.string()).default([]),
    interestsEn: z.array(z.string()).default([]),
    educationEl: z.array(z.string()).default([]),
    educationEn: z.array(z.string()).default([]),
    phdTopicEl: z.string().optional().default(''),
    phdTopicEn: z.string().optional().default(''),
    supervisorEl: z.string().optional().default(''),
    supervisorEn: z.string().optional().default(''),
    links: z
      .object({
        orcid: z.string().optional().default(''),
        scopus: z.string().optional().default(''),
        googleScholar: z.string().optional().default(''),
        openalex: z.string().optional().default(''),
        uthProfile: z.string().optional().default(''),
        personalWebsite: z.string().optional().default(''),
        linkedin: z.string().optional().default(''),
        researchgate: z.string().optional().default(''),
      })
      .default({}),
  }),
});

const projects = defineCollection({
  loader: glob({ pattern: '**/*.md', base: './src/content/projects' }),
  schema: z.object({
    slug: z.string(),
    acronym: z.string().optional().default(''),
    titleEl: z.string(),
    titleEn: z.string(),
    status: z.enum(['active', 'completed']),
    featured: z.boolean().default(false),
    startYear: z.number().int().min(1995).max(2035),
    endYear: z.number().int().min(1995).max(2035).optional(),
    durationLabel: z.string(),
    funderEl: z.string(),
    funderEn: z.string(),
    funderCategory: z.enum(['eu', 'cost', 'national', 'regional', 'foundation', 'self']).default('national'),
    budget: z.string().optional().default(''),
    roleEl: z.string(),
    roleEn: z.string(),
    members: z.array(z.string()).default([]),
    partners: z.array(z.string()).default([]),
    summaryEl: z.string(),
    summaryEn: z.string(),
    website: z.string().optional().default(''),
    topics: z.array(z.string()).default([]),
  }),
});

const news = defineCollection({
  loader: glob({ pattern: '**/*.md', base: './src/content/news' }),
  schema: z.object({
    slug: z.string(),
    date: z.coerce.date(),
    category: z.enum(['announcement', 'conference', 'award', 'position']),
    featured: z.boolean().default(false),
    titleEl: z.string(),
    titleEn: z.string(),
    excerptEl: z.string(),
    excerptEn: z.string(),
    bodyEl: z.string(),
    bodyEn: z.string(),
    image: z.string().optional().default(''),
    externalUrl: z.string().optional().default(''),
  }),
});

const courses = defineCollection({
  loader: file('./src/content/courses/courses.json'),
  schema: z.object({
    id: z.string(),
    code: z.string().optional().default(''),
    level: z.enum(['undergraduate', 'postgraduate']),
    titleEl: z.string(),
    titleEn: z.string(),
    descriptionEl: z.string(),
    descriptionEn: z.string(),
    semester: z.string().optional().default(''),
    ects: z.number().optional(),
    instructors: z.array(z.string()).default([]),
    eclassUrl: z.string().optional().default(''),
  }),
});

const publications = defineCollection({
  loader: file('./data/publications.json'),
  schema: z.object({
    id: z.string(),
    title: z.string(),
    authors: z.array(z.string()),
    memberSlugs: z.array(z.string()).default([]),
    year: z.number().int().min(1985).max(2035),
    venue: z.string().default(''),
    type: z.enum(['journal', 'conference', 'book', 'report', 'thesis']).default('journal'),
    doi: z.string().optional().default(''),
    url: z.string().optional().default(''),
    pdfUrl: z.string().optional().default(''),
    openAccess: z.boolean().default(false),
    topics: z.array(z.string()).default([]),
    projectIds: z.array(z.string()).default([]),
    featured: z.boolean().default(false),
    citations: z.number().int().nonnegative().optional(),
    volume: z.string().optional().default(''),
    issue: z.string().optional().default(''),
    pages: z.string().optional().default(''),
    source: z.string().optional().default('manual'),
  }),
});

export const collections = {
  members,
  projects,
  news,
  courses,
  publications,
};
