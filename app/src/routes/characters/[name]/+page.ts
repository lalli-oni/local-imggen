import { api, enc, type Character, type ProjectCard } from '$lib/api';
import type { PageLoad } from './$types';

export const load: PageLoad = async ({ fetch, params }) => {
	const [character, list] = await Promise.all([
		api<Character>(fetch, `characters/${enc(params.name)}`),
		api<{ projects: ProjectCard[] }>(fetch, 'projects')
	]);
	// the board counts of the projects that cast this character: that is where its images get picked
	return { character, boards: Object.fromEntries(list.projects.map((p) => [p.slug, p.counts])) };
};
