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
	side = $state<'a' | 'b'>('a'); // while comparing: which of the two the number keys rate (left/right switch)

	get current(): LightboxItem | null {
		return this.items[this.index] ?? null;
	}

	open(items: LightboxItem[], index = 0, review: ReviewHooks | null = null) {
		this.items = items;
		this.index = index;
		this.review = review;
		this.compare = -1;
		this.side = 'a';
	}

	close() {
		this.index = -1;
		this.compare = -1;
		this.review = null;
	}

	/** Shift+arrow: start comparing (the neighbour of the current image), or, while comparing, swap the
	 *  image that is not being rated for the next one. Plain arrows then only switch sides. */
	stepCompare(by: number) {
		const n = this.items.length;
		if (n < 2) return;
		const moveA = this.compare >= 0 && this.side === 'b';
		const from = this.compare < 0 ? this.index : moveA ? this.index : this.compare;
		const fixed = moveA ? this.compare : this.index;
		let next = (from + by + n) % n;
		if (next === fixed) next = (next + by + n) % n; // never compare an image with itself
		if (moveA) this.index = next;
		else this.compare = next;
	}

	/** The image the number keys rate. */
	get rated(): LightboxItem | null {
		return this.compare >= 0 && this.side === 'b' ? (this.items[this.compare] ?? null) : this.current;
	}

	step(by: number) {
		if (!this.items.length) return;
		this.index = (this.index + by + this.items.length) % this.items.length;
	}
}

export const lightbox = new LightboxState();
