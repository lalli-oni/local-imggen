<script lang="ts">
	import ProjectTile from '$lib/ProjectTile.svelte';

	let { data } = $props();
</script>

<svelte:head><title>Projects · lil tulu's dream realm</title></svelte:head>

<div class="page">
	<div><p class="kicker-realm">Rituals</p>
		<h1>Projects</h1></div>
	{#if data.projects.length}
		<div class="cards">
			{#each data.projects as p (p.slug)}<ProjectTile {p} />{/each}
		</div>
	{:else}
		<p class="empty">No projects yet. Start one with <code>gen project new SLUG --prompt "..."</code></p>
	{/if}
</div>
