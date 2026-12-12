// Run with `npm test` (node's own test runner, TypeScript types stripped: no extra dependency).
import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { CharacterCard, ProjectCard } from './api.ts';
import * as f from './filter.ts';

const NOW = new Date('2026-12-12T12:00:00').getTime();

function proj(over: Partial<ProjectCard>): ProjectCard {
	return {
		slug: 'x', title: 'X', brief: '', version: 1, cast: [], stage: null, passes: 0, assets: 0, stale: 0,
		counts: { pick: 0, maybe: 0, reject: 0, unrated: 0 }, cover: null, updated: '2026-12-01T10:00:00', ...over
	};
}
function char(over: Partial<CharacterCard>): CharacterCard {
	return {
		name: 'x', title: 'X', version: 1, stage: 'explore', description: '', palette: [], ref: null, refs: 0,
		projects: [], updated: '2026-12-01T10:00:00', ...over
	};
}

const projects = [
	proj({ slug: 'walls', title: 'Walls', brief: 'Synthwave beach wallpapers', cast: ['tulu'], passes: 5, stale: 2,
		counts: { pick: 1, maybe: 0, reject: 0, unrated: 3 }, updated: '2026-12-10T10:00:00' }),
	proj({ slug: 'icons', title: 'Icons', brief: 'OS theme', passes: 9, updated: '2026-11-01T10:00:00' }),
	proj({ slug: 'tapio', title: 'Tapio', brief: 'Deadpan tapir', cast: ['tapio', 'tulu'], passes: 2,
		counts: { pick: 0, maybe: 1, reject: 0, unrated: 0 }, updated: null })
];
const chars = [
	char({ name: 'tulu', title: 'Lil tulu', description: 'chibi cthulhu', stage: 'converge', refs: 2, projects: ['walls', 'tapio'], version: 4 }),
	char({ name: 'tapio', title: 'Tapio', description: 'deadpan tapir', stage: 'explore', refs: 0, projects: ['tapio'], version: 2, updated: '2026-12-11T10:00:00' }),
	char({ name: 'fjor', title: 'Fjör', description: 'a fox', stage: 'polish', refs: 1, version: 7, updated: null })
];
const slugs = (l: { slug: string }[]) => l.map((p) => p.slug);
const names = (l: { name: string }[]) => l.map((c) => c.name);
const pf = (query = '') => f.parseProjectFilter(new URLSearchParams(query));
const cf = (query = '') => f.parseCharacterFilter(new URLSearchParams(query));

test('search matches every word in name, title and brief, case-insensitively', () => {
	assert.deepEqual(slugs(f.filterProjects(projects, pf('q=SYNTHWAVE walls'), NOW)), ['walls']);
	assert.deepEqual(slugs(f.filterProjects(projects, pf('q=tapir'), NOW)), ['tapio']);
	assert.deepEqual(slugs(f.filterProjects(projects, pf('q=nothing'), NOW)), []);
	assert.deepEqual(names(f.filterCharacters(chars, cf('q=fox'))), ['fjor']);
	assert.deepEqual(names(f.filterCharacters(chars, cf('q=lil'))), ['tulu']);
});

test('projects sort by updated (newest first, never-updated last), name and passes', () => {
	assert.deepEqual(slugs(f.filterProjects(projects, pf(), NOW)), ['walls', 'icons', 'tapio']);
	assert.deepEqual(slugs(f.filterProjects(projects, pf('sort=name'), NOW)), ['icons', 'tapio', 'walls']);
	assert.deepEqual(slugs(f.filterProjects(projects, pf('sort=passes'), NOW)), ['icons', 'walls', 'tapio']);
});

test('characters sort by updated, name and versions', () => {
	assert.deepEqual(names(f.filterCharacters(chars, cf())), ['tapio', 'tulu', 'fjor']);
	assert.deepEqual(names(f.filterCharacters(chars, cf('sort=name'))), ['fjor', 'tulu', 'tapio']);
	assert.deepEqual(names(f.filterCharacters(chars, cf('sort=versions'))), ['fjor', 'tulu', 'tapio']);
});

test('project status flags combine with and', () => {
	assert.deepEqual(slugs(f.filterProjects(projects, pf('stale=1'), NOW)), ['walls']);
	assert.deepEqual(slugs(f.filterProjects(projects, pf('picks=1'), NOW)), ['walls']);
	assert.deepEqual(slugs(f.filterProjects(projects, pf('unrated=1'), NOW)), ['walls']);
	assert.deepEqual(slugs(f.filterProjects(projects, pf('recent=1'), NOW)), ['walls']);
	assert.deepEqual(slugs(f.filterProjects(projects, pf('stale=1&recent=1&q=icons'), NOW)), []);
});

test('character stage, refs and project filters', () => {
	assert.deepEqual(names(f.filterCharacters(chars, cf('stage=polish'))), ['fjor']);
	assert.deepEqual(names(f.filterCharacters(chars, cf('refs=with'))), ['tulu', 'fjor']);
	assert.deepEqual(names(f.filterCharacters(chars, cf('refs=without'))), ['tapio']);
	assert.deepEqual(names(f.filterCharacters(chars, cf('project=tapio'))), ['tapio', 'tulu']);
});

test('cast filter shows the projects that use a character', () => {
	assert.deepEqual(slugs(f.filterProjects(projects, pf('cast=tulu'), NOW)), ['walls', 'tapio']);
});

test('unknown values in the URL are ignored', () => {
	assert.equal(pf('sort=bogus').sort, 'updated');
	assert.equal(cf('stage=bogus').stage, null);
	assert.equal(cf('refs=maybe').refs, null);
});

test('params round-trip and leave defaults out', () => {
	const q = 'q=a+b&sort=passes&stale=1&recent=1&cast=tulu';
	assert.equal(f.projectParams(pf(q)).toString(), 'q=a+b&sort=passes&stale=1&recent=1&cast=tulu');
	assert.equal(f.projectParams(pf()).toString(), '');
	assert.equal(f.characterParams(cf('stage=polish&refs=with&project=walls&sort=name')).toString(),
		'sort=name&stage=polish&refs=with&project=walls');
	assert.equal(f.characterParams(cf()).toString(), '');
});

test('facet counts reflect the other active filters', () => {
	const facets = f.projectFacets(projects, pf('cast=tulu'), NOW);
	const status = Object.fromEntries(facets[0].options.map((o) => [o.key, o.count]));
	assert.deepEqual(status, { stale: 1, picks: 1, unrated: 1, recent: 1 });
	const cast = Object.fromEntries(facets[1].options.map((o) => [o.key, o.count]));
	assert.deepEqual(cast, { tapio: 1, tulu: 2 }); // its own filter is not applied to itself
	const cfacets = f.characterFacets(chars, cf('refs=with'));
	assert.deepEqual(cfacets[0].options.map((o) => o.count), [0, 1, 1]);
	assert.deepEqual(cfacets[1].options.map((o) => o.count), [2, 1]);
	assert.deepEqual(cfacets[2].options.map((o) => [o.key, o.count]), [['tapio', 1], ['walls', 1]]);
});

test('an active value stays an option even when no item has it', () => {
	const facets = f.projectFacets(projects, pf('cast=ghost'), NOW);
	assert.deepEqual(facets[1].options.filter((o) => o.active).map((o) => [o.key, o.count]), [['ghost', 0]]);
});

test('chips list the active filters and each can be removed; clear keeps the sort', () => {
	const filter = pf('q=wall&stale=1&cast=tulu&sort=name');
	assert.deepEqual(f.projectChips(filter).map((c) => c.key), ['q', 'stale', 'cast']);
	assert.deepEqual(f.projectChips(f.withoutProjectChip(filter, 'stale')).map((c) => c.key), ['q', 'cast']);
	assert.deepEqual(f.projectChips(f.clearProjectFilter(filter)), []);
	assert.equal(f.clearProjectFilter(filter).sort, 'name');
	const cfilter = cf('q=t&stage=polish&refs=with&project=walls');
	assert.deepEqual(f.characterChips(cfilter).map((c) => c.key), ['q', 'stage', 'refs', 'project']);
	assert.deepEqual(f.characterChips(f.withoutCharacterChip(cfilter, 'refs')).map((c) => c.key), ['q', 'stage', 'project']);
	assert.deepEqual(f.characterChips(f.clearCharacterFilter(cfilter)), []);
});
