<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import CharacterTile from '$lib/CharacterTile.svelte';
	import FilterBar from '$lib/FilterBar.svelte';
	import * as F from '$lib/filter';

	let { data } = $props();

	// the filter lives in the URL query string: reload or share it and the same list comes back
	const filter = $derived(F.parseCharacterFilter(page.url.searchParams));
	const shown = $derived(F.filterCharacters(data.characters, filter));
	const facets = $derived(F.characterFacets(data.characters, filter));
	const chips = $derived(F.characterChips(filter));

	function set(f: F.CharacterFilter) {
		const u = new URL(page.url);
		const keep = new URLSearchParams(u.search);
		for (const k of ['q', 'sort', 'stale', 'picks', 'unrated', 'recent', 'cast', 'stage', 'refs', 'project']) keep.delete(k);
		F.characterParams(f).forEach((v, k) => keep.set(k, v));
		u.search = keep.toString();
		goto(u, { replaceState: true, keepFocus: true, noScroll: true });
	}
	function toggle(param: string, key: string) {
		if (param === 'stage') set({ ...filter, stage: filter.stage === key ? null : (key as F.CharacterFilter['stage']) });
		else if (param === 'refs') set({ ...filter, refs: filter.refs === key ? null : (key as F.RefFilter) });
		else set({ ...filter, project: filter.project === key ? null : key });
	}
</script>

<svelte:head><title>Characters · lil tulu's dream realm</title></svelte:head>

<div class="page">
	<div><p class="kicker-realm">Familiars</p>
		<h1>Characters</h1></div>
	{#if data.characters.length}
		<FilterBar
			q={filter.q}
			placeholder="Search name and description"
			sort={filter.sort}
			sorts={[
				{ value: 'updated', label: 'Last updated' },
				{ value: 'name', label: 'Name' },
				{ value: 'versions', label: 'Most versions' }
			]}
			{facets}
			{chips}
			shown={shown.length}
			total={data.characters.length}
			onq={(q) => set({ ...filter, q })}
			onsort={(s) => set({ ...filter, sort: s as F.CharacterSort })}
			ontoggle={toggle}
			onremove={(k) => set(F.withoutCharacterChip(filter, k))}
			onclear={() => set(F.clearCharacterFilter(filter))}
		/>
		{#if shown.length}
			<div class="cards">
				{#each shown as c (c.name)}<CharacterTile {c} />{/each}
			</div>
		{:else}
			<div class="empty">
				<p>No characters match {chips.map((c) => c.label).join(', ')}.</p>
				<button onclick={() => set(F.clearCharacterFilter(filter))}>Clear filters</button>
			</div>
		{/if}
	{:else}
		<p class="empty">No characters yet. <code>gen char new NAME --description "..."</code></p>
	{/if}
</div>
