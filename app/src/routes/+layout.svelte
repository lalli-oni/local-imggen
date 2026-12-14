<script lang="ts">
	import '../app.css';
	import { page, navigating } from '$app/state';
	import Lightbox from '$lib/Lightbox.svelte';
	import LiveBar from '$lib/LiveBar.svelte';

	let { children } = $props();
	// The realm's names for the pages; `hint` is the plain name, shown on hover and read by screen readers.
	const nav = [
		{ href: '/', label: 'Sanctum', hint: 'Home' },
		{ href: '/projects', label: 'Rituals', hint: 'Projects' },
		{ href: '/characters', label: 'Familiars', hint: 'Characters' },
		{ href: '/wallpapers', label: 'Vistas', hint: 'Wallpapers' },
		{ href: '/prompts', label: 'Incantations', hint: 'Prompts' },
		{ href: '/live', label: 'Scrying', hint: 'Live runs' },
		{ href: '/runs', label: 'Dream log', hint: 'All runs' }
	];
	const active = (href: string) =>
		href === '/' ? page.url.pathname === '/' : page.url.pathname.startsWith(href);
</script>

<div class="shell">
	<header class="top">
		<a href="/" class="brand" aria-label="lil tulu's dream realm (imagegen home)"
			><img class="mark" src="/tulu/tulu-sticker.svg" alt="" width="36" height="36" />
			<span class="word"><b>lil tulu</b>'s dream realm</span></a
		>
		<nav>
			{#each nav as n (n.href)}
				<a
					href={n.href}
					title={n.hint}
					aria-label={n.hint}
					class:active={active(n.href)}
					aria-current={active(n.href) ? 'page' : undefined}>{n.label}</a
				>
			{/each}
		</nav>
		{#if navigating.to}<span class="loading" aria-label="Loading"></span>{/if}
	</header>
	<LiveBar />
	<main>
		{@render children()}
	</main>
</div>
<Lightbox />

<style>
	.shell {
		min-height: 100vh;
	}
	.top {
		position: sticky;
		top: 0;
		z-index: 10;
		display: flex;
		align-items: center;
		gap: 24px;
		padding: 10px 24px;
		background: var(--surface-panel);
		backdrop-filter: blur(18px) saturate(140%);
		border-bottom: 1px solid var(--line);
	}
	.brand {
		color: var(--text);
		white-space: nowrap;
	}
	.brand {
		display: flex;
		align-items: center;
		gap: 8px;
	}
	.word {
		font-family: var(--font-display);
		font-weight: 500;
		color: var(--text-2);
	}
	.word b {
		font-weight: 700;
		color: var(--ooze);
		text-shadow: var(--glow-text-ooze);
	}
	.mark {
		display: block;
		animation: tulu-bob 3s ease-in-out infinite;
	}
	nav {
		display: flex;
		gap: 4px;
		overflow-x: auto;
	}
	nav a {
		color: var(--muted);
		padding: 6px 12px;
		border-radius: 8px;
		white-space: nowrap;
	}
	nav a:hover {
		color: var(--text);
		background: var(--surface-hover);
		text-decoration: none;
	}
	nav a.active {
		color: var(--ooze);
		background: var(--surface-selected);
	}
	.loading {
		margin-left: auto;
		width: 60px;
		height: 3px;
		border-radius: 3px;
		background: linear-gradient(90deg, var(--accent), var(--violet), var(--cyan), var(--accent));
		background-size: 200% 100%;
		animation: slide 1s linear infinite;
	}
	@keyframes slide {
		to {
			background-position: -200% 0;
		}
	}
	main {
		max-width: 1500px;
		margin: 0 auto;
		padding: 24px;
	}
	@media (max-width: 640px) {
		.top {
			gap: 12px;
			padding: 8px 16px;
		}
		main {
			padding: 16px;
		}
	}
</style>
