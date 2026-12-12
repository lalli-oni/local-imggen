<script lang="ts">
	import { untrack } from 'svelte';
	import type { Chip, Facet } from './filter';

	let {
		q,
		placeholder,
		sort,
		sorts,
		facets,
		chips,
		shown,
		total,
		onq,
		onsort,
		ontoggle,
		onremove,
		onclear
	}: {
		q: string;
		placeholder: string;
		sort: string;
		sorts: { value: string; label: string }[];
		facets: Facet[];
		chips: Chip[];
		shown: number;
		total: number;
		onq: (q: string) => void;
		onsort: (sort: string) => void;
		ontoggle: (param: string, key: string) => void;
		onremove: (key: string) => void;
		onclear: () => void;
	} = $props();

	// the box keeps what is typed; the URL (q) follows after a short pause
	let text = $state('');
	let timer: ReturnType<typeof setTimeout>;
	$effect(() => {
		// the URL changed (a chip, clear all, back button): drop a pending search and show it, but never
		// rewrite what is being typed (the URL only holds the trimmed text)
		if (q !== untrack(() => text.trim())) {
			clearTimeout(timer);
			text = q;
		}
		return () => clearTimeout(timer);
	});
	function typed() {
		clearTimeout(timer);
		timer = setTimeout(() => onq(text.trim()), 250);
	}
</script>

<div class="filters">
	<div class="bar">
		<input type="search" {placeholder} bind:value={text} oninput={typed} aria-label="Search" />
		<select value={sort} onchange={(e) => onsort(e.currentTarget.value)} aria-label="Sort by">
			{#each sorts as s (s.value)}<option value={s.value}>{s.label}</option>{/each}
		</select>
		<span class="muted small" aria-live="polite">{shown === total ? total : `${shown} of ${total}`}</span>
	</div>
	<div class="facets">
		{#each facets as f (f.param)}
			<div class="facet" role="group" aria-label={f.title}>
				<span class="muted small">{f.title}</span>
				{#each f.options as o (o.key)}
					<button class="opt" class:on={o.active} aria-pressed={o.active} onclick={() => ontoggle(f.param, o.key)}>
						{o.label} <span class="n">{o.count}</span>
					</button>
				{/each}
			</div>
		{/each}
	</div>
	{#if chips.length}
		<div class="active" aria-label="Active filters">
			{#each chips as c (c.key)}
				<span class="chip active-chip">
					{c.label}
					<button class="x" aria-label="Remove filter {c.label}" onclick={() => onremove(c.key)}>×</button>
				</span>
			{/each}
			<button class="clear" onclick={onclear}>Clear all</button>
		</div>
	{/if}
</div>

<style>
	.filters {
		display: flex;
		flex-direction: column;
		gap: 10px;
		margin-top: -12px;
	}
	.bar,
	.facets,
	.active,
	.facet {
		display: flex;
		flex-wrap: wrap;
		gap: 8px;
		align-items: center;
	}
	.facets {
		gap: 6px 18px;
	}
	.bar input[type='search'] {
		flex: 1 1 260px;
	}
	.opt {
		padding: 3px 10px;
		font-size: 13px;
		border-radius: 999px;
	}
	.opt.on {
		border-color: var(--ooze);
		color: var(--ooze);
	}
	.n {
		color: var(--muted);
		margin-left: 2px;
	}
	.active-chip {
		display: inline-flex;
		align-items: center;
		gap: 4px;
		color: var(--text);
	}
	.x {
		padding: 0 5px;
		border: 0;
		background: transparent;
		line-height: 1;
	}
	.clear {
		padding: 2px 10px;
		font-size: 13px;
	}
</style>
