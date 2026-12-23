export type BoardPosition = { size: number; shift: number };

// The directory fetches at most six boards. Pick the slots once per visit so
// the minimap, images and keyboard order stay in sync while the view updates.
export function createBoardLayout(random = Math.random) {
    const order = Array.from({ length: 6 }, (_, i) => i);
    for (let i = order.length - 1; i > 0; i--) {
        const j = Math.floor(random() * (i + 1));
        [order[i], order[j]] = [order[j], order[i]];
    }
    const slots = order.map(() => ({ size: random(), shift: random() }));
    return { order, slots, mirror: random() < 0.5 };
}
