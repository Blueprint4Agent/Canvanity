import { useMemo, type ReactNode } from "react";
import { useCanvasCamera } from "../../../hooks/useCanvasCamera";
import { useCanvasPanMode } from "../../../hooks/useCanvasPanMode";
import { useCanvasShortcuts } from "../../../hooks/useCanvasShortcuts";
import { CANVAS_RULES } from "../../../canvas/canvasRules";

import { EXPLORE_SURFACE, EXPLORE_OVERVIEW, INTRO_RECT } from "./exploreTopics";
import { CanvasControls } from "./CanvasControls";
import { useCanvasSnapshot } from "../../../hooks/useCanvasSnapshot";
// Board detail pages use a narrower layout than the three landing canvases.
const BOARD_OVERVIEW = { x: 460, y: 164, width: 1000, height: 940 };
const BOARD_INTRO = { x: 460, y: 120, width: 500, height: 760 };

type Props = {
    boardDetail?: boolean;
    children: ReactNode;
    label: string;
    contentVersion?: string;
    onSearch?: () => void;
    overlay?: ReactNode;
};

/** Document and account state remain with the page; chrome matches Plaza. */
export function CommunityCanvas({
    children,
    boardDetail = false,
    label,
    contentVersion = label,
    onSearch,
    overlay,
}: Props) {
    const spaceHeld = useCanvasPanMode();
    const camera = useCanvasCamera(
        EXPLORE_SURFACE,
        boardDetail ? BOARD_INTRO : INTRO_RECT,
        boardDetail ? BOARD_OVERVIEW : EXPLORE_OVERVIEW,
        spaceHeld,
    );
    const snapshot = useCanvasSnapshot(camera.worldRef, EXPLORE_SURFACE, contentVersion);
    const { zoomAt, fit, viewportRef } = camera;
    const actions = useMemo(
        () => ({
            select: () => viewportRef.current?.focus({ preventScroll: true }),
            search: onSearch,
            zoomIn: () => zoomAt(CANVAS_RULES.zoomStep),
            zoomOut: () => zoomAt(1 / CANVAS_RULES.zoomStep),
            fit,
        }),
        [zoomAt, fit, viewportRef, onSearch],
    );
    useCanvasShortcuts(viewportRef, actions);
    return (
        <div className="explore-page community-canvas" data-tool={spaceHeld ? "hand" : "select"}>
            {overlay}
            <div
                role="region"
                onDragStart={(event) => event.preventDefault()}
                ref={viewportRef}
                className="explore-viewport"
                tabIndex={0}
                aria-label={label}
                data-dragging={camera.dragging}
                onClickCapture={camera.onClickCapture}
                onPointerDown={camera.onPointerDown}
                onPointerMove={camera.onPointerMove}
                onPointerUp={camera.onPointerUp}
                onPointerCancel={camera.onPointerUp}
                onLostPointerCapture={camera.onPointerUp}
                onKeyDown={(event) => {
                    if (!["+", "=", "-", "0"].includes(event.key)) camera.onKeyDown(event);
                }}
            >
                <div ref={camera.worldRef} className="explore-world">
                    <div className="community-canvas__content">{children}</div>
                </div>
            </div>
            <CanvasControls
                camera={camera}
                snapshot={snapshot}
                spaceHeld={spaceHeld}
                onReset={fit}
            />
        </div>
    );
}
