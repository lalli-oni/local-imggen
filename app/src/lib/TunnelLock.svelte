<script lang="ts">
	import { setTunnelLock } from '$lib/api';

	// #153: one box per project/character. Ticked = a thread working through `gen tunnel` may change it
	// (edit, promote, keep). Locked by default; the server only accepts the change from this app on tulu.
	let { kind, name, unlocked }: { kind: 'project' | 'character'; name: string; unlocked: boolean } = $props();
	let override = $state<boolean | null>(null);
	let failure = $state('');
	const on = $derived(override ?? unlocked);
	// the page component is reused between projects/characters: forget the last one's tick
	$effect(() => {
		void name;
		void unlocked;
		override = null;
		failure = '';
	});

	async function toggle(e: Event) {
		const want = (e.currentTarget as HTMLInputElement).checked;
		failure = '';
		override = want;
		try {
			override = await setTunnelLock(kind, name, want);
		} catch (err) {
			override = !want;
			failure = (err as Error).message;
		}
	}
</script>

<label class="lock small" title="Locked by default. Only you can change this, here on this machine.">
	<input type="checkbox" checked={on} onchange={toggle} />
	Let threads edit this {kind} through the tunnel
</label>
{#if failure}<p class="small fail" role="alert">{failure}</p>{/if}

<style>
	.lock {
		display: inline-flex;
		gap: 0.4rem;
		align-items: center;
		cursor: pointer;
	}
	.fail {
		color: var(--danger, #c33);
	}
</style>
