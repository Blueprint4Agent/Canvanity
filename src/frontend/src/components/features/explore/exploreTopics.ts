import { validateSurface } from "../../../canvas/canvasRules";
export const EXPLORE_SURFACE = validateSurface({
    kind: "ui",
    bounds: { width: 3200, height: 2100 },
});
export const WORLD = EXPLORE_SURFACE.bounds;
export const EXPLORE_OVERVIEW = { x: 340, y: 160, width: 2180, height: 1370 };
export const INTRO_RECT = { x: 460, y: 220, width: 700, height: 180 };
