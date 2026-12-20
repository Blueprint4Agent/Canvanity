import { useLayoutEffect, useMemo, useRef, useState, type ReactNode } from "react";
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
    expandable?: boolean;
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
    expandable = false,
    label,
    contentVersion = label,
    onSearch,
    overlay,
}: Props) {
    const spaceHeld = useCanvasPanMode();
    const content = useRef<HTMLDivElement>(null);
    const [surface, setSurface] = useState(EXPLORE_SURFACE);
    useLayoutEffect(() => {
        const node = content.current;
        if (!expandable || !node) return;
        const scene = node.closest(".community-canvas");
        const tools = scene?.querySelector<HTMLElement>(".explore-map");
        const heading = scene?.querySelector<HTMLElement>(".plaza-heading");
        const measure = () => {
            const minHeight = Math.max(
                node.offsetTop + node.offsetHeight + 360,
                window.innerHeight / CANVAS_RULES.plazaZoom + node.offsetTop,
            );
            // Keep the map and the camera in the same aspect ratio on every screen.
            const ratio =
                window.innerWidth < 700
                    ? 4 / 5
                    : EXPLORE_SURFACE.bounds.width / EXPLORE_SURFACE.bounds.height;
            const width = Math.max(node.offsetWidth + 400, Math.ceil(minHeight * ratio));
            const height = Math.round(width / ratio);
            const spread = {
                left: (width - node.offsetWidth) / 2,
                top: node.offsetTop,
                height: node.offsetHeight,
                controls: tools?.offsetTop ?? window.innerHeight,
                header: parseFloat(getComputedStyle(node).getPropertyValue("--plaza-top")) || 0,
            };
            setSurface((previous) =>
                previous.bounds.width === width &&
                previous.bounds.height === height &&
                previous.spread?.left === spread.left &&
                previous.spread.top === spread.top &&
                previous.spread.header === spread.header &&
                previous.spread.controls === spread.controls &&
                previous.spread.height === spread.height
                    ? previous
                    : { ...EXPLORE_SURFACE, bounds: { width, height }, spread },
            );
        };
        const observer = new ResizeObserver(measure);
        observer.observe(node);
        if (tools) observer.observe(tools);
        if (heading) observer.observe(heading);
        observer.observe(document.documentElement);
        measure();
        return () => observer.disconnect();
    }, [expandable]);
    const camera = useCanvasCamera(
        surface,
        boardDetail ? BOARD_INTRO : INTRO_RECT,
        boardDetail ? BOARD_OVERVIEW : EXPLORE_OVERVIEW,
        spaceHeld,
        expandable ? content : undefined,
    );
    const snapshot = useCanvasSnapshot(camera.worldRef, surface, contentVersion);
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
                    <div ref={content} className="community-canvas__content" data-feed={expandable}>
                        {children}
                    </div>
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
