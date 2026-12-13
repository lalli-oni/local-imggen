<script lang="ts">
	import { rate, type BoardImage, type Pass, type Rating } from '$lib/api';
	import { invalidateAll } from '$app/navigation';
	import StageBadge from '$lib/StageBadge.svelte';
	import Thumb from '$lib/Thumb.svelte';
	import TunnelLock from '$lib/TunnelLock.svelte';
	import { lightbox, type LightboxItem, type PickRating } from '$lib/lightbox.svelte';
	import { when } from '$lib/format';

	let { data } = $props();
	const p = $derived(data.project);

	type Filter = 'all' | 'pick' | 'maybe' | 'reject' | 'unrated';
	let filter = $state<Filter>('all');
	let hideRejects = $state(true);

	function shown(im: BoardImage): boolean {
		const r = ratingOf(im);
		if (hideRejects && r === 'reject' && filter === 'all') return false;
		if (filter === 'all') return true;
		if (filter === 'unrated') return !r;
		return r === filter;
	}

	const passes = $derived(
		p.passes
			.map((pass) => ({ ...pass, visible: pass.images.filter(shown) }))
			.filter((pass) => pass.visible.length || (filter === 'all' && !hideRejects))
	);

	// every visible image, in page order, so the lightbox arrows walk the whole board
	const items = $derived(
		passes.flatMap((pass) =>
			pass.visible.filter((im) => im.url).map((im): LightboxItem => item(pass, im))
		)
	);

	function item(pass: Pass, im: BoardImage): LightboxItem {
		const notes = im.notes.map((n) => `${n.author}: ${n.text}`).join(' · ');
		return {
			url: im.url!,
			id: im.id,
			title: `${im.id}${ratingOf(im) ? ` · ${ratingOf(im)}` : ''} · seed ${im.seed ?? '?'}`,
			caption: notes || pass.text || pass.extra || im.prompt || pass.prompt || ''
		};
	}

	const filters: { id: Filter; label: () => string }[] = [
		{ id: 'all', label: () => 'All' },
		{ id: 'pick', label: () => `Picks ${picks}` },
		{ id: 'maybe', label: () => `Maybe ${count('maybe')}` },
		{ id: 'reject', label: () => `Rejected ${count('reject')}` },
		{ id: 'unrated', label: () => `Unrated ${toRate}` }
	];
	const rated = (r: Rating) => r ?? '';

	// Rating (#136): the buttons under each image write board.json through the server, then the page
	// reloads its data. The click shows at once; a failed save puts the old rating back and says why.
	let local = $state<Record<string, Rating>>({});
	let failure = $state('');
	const ratingOf = (im: BoardImage): Rating => (im.id in local ? local[im.id] : im.rating);
	const all = $derived(p.passes.flatMap((x) => x.images));
	// the server's counts (every rated image, also ones whose pass folder is gone) moved by clicks not yet saved
	const count = (r: Rating) =>
		(r ? p.counts[r] : p.counts.unrated) +
		all.filter((im) => ratingOf(im) === r).length -
		all.filter((im) => im.rating === r).length;
	const picks = $derived(count('pick'));
	const toRate = $derived(count(null));

	const latest: Record<string, number> = {}; // per image: only the newest click settles it
	let clicks = 0;

	async function setRating(im: BoardImage, r: 'pick' | 'maybe' | 'reject') {
		const next: Rating = ratingOf(im) === r ? null : r; // a second click on the active button clears it
		const before = ratingOf(im);
		const mine = (latest[im.id] = ++clicks);
		local[im.id] = next;
		failure = '';
		try {
			await rate(p.slug, [im.id], next ?? 'clear');
		} catch (e) {
			if (latest[im.id] === mine) local[im.id] = before;
			failure = `Could not save ${im.id}: ${e instanceof Error ? e.message : e}`;
			return;
		}
		try {
			await invalidateAll(); // saved: a failed refresh must not undo it
		} catch {
			/* the next poll or reload shows the saved rating */
		}
		if (latest[im.id] === mine) delete local[im.id];
	}

	const byId = $derived(new Map(all.map((im) => [im.id, im])));
	// Review mode: the viewer rates with 1/2/3 and shows the live rating (the page's state, not a snapshot)
	const review = {
		ratingOf: (it: LightboxItem) => (byId.get(it.id ?? '') ? ratingOf(byId.get(it.id!)!) : null) as PickRating | null,
		rate: (it: LightboxItem, r: PickRating | 'clear') => {
			const im = byId.get(it.id ?? '');
			if (!im) return;
			if (r === 'clear') {
				if (ratingOf(im)) setRating(im, ratingOf(im) as PickRating); // the same rating again clears
			} else if (ratingOf(im) !== r) setRating(im, r);
		}
	};

	function open(pass: Pass, im: BoardImage) {
		lightbox.open(items, Math.max(0, items.findIndex((x) => x.url === im.url)), review);
	}

	function startReview() {
		const first = items.findIndex((x) => !review.ratingOf(x));
		lightbox.open(items, Math.max(0, first), review);
	}

</script>

<svelte:head><title>{p.title} · imagegen</title></svelte:head>

<div class="page">
	<header class="head">
		<div class="titles">
			<a href="/projects" class="small">Projects</a>
			<h1>{p.title} <span class="muted">v{p.version}</span></h1>
			<TunnelLock kind="project" name={p.slug} unlocked={p.tunnel_unlocked} />
			{#if p.brief}<p class="muted">{p.brief}</p>{/if}
		</div>
		<div class="chips">
			<span class="picks" title="Images rated pick: what the LoRA dataset takes"><b>{picks}</b> picked · {toRate} to rate</span>
			{#if p.stage}<StageBadge stage={p.stage.stage} character={p.stage.character} />{/if}
			{#each p.state.cast as name (name)}
				<a class="chip" href="/characters/{encodeURIComponent(name)}">{name}</a>
			{/each}
			{#if p.state.preset}<span class="chip">{p.state.preset}</span>{/if}
		</div>
	</header>

	<div class="layout">
		<div class="main">
			{#if p.assets.length || p.state.refs.length}
				<section class="section">
					<h2>Refs and assets</h2>
					<div class="thumbs" style="--thumb: 140px">
						{#each p.state.refs as r (r.name)}
							<figure>
								<Thumb
									url={r.url}
									alt={r.name}
									label="ref"
									onclick={() => r.url && lightbox.open([{ url: r.url, title: `ref ${r.name}`, caption: r.role }])}
								/>
								<figcaption class="small">{r.name}{#if r.role}<span class="muted"> · {r.role}</span>{/if}</figcaption>
							</figure>
						{/each}
						{#each p.assets as a (a.name)}
							<figure>
								<Thumb
									url={a.url}
									alt={a.name}
									label="v{a.current}"
									onclick={() =>
										a.url && lightbox.open([{ url: a.url, title: `${a.name} v${a.current}`, caption: a.reasons.join('; ') }])}
								/>
								<figcaption class="small">
									{a.name}
									{#if a.stale}<span class="chip warn" title={a.reasons.join('\n')}>stale</span>{/if}
								</figcaption>
							</figure>
						{/each}
					</div>
				</section>
			{/if}

			<section class="section">
				<div class="section-head">
					<h2>Board</h2>
					<p class="small muted how"><button class="go" onclick={startReview} disabled={!items.length}>Review images ({toRate} unrated)</button> opens them big: <b>1</b> pick · <b>2</b> maybe · <b>3</b> reject, arrows to move, shift+arrows to compare. Or use the buttons under each image (click again to undo; a rejected image hides unless you tick off “hide rejects” or open Rejected).</p>
					{#if failure}<p class="small fail" role="alert">{failure}</p>{/if}
					<div class="filters">
						{#each filters as f (f.id)}
							<button class:on={filter === f.id} onclick={() => (filter = f.id)}>{f.label()}</button>
						{/each}
						<label class="small muted"><input type="checkbox" bind:checked={hideRejects} /> hide rejects</label>
					</div>
				</div>
				{#each passes as pass (pass.n)}
					<article class="pass">
						<header>
							<strong>Pass {pass.n}</strong>
							<span class="muted small">v{pass.version} · {when(pass.at)} · {pass.author}</span>
							{#if pass.stage}<StageBadge stage={pass.stage} />{/if}
							{#if pass.sheet}<a class="small" href={pass.sheet} target="_blank" rel="noopener">contact sheet</a>{/if}
						</header>
						{#if pass.text || pass.extra}<p class="small pass-note">{pass.text ?? pass.extra}</p>{/if}
						{#if pass.missing}
							<p class="small muted">This pass's run folder is gone.</p>
						{/if}
						<div class="thumbs">
							{#each pass.visible as im (im.id)}
								<div class="cell {rated(ratingOf(im))}">
									<Thumb url={im.url} alt={im.id} label={im.id} rating={ratingOf(im)} onclick={() => open(pass, im)} />
									<div class="rate" role="group" aria-label="Rate {im.id}">
										<button class="r pick" class:on={ratingOf(im) === 'pick'} aria-pressed={ratingOf(im) === 'pick'} onclick={() => setRating(im, 'pick')}>Pick</button>
										<button class="r maybe" class:on={ratingOf(im) === 'maybe'} aria-pressed={ratingOf(im) === 'maybe'} onclick={() => setRating(im, 'maybe')}>Maybe</button>
										<button class="r reject" class:on={ratingOf(im) === 'reject'} aria-pressed={ratingOf(im) === 'reject'} onclick={() => setRating(im, 'reject')}>Reject</button>
									</div>
									{#each im.notes as n, i (i)}
										<p class="note small"><b>{n.author}</b> {n.text}</p>
									{/each}
								</div>
							{/each}
						</div>
					</article>
				{:else}
					<p class="empty">Nothing matches this filter.</p>
				{/each}
			</section>
		</div>

		<aside class="side">
			<section class="panel section">
				<h3>Prompt</h3>
				<pre class="prompt">{p.state.prompt || '(no prompt)'}</pre>
				{#if p.state.negative}
					<h3>Negative</h3>
					<pre class="prompt">{p.state.negative}</pre>
				{/if}
				{#if p.state.palette.length}
					<div class="swatches">
						{#each p.state.palette as col (col)}<span class="swatch" style:background={col} title={col}></span>{/each}
					</div>
				{/if}
				{#if p.state.docs.length}<p class="small muted">Docs: {p.state.docs.join(', ')}</p>{/if}
			</section>

			{#if p.notes.length}
				<section class="panel section">
					<h3>Board notes</h3>
					{#each [...p.notes].reverse() as n, i (i)}
						<p class="note small"><b>{n.author}</b> {n.text} <span class="muted">{when(n.at)}</span></p>
					{/each}
				</section>
			{/if}

			<section class="panel section">
				<h3>History</h3>
				<ol class="history">
					{#each p.versions as v (v.version)}
						<li>
							<strong>v{v.version}</strong>
							<span>{v.note || v.changed.join(', ') || 'created'}</span>
							<span class="muted small">{v.author} · {when(v.at)}</span>
						</li>
					{/each}
				</ol>
			</section>
		</aside>
	</div>
</div>

<style>
	.head {
		display: flex;
		flex-wrap: wrap;
		justify-content: space-between;
		align-items: flex-end;
		gap: 12px;
	}
	.head p {
		margin: 4px 0 0;
	}
	.layout {
		display: grid;
		grid-template-columns: minmax(0, 1fr) 260px;
		gap: 24px;
		align-items: start;
	}
	@media (max-width: 1000px) {
		.layout {
			grid-template-columns: 1fr;
		}
	}
	.main {
		display: flex;
		flex-direction: column;
		gap: 28px;
		min-width: 0;
	}
	.side {
		display: flex;
		flex-direction: column;
		gap: 14px;
	}
	figure {
		margin: 0;
		display: flex;
		flex-direction: column;
		gap: 4px;
	}
	figcaption {
		display: flex;
		gap: 6px;
		align-items: center;
	}
	.filters {
		display: flex;
		flex-wrap: wrap;
		gap: 6px;
		align-items: center;
	}
	.filters button.on {
		border-color: var(--accent);
		color: var(--accent);
	}
	.pass {
		display: flex;
		flex-direction: column;
		gap: 8px;
		padding-top: 6px;
	}
	.pass header {
		display: flex;
		flex-wrap: wrap;
		gap: 10px;
		align-items: center;
	}
	.pass-note {
		margin: 0;
		color: var(--violet);
	}
	.cell {
		display: flex;
		flex-direction: column;
		gap: 4px;
	}
	.how {
		margin: 4px 0 0;
		flex-basis: 100%;
	}
	.go {
		border-color: var(--accent);
		color: var(--accent);
	}
	.fail {
		margin: 4px 0 0;
		color: var(--red);
	}
	.picks b {
		color: var(--green);
		font-size: 18px;
	}
	.rate {
		display: grid;
		grid-template-columns: repeat(3, 1fr);
		gap: 4px;
	}
	.r {
		padding: 6px 2px;
		font-size: 12px;
	}
	.r.pick.on {
		background: var(--green);
		border-color: var(--green);
		color: #07120b;
	}
	.r.maybe.on {
		background: var(--gold);
		border-color: var(--gold);
		color: #1a1303;
	}
	.r.reject.on {
		background: var(--red);
		border-color: var(--red);
		color: #1a0508;
	}
	.note {
		margin: 0;
		color: var(--muted);
	}
	.note b {
		color: var(--text);
		font-weight: 600;
	}
	.history {
		list-style: none;
		margin: 0;
		padding: 0;
		display: flex;
		flex-direction: column;
		gap: 8px;
		max-height: 340px;
		overflow: auto;
	}
	.history li {
		display: flex;
		flex-direction: column;
	}
</style>
