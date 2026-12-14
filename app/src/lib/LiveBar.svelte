<script lang="ts">
	import { onMount } from 'svelte';
	import { live } from './live.svelte';

	onMount(() => live.start());
	const first = $derived(live.status?.runs[0]);
	const pct = $derived(first && first.count > 0 ? Math.round((first.done / first.count) * 100) : 0);
</script>

{#if live.busy}
	<a class="bar" href="/live" aria-live="polite">
		<span class="dot" aria-hidden="true"></span>
		{#if first}
			<b>{first.preset}</b>
			<span>image {Math.min(first.done + 1, first.count)}/{first.count}
				{#if first.stage}· {first.stage}{#if first.step && first.steps}{' '}{first.step}/{first.steps}{/if}{/if}</span>
			<span class="track" aria-hidden="true"><i style:width="{pct}%"></i></span>
		{:else}
			<b>ComfyUI is busy</b>
		{/if}
		{#if live.status && live.status.runs.length > 1}<span>+{live.status.runs.length - 1} more</span>{/if}
		{#if live.status?.queue?.pending}<span>{live.status.queue.pending} queued</span>{/if}
	</a>
{/if}

<style>
	.bar {
		display: flex;
		align-items: center;
		gap: 12px;
		padding: 6px 24px;
		background: var(--surface-selected);
		border-bottom: 1px solid var(--border-2);
		color: var(--text-1);
		font-size: 0.9rem;
	}
	.dot {
		width: 9px;
		height: 9px;
		border-radius: 50%;
		background: var(--ooze);
		box-shadow: var(--glow-ooze-sm);
		animation: pulse 1.4s ease-in-out infinite;
	}
	.track {
		flex: 0 1 160px;
		height: 6px;
		border-radius: 3px;
		background: var(--abyss-700);
		overflow: hidden;
	}
	.track i {
		display: block;
		height: 100%;
		background: var(--tulu-400);
		transition: width 0.4s var(--ease-out);
	}
	@keyframes pulse {
		50% {
			opacity: 0.35;
		}
	}
	@media (prefers-reduced-motion: reduce) {
		.dot {
			animation: none;
		}
		.track i {
			transition: none;
		}
	}
</style>
