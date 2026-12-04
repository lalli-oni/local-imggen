// One full-screen viewer for every page: open(items, i) from any thumbnail.
export interface LightboxItem {
	url: string;
	title: string;
	caption?: string;
	href?: string; // "more about this image" (a run page)
	id?: string; // what the rate hook below gets back (a board image id, P:N)
}

export type PickRating = 'pick' | 'maybe' | 'reject';

// Review mode (#138): a page that can rate passes these, and the viewer then shows the rating,
// takes 1/2/3 (pick/maybe/reject, 0 clears) and moves on to the next image after a rating.
export interface ReviewHooks {
	ratingOf: (item: LightboxItem) => PickRating | null; // reads the page's live state
	rate: (item: LightboxItem, rating: PickRating | 'clear') => void;
}

class LightboxState {
	items = $state<LightboxItem[]>([]);
	index = $state(-1);
	review = $state<ReviewHooks | null>(null);
	compare = $state(-1); // a second image shown beside the current one (shift+arrows); -1 = none

	get current(): LightboxItem | null {
		return this.items[this.index] ?? null;
	}

	open(items: LightboxItem[], index = 0, review: ReviewHooks | null = null) {
		this.items = items;
		this.index = index;
		this.review = review;
		this.compare = -1;
	}

	close() {
		this.index = -1;
		this.compare = -1;
		this.review = null;
	}

	/** Shift+arrow: move the compare image (first press picks the neighbour of the current one). */
	stepCompare(by: number) {
		const n = this.items.length;
		if (n < 2) return;
		const from = this.compare < 0 ? this.index : this.compare;
		let next = (from + by + n) % n;
		if (next === this.index) next = (next + by + n) % n; // never compare an image with itself
		this.compare = next;
	}

	step(by: number) {
		if (!this.items.length) return;
		this.index = (this.index + by + this.items.length) % this.items.length;
	}
}

export const lightbox = new LightboxState();
