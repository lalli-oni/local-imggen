<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import FilterBar from '$lib/FilterBar.svelte';
	import ProjectTile from '$lib/ProjectTile.svelte';
	import * as F from '$lib/filter';

	let { data } = $props();

	// the filter lives in the URL query string: reload or share it and the same list comes back
	const filter = $derived(F.parseProjectFilter(page.url.searchParams));
	const shown = $derived(F.filterProjects(data.projects, filter));
	const facets = $derived(F.projectFacets(data.projects, filter));
	const chips = $derived(F.projectChips(filter));

	function set(f: F.ProjectFilter) {
		const u = new URL(page.url);
		const keep = new URLSearchParams(u.search);
		for (const k of ['q', 'sort', 'stale', 'picks', 'unrated', 'recent', 'cast', 'stage', 'refs', 'project']) keep.delete(k);
		F.projectParams(f).forEach((v, k) => keep.set(k, v));
		u.search = keep.toString();
		goto(u, { replaceState: true, keepFocus: true, noScroll: true });
	}
	function toggle(param: string, key: string) {
		if (param === 'cast') return set({ ...filter, cast: filter.cast === key ? null : key });
		const flag = key as F.ProjectFlag;
		set({ ...filter, flags: filter.flags.includes(flag) ? filter.flags.filter((x) => x !== flag) : [...filter.flags, flag] });
	}
</script>

<svelte:head><title>Projects · lil tulu's dream realm</title></svelte:head>

<div class="page">
	<div><p class="kicker-realm">Rituals</p>
		<h1>Projects</h1></div>
	{#if data.projects.length}
		<FilterBar
			q={filter.q}
			placeholder="Search name and brief"
			sort={filter.sort}
			sorts={[
				{ value: 'updated', label: 'Last updated' },
				{ value: 'name', label: 'Name' },
				{ value: 'passes', label: 'Most passes' }
			]}
			{facets}
			{chips}
			shown={shown.length}
			total={data.projects.length}
			onq={(q) => set({ ...filter, q })}
			onsort={(s) => set({ ...filter, sort: s as F.ProjectSort })}
			ontoggle={toggle}
			onremove={(k) => set(F.withoutProjectChip(filter, k))}
			onclear={() => set(F.clearProjectFilter(filter))}
		/>
		{#if shown.length}
			<div class="cards">
				{#each shown as p (p.slug)}<ProjectTile {p} />{/each}
			</div>
		{:else}
			<div class="empty">
				<p>No projects match {chips.map((c) => c.label).join(', ')}.</p>
				<button onclick={() => set(F.clearProjectFilter(filter))}>Clear filters</button>
			</div>
		{/if}
	{:else}
		<p class="empty">No projects yet. Start one with <code>gen project new SLUG --prompt "..."</code></p>
	{/if}
</div>
