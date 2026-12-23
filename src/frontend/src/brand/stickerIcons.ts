import type { IconName, IconSet } from "../design/IconProvider";
import { inkIcons } from "./inkIcons";
import sheet from "./souvenirs.webp";

// Each cell of the transparent sheet is a square. Map in reading order.
const rows = [
    ["RecommendIcon", "BoardIcon", "Flame", "Pin", "Clock3", "InterestIcon"],
    ["Hash", "Heart", "Eye", "MousePointer2", "Hand", "EyeOff"],
    ["ZoomIn", "ZoomOut", "Scan", "Plus", "BookOpen", "UserRound"],
    ["Bell", "Settings", "LayoutGrid", "WandSparkles", "ArrowLeft", "SlidersHorizontal"],
    ["Sun", "Keyboard", "MessageSquare", "Code2", "Layers", "Github"],
] as const satisfies readonly (readonly IconName[])[];

const stickers: Partial<Record<IconName, IconSet[IconName]>> = {};
rows.forEach((row, y) => {
    row.forEach((name, x) => {
        stickers[name] = { sheet, x, y, columns: row.length, rows: rows.length };
    });
});

export const stickerIcons: IconSet = { ...inkIcons, ...stickers };
