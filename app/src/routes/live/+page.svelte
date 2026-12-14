<script lang="ts">
	import { onMount } from 'svelte';
	import { live } from '$lib/live.svelte';
	import { seconds } from '$lib/format';

	onMount(() => live.start());
	const s = $derived(live.status);
	const gib = (n: number | undefined) => (n == null ? '?' : n.toFixed(1));
</script>

<svelte:head><title>Live · lil tulu's dream realm</title></svelte:head>

<div class="page">
	<div class="section-head">
		<div>
			<p class="kicker-realm">Scrying pool</p>
			<h1>Live runs</h1>
		</div>
	</div>

	{#if live.down && !s}
		<p class="muted">Can't reach the app server.</p>
	{:else if s && s.queue === null}
		<p class="muted">ComfyUI is not answering (busy swapping, or down). <code>gen doctor</code> checks it.</p>
	{/if}

	{#if s && s.runs.length === 0 && s.queue !== null}
		<p class="muted">
			Nothing rendering.
			{#if s.queue.running || s.queue.pending}ComfyUI has {s.queue.running} running and {s.queue.pending} queued, from something that is not a
				<code>gen</code> run.{/if}
		</p>
	{/if}

	{#each s?.runs ?? [] as r (r.run)}
		<section class="run">
			<header>
				<a href="/runs/{r.run}" class="label">{r.prompt || r.run}</a>
				<span class="meta">{r.preset}{r.mode ? ` · ${r.mode}` : ''} · {seconds(r.elapsed)} elapsed</span>
			</header>
			<p>
				Image {Math.min(r.done + 1, r.count)} of {r.count}
				{#if r.stage}· <b>{r.stage}</b>{#if r.step && r.steps}{' '}step {r.step}/{r.steps}{/if}{/if}
			</p>
			<progress max={r.count} value={r.done}></progress>
		</section>
	{/each}

	{#if s?.memory}
		<p class="muted small">
			VRAM {gib(s.memory.vram)}/{gib(s.memory.vram_total)} GiB · RAM {gib(s.memory.ram)}/{gib(s.memory.ram_total)} GiB
			{#if s.memory.swap != null}· swap {gib(s.memory.swap)} GiB{/if}
		</p>
	{/if}

	{#if live.finished.length}
		<h2>Just ended</h2>
		<ul>
			{#each live.finished as f (f.run.run + f.at)}
				<li><a href="/runs/{f.run.run}">{f.run.prompt || f.run.run}</a> <span class="muted">{f.run.preset}</span></li>
			{/each}
		</ul>
	{/if}
</div>

<style>
	.run {
		background: var(--surface-card);
		border: 1px solid var(--border-1);
		border-radius: var(--radius-lg);
		padding: 14px 16px;
		margin-bottom: 12px;
	}
	.run header {
		display: flex;
		justify-content: space-between;
		gap: 12px;
	}
	.label {
		font-weight: 600;
	}
	.meta {
		color: var(--text-3);
		white-space: nowrap;
	}
	progress {
		width: 100%;
		accent-color: var(--tulu-400);
	}
</style>
