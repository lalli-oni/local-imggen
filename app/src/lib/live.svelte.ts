// Polls /api/live while the page is visible (#156); runs that disappear are kept as "just finished".
import type { LiveRun, LiveStatus } from './api';

export interface Finished {
	run: LiveRun;
	at: number;
}

class Live {
	status = $state<LiveStatus | null>(null);
	down = $state(false);
	finished = $state<Finished[]>([]);
	#timer: ReturnType<typeof setTimeout> | undefined;
	#users = 0;
	#gen = 0; // bumped on every start/stop so a tick already in flight drops out

	get busy(): boolean {
		return !!this.status && (this.status.runs.length > 0 || (this.status.queue?.running ?? 0) > 0);
	}

	/** Start polling; returns the stop function. Several components may start it. */
	start(): () => void {
		if (this.#users++ === 0) this.#tick(++this.#gen);
		return () => {
			if (--this.#users === 0) {
				this.#gen++;
				clearTimeout(this.#timer);
			}
		};
	}

	async #tick(gen: number) {
		if (!document.hidden) await this.refresh();
		if (gen !== this.#gen) return;
		this.#timer = setTimeout(() => this.#tick(gen), this.busy ? 2000 : 6000);
	}

	async refresh() {
		try {
			const res = await fetch('/api/live');
			if (!res.ok) throw new Error(String(res.status));
			const next = (await res.json()) as LiveStatus;
			const ids = new Set(next.runs.map((r) => r.run));
			const gone = (this.status?.runs ?? []).filter((r) => !ids.has(r.run));
			if (gone.length) {
				this.finished = [...gone.map((run) => ({ run, at: Date.now() })), ...this.finished].slice(0, 5);
			}
			this.status = next;
			this.down = false;
		} catch {
			this.down = true;
		}
	}
}

export const live = new Live();
