<script lang="ts">
	import { lightbox } from './lightbox.svelte';

	// Zoom is relative to the fitted size: 1 = fit the screen, natural = 1:1 pixels.
	let scale = $state(1);
	let tx = $state(0); // pan, in screen px, from the stage centre
	let ty = $state(0);
	let stageEl: HTMLElement | undefined = $state();
	let imgEl: HTMLImageElement | undefined = $state();

	// Pointers down on the stage (mouse, or one finger per pointer): pan with one, pinch with two.
	const pointers = new Map<number, { x: number; y: number }>();
	let pinchDist = 0;
	let pinchScale = 1;
	let moved = false; // a drag or pinch happened, so releasing does not close
	let pressedPicture = false; // the press began on the picture itself

	// Natural pixels per screen px at fit: 1:1 is this scale.
	function actualScale(): number {
		if (!imgEl || !imgEl.clientWidth) return 1;
		return Math.max(1, imgEl.naturalWidth / imgEl.clientWidth);
	}
	function maxScale(): number {
		return Math.max(8, actualScale());
	}

	function reset() {
		scale = 1;
		tx = 0;
		ty = 0;
	}

	// Keep the picture covering the stage: no panning past its edges.
	function clampPan() {
		if (!stageEl || !imgEl) return;
		const mx = Math.max(0, (imgEl.clientWidth * scale - stageEl.clientWidth) / 2);
		const my = Math.max(0, (imgEl.clientHeight * scale - stageEl.clientHeight) / 2);
		tx = Math.min(mx, Math.max(-mx, tx));
		ty = Math.min(my, Math.max(-my, ty));
	}

	// Zoom to `next`, keeping the point at (cx, cy) (offset from the stage centre) under the pointer.
	function zoomAt(next: number, cx: number, cy: number) {
		const s = Math.min(maxScale(), Math.max(1, next));
		const ratio = s / scale;
		tx = tx + (cx - tx) * (1 - ratio);
		ty = ty + (cy - ty) * (1 - ratio);
		scale = s;
		clampPan();
	}

	// Offset of a client point from the stage centre.
	function fromCentre(clientX: number, clientY: number) {
		if (!stageEl) return { x: 0, y: 0 };
		const r = stageEl.getBoundingClientRect();
		return { x: clientX - r.left - r.width / 2, y: clientY - r.top - r.height / 2 };
	}

	function zoomButton(factor: number) {
		zoomAt(scale * factor, 0, 0);
	}

	function toggleFit() {
		if (scale > 1.001) reset();
		else zoomAt(actualScale(), 0, 0);
	}

	function label(): string {
		if (scale <= 1.001 || !imgEl?.naturalWidth) return 'Fit';
		return `${Math.round(((scale * imgEl.clientWidth) / imgEl.naturalWidth) * 100)}%`;
	}

	// Zoom to a new picture always starts from fit.
	$effect(() => {
		void lightbox.index;
		reset();
	});

	function onkey(e: KeyboardEvent) {
		if (!lightbox.current) return;
		if (e.key === 'Escape') lightbox.close();
		else if (e.key === 'ArrowRight') lightbox.step(1);
		else if (e.key === 'ArrowLeft') lightbox.step(-1);
		else if (e.key === 'f') toggleFit();
		else if (e.key === '+' || e.key === '=') zoomButton(1.25);
		else if (e.key === '-') zoomButton(0.8);
		else if (e.key === '0') reset();
		else if (e.key === '1') zoomAt(actualScale(), 0, 0);
		else return;
		e.preventDefault();
	}

	function onwheel(e: WheelEvent) {
		e.preventDefault();
		const unit = e.deltaMode === 1 ? 16 : 1; // Firefox reports lines
		const p = fromCentre(e.clientX, e.clientY);
		zoomAt(scale * Math.exp(-e.deltaY * unit * 0.0015), p.x, p.y);
	}

	// A non-passive wheel listener, so the page does not scroll behind the picture.
	function wheelListener(node: HTMLElement, handler: (e: WheelEvent) => void) {
		node.addEventListener('wheel', handler, { passive: false });
		return {
			destroy() {
				node.removeEventListener('wheel', handler);
			}
		};
	}

	function pinchState() {
		const [a, b] = [...pointers.values()];
		return { dist: Math.hypot(a.x - b.x, a.y - b.y), mid: { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 } };
	}

	// The pinch baseline is the first two pointers; restart it whenever that pair can change.
	function startPinch() {
		pinchDist = pinchState().dist;
		pinchScale = scale;
		moved = true;
	}

	function onpointerdown(e: PointerEvent) {
		if (e.button !== 0 && e.pointerType === 'mouse') return;
		stageEl?.setPointerCapture(e.pointerId);
		pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
		if (pointers.size === 1) {
			moved = false;
			pressedPicture = e.target === imgEl;
		}
		if (pointers.size >= 2) startPinch();
	}

	function onpointermove(e: PointerEvent) {
		const prev = pointers.get(e.pointerId);
		if (!prev) return;
		const cur = { x: e.clientX, y: e.clientY };
		pointers.set(e.pointerId, cur);
		if (pointers.size === 1) {
			const dx = cur.x - prev.x;
			const dy = cur.y - prev.y;
			if (Math.abs(dx) + Math.abs(dy) > 3) moved = true;
			if (scale > 1) {
				tx += dx;
				ty += dy;
				clampPan();
			}
		} else if (pointers.size >= 2 && pinchDist > 0) {
			const { dist, mid } = pinchState();
			const p = fromCentre(mid.x, mid.y);
			zoomAt((pinchScale * dist) / pinchDist, p.x, p.y);
		}
	}

	function onpointerup(e: PointerEvent) {
		const wasOne = pointers.size === 1;
		pointers.delete(e.pointerId);
		if (pointers.size >= 2) startPinch();
		else pinchDist = 0;
		// A plain press-and-release on the empty stage (not the picture, not after a drag) closes, like the backdrop.
		if (wasOne && !moved && !pressedPicture && e.type === 'pointerup') lightbox.close();
	}

	function ondblclick(e: MouseEvent) {
		if (e.target !== imgEl) return;
		if (scale > 1.001) reset();
		else {
			const p = fromCentre(e.clientX, e.clientY);
			zoomAt(2.5, p.x, p.y);
		}
	}
</script>

<svelte:window onkeydown={onkey} />

{#if lightbox.current}
	{@const item = lightbox.current}
	<div class="lb" role="dialog" aria-modal="true" aria-label={item.title}>
		<button class="backdrop" aria-label="Close" onclick={() => lightbox.close()}></button>
		<div
			class="stage"
			class:zoomed={scale > 1.001}
			role="presentation"
			bind:this={stageEl}
			use:wheelListener={onwheel}
			onpointerdown={onpointerdown}
			onpointermove={onpointermove}
			onpointerup={onpointerup}
			onpointercancel={onpointerup}
		>
			<img
				bind:this={imgEl}
				src={item.url}
				alt={item.title}
				draggable="false"
				ondblclick={ondblclick}
				style="transform: translate({tx}px, {ty}px) scale({scale})"
			/>
		</div>
		<header>
			<div class="title">
				<strong>{item.title}</strong>
				{#if item.caption}<span>{item.caption}</span>{/if}
			</div>
			<div class="tools">
				<span class="count">{lightbox.index + 1} / {lightbox.items.length}</span>
				<button onclick={() => zoomButton(0.8)} aria-label="Zoom out (-)">−</button>
				<button class="zoom-level" onclick={() => reset()} title="0">{label()}</button>
				<button onclick={() => zoomButton(1.25)} aria-label="Zoom in (+)">+</button>
				<button onclick={toggleFit} title="f">{scale > 1.001 ? 'Fit' : '1:1'}</button>
				{#if item.href}<a class="btn" href={item.href} onclick={() => lightbox.close()}>Details</a>{/if}
				<a class="btn" href={item.url} target="_blank" rel="noopener">Open</a>
				<button onclick={() => lightbox.close()} aria-label="Close (Esc)">✕</button>
			</div>
		</header>
		{#if lightbox.items.length > 1}
			<button class="nav prev" aria-label="Previous (←)" onclick={() => lightbox.step(-1)}>‹</button>
			<button class="nav next" aria-label="Next (→)" onclick={() => lightbox.step(1)}>›</button>
		{/if}
	</div>
{/if}

<style>
	.lb {
		position: fixed;
		inset: 0;
		z-index: 50;
		display: grid;
		grid-template-rows: auto 1fr;
	}
	.backdrop {
		position: absolute;
		inset: 0;
		background: rgb(5 4 10 / 0.94);
		border: 0;
		border-radius: 0;
		cursor: zoom-out;
	}
	header {
		position: relative;
		grid-row: 1;
		display: flex;
		flex-wrap: wrap;
		gap: 12px;
		align-items: center;
		justify-content: space-between;
		padding: 10px 16px;
		background: rgb(13 11 20 / 0.8);
	}
	.title {
		display: flex;
		flex-direction: column;
		min-width: 0;
	}
	.title span {
		color: var(--muted);
		font-size: 13px;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}
	.tools {
		display: flex;
		flex-wrap: wrap;
		gap: 6px;
		align-items: center;
		flex-shrink: 0;
	}
	.count {
		color: var(--muted);
		font-size: 13px;
		margin-right: 4px;
	}
	.zoom-level {
		min-width: 3.5em;
		font-variant-numeric: tabular-nums;
	}
	.stage {
		position: relative;
		grid-row: 2;
		min-height: 0;
		display: grid;
		place-items: center;
		padding: 12px;
		overflow: hidden;
		touch-action: none; /* pinch and drag are ours, not the browser's */
		user-select: none;
		-webkit-user-select: none;
	}
	.stage img {
		max-width: 100%;
		max-height: 100%;
		object-fit: contain;
		box-shadow: 0 10px 60px rgb(0 0 0 / 0.6);
		transform-origin: center;
		will-change: transform;
		cursor: zoom-in;
		-webkit-user-drag: none;
	}
	.stage.zoomed img {
		cursor: grab;
	}
	.stage.zoomed:active img {
		cursor: grabbing;
	}
	.nav {
		position: absolute;
		top: 50%;
		transform: translateY(-50%);
		font-size: 34px;
		line-height: 1;
		width: 48px;
		height: 72px;
		background: rgb(13 11 20 / 0.6);
	}
	.prev {
		left: 8px;
	}
	.next {
		right: 8px;
	}
</style>
