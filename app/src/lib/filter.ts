// Search, sort and filters for the Projects and Characters lists (#100). Plain TypeScript, no DOM:
// the pages keep the state in the URL query string and call these on the list the API already sent.
import type { CharacterCard, ProjectCard, StageName } from './api';

export const STAGES: StageName[] = ['explore', 'converge', 'polish'];
export const RECENT_DAYS = 7;

export interface Chip {
	key: string; // the query parameter it comes from
	label: string;
}

export interface Option {
	key: string;
	label: string;
	count: number;
	active: boolean;
}

/** A group of options on the filter bar: a flag ("any"-style toggle) or a pick among values. */
export interface Facet {
	param: string;
	title: string;
	options: Option[];
}

function text(...parts: (string | null | undefined)[]): string {
	return parts.filter(Boolean).join('\n').toLowerCase();
}

/** Every whitespace-separated word of the search must appear somewhere in the haystack. */
export function matches(haystack: string, q: string): boolean {
	const words = q.toLowerCase().split(/\s+/).filter(Boolean);
	return words.every((w) => haystack.includes(w));
}

function stamp(at: string | null): number {
	if (!at) return 0;
	const t = new Date(at.replace(' ', 'T')).getTime();
	return Number.isNaN(t) ? 0 : t;
}

function pick<T extends string>(v: string | null, allowed: readonly T[]): T | null {
	return v !== null && (allowed as readonly string[]).includes(v) ? (v as T) : null;
}

// ---------------------------------------------------------------- projects

export const PROJECT_SORTS = ['updated', 'name', 'passes'] as const;
export type ProjectSort = (typeof PROJECT_SORTS)[number];
export const PROJECT_FLAGS = ['stale', 'picks', 'unrated', 'recent'] as const;
export type ProjectFlag = (typeof PROJECT_FLAGS)[number];

export interface ProjectFilter {
	q: string;
	sort: ProjectSort;
	flags: ProjectFlag[];
	cast: string | null;
}

export const FLAG_LABELS: Record<ProjectFlag, string> = {
	stale: 'Has stale assets',
	picks: 'Has picks',
	unrated: 'Has unrated images',
	recent: `Updated in the last ${RECENT_DAYS} days`
};

export function parseProjectFilter(p: URLSearchParams): ProjectFilter {
	return {
		q: (p.get('q') ?? '').trim(),
		sort: pick(p.get('sort'), PROJECT_SORTS) ?? 'updated',
		flags: PROJECT_FLAGS.filter((f) => p.get(f) === '1'),
		cast: p.get('cast') || null
	};
}

/** The query string for a filter; defaults are left out so a clean list has a clean URL. */
export function projectParams(f: ProjectFilter): URLSearchParams {
	const p = new URLSearchParams();
	if (f.q) p.set('q', f.q);
	if (f.sort !== 'updated') p.set('sort', f.sort);
	for (const flag of f.flags) p.set(flag, '1');
	if (f.cast) p.set('cast', f.cast);
	return p;
}

function hasFlag(p: ProjectCard, flag: ProjectFlag, now: number): boolean {
	switch (flag) {
		case 'stale':
			return p.stale > 0;
		case 'picks':
			return p.counts.pick > 0;
		case 'unrated':
			return p.counts.unrated > 0;
		case 'recent':
			return stamp(p.updated) >= now - RECENT_DAYS * 86_400_000;
	}
}

function projectPasses(p: ProjectCard, f: ProjectFilter, now: number, skip?: string): boolean {
	if (!matches(text(p.slug, p.title, p.brief), f.q)) return false;
	if (skip !== 'cast' && f.cast && !p.cast.includes(f.cast)) return false;
	return f.flags.every((flag) => skip === flag || hasFlag(p, flag, now));
}

export function sortProjects(list: ProjectCard[], sort: ProjectSort): ProjectCard[] {
	const by: Record<ProjectSort, (a: ProjectCard, b: ProjectCard) => number> = {
		updated: (a, b) => stamp(b.updated) - stamp(a.updated),
		name: (a, b) => a.title.localeCompare(b.title, undefined, { sensitivity: 'base' }),
		passes: (a, b) => b.passes - a.passes
	};
	return [...list].sort((a, b) => by[sort](a, b) || a.slug.localeCompare(b.slug));
}

export function filterProjects(list: ProjectCard[], f: ProjectFilter, now = Date.now()): ProjectCard[] {
	return sortProjects(
		list.filter((p) => projectPasses(p, f, now)),
		f.sort
	);
}

/** Options with counts: each count is what you would get by switching that option on (others kept). */
export function projectFacets(list: ProjectCard[], f: ProjectFilter, now = Date.now()): Facet[] {
	const flags: Facet = {
		param: 'flags',
		title: 'Status',
		options: PROJECT_FLAGS.map((flag) => ({
			key: flag,
			label: FLAG_LABELS[flag],
			count: list.filter((p) => projectPasses(p, f, now, flag) && hasFlag(p, flag, now)).length,
			active: f.flags.includes(flag)
		}))
	};
	const names = [...new Set(list.flatMap((p) => p.cast).concat(f.cast ? [f.cast] : []))].sort();
	const cast: Facet = {
		param: 'cast',
		title: 'Cast',
		options: names.map((c) => ({
			key: c,
			label: c,
			count: list.filter((p) => projectPasses(p, f, now, 'cast') && p.cast.includes(c)).length,
			active: f.cast === c
		}))
	};
	return [flags, ...(names.length ? [cast] : [])];
}

export function projectChips(f: ProjectFilter): Chip[] {
	return [
		...(f.q ? [{ key: 'q', label: `“${f.q}”` }] : []),
		...f.flags.map((flag) => ({ key: flag, label: FLAG_LABELS[flag] })),
		...(f.cast ? [{ key: 'cast', label: `Cast: ${f.cast}` }] : [])
	];
}

export function withoutProjectChip(f: ProjectFilter, key: string): ProjectFilter {
	return {
		...f,
		q: key === 'q' ? '' : f.q,
		flags: f.flags.filter((x) => x !== key),
		cast: key === 'cast' ? null : f.cast
	};
}

/** Back to the plain list; the sort is a view choice, not a filter, so it stays. */
export function clearProjectFilter(f: ProjectFilter): ProjectFilter {
	return { q: '', sort: f.sort, flags: [], cast: null };
}

// -------------------------------------------------------------- characters

export const CHARACTER_SORTS = ['updated', 'name', 'versions'] as const;
export type CharacterSort = (typeof CHARACTER_SORTS)[number];
export const REF_VALUES = ['with', 'without'] as const;
export type RefFilter = (typeof REF_VALUES)[number];

export interface CharacterFilter {
	q: string;
	sort: CharacterSort;
	stage: StageName | null;
	refs: RefFilter | null;
	project: string | null;
}

export function parseCharacterFilter(p: URLSearchParams): CharacterFilter {
	return {
		q: (p.get('q') ?? '').trim(),
		sort: pick(p.get('sort'), CHARACTER_SORTS) ?? 'updated',
		stage: pick(p.get('stage'), STAGES),
		refs: pick(p.get('refs'), REF_VALUES),
		project: p.get('project') || null
	};
}

export function characterParams(f: CharacterFilter): URLSearchParams {
	const p = new URLSearchParams();
	if (f.q) p.set('q', f.q);
	if (f.sort !== 'updated') p.set('sort', f.sort);
	if (f.stage) p.set('stage', f.stage);
	if (f.refs) p.set('refs', f.refs);
	if (f.project) p.set('project', f.project);
	return p;
}

type CharKey = 'stage' | 'refs' | 'project';

function characterPasses(c: CharacterCard, f: CharacterFilter, skip?: CharKey): boolean {
	if (!matches(text(c.name, c.title, c.description), f.q)) return false;
	if (skip !== 'stage' && f.stage && c.stage !== f.stage) return false;
	if (skip !== 'refs' && f.refs && (f.refs === 'with') !== c.refs > 0) return false;
	if (skip !== 'project' && f.project && !c.projects.includes(f.project)) return false;
	return true;
}

export function sortCharacters(list: CharacterCard[], sort: CharacterSort): CharacterCard[] {
	const by: Record<CharacterSort, (a: CharacterCard, b: CharacterCard) => number> = {
		updated: (a, b) => stamp(b.updated) - stamp(a.updated),
		name: (a, b) => a.title.localeCompare(b.title, undefined, { sensitivity: 'base' }),
		versions: (a, b) => b.version - a.version
	};
	return [...list].sort((a, b) => by[sort](a, b) || a.name.localeCompare(b.name));
}

export function filterCharacters(list: CharacterCard[], f: CharacterFilter): CharacterCard[] {
	return sortCharacters(
		list.filter((c) => characterPasses(c, f)),
		f.sort
	);
}

export function characterFacets(list: CharacterCard[], f: CharacterFilter): Facet[] {
	const stage: Facet = {
		param: 'stage',
		title: 'Stage',
		options: STAGES.map((s) => ({
			key: s,
			label: s,
			count: list.filter((c) => characterPasses(c, f, 'stage') && c.stage === s).length,
			active: f.stage === s
		}))
	};
	const refs: Facet = {
		param: 'refs',
		title: 'References',
		options: REF_VALUES.map((r) => ({
			key: r,
			label: r === 'with' ? 'Has refs' : 'No refs',
			count: list.filter((c) => characterPasses(c, f, 'refs') && (r === 'with') === c.refs > 0).length,
			active: f.refs === r
		}))
	};
	const slugs = [...new Set(list.flatMap((c) => c.projects).concat(f.project ? [f.project] : []))].sort();
	const project: Facet = {
		param: 'project',
		title: 'Project',
		options: slugs.map((s) => ({
			key: s,
			label: s,
			count: list.filter((c) => characterPasses(c, f, 'project') && c.projects.includes(s)).length,
			active: f.project === s
		}))
	};
	return [stage, refs, ...(slugs.length ? [project] : [])];
}

export function characterChips(f: CharacterFilter): Chip[] {
	return [
		...(f.q ? [{ key: 'q', label: `“${f.q}”` }] : []),
		...(f.stage ? [{ key: 'stage', label: `Stage: ${f.stage}` }] : []),
		...(f.refs ? [{ key: 'refs', label: f.refs === 'with' ? 'Has refs' : 'No refs' }] : []),
		...(f.project ? [{ key: 'project', label: `Project: ${f.project}` }] : [])
	];
}

export function withoutCharacterChip(f: CharacterFilter, key: string): CharacterFilter {
	return {
		...f,
		q: key === 'q' ? '' : f.q,
		stage: key === 'stage' ? null : f.stage,
		refs: key === 'refs' ? null : f.refs,
		project: key === 'project' ? null : f.project
	};
}

export function clearCharacterFilter(f: CharacterFilter): CharacterFilter {
	return { q: '', sort: f.sort, stage: null, refs: null, project: null };
}
