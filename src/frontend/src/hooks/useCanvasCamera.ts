import { useLocation } from "react-router-dom";
import { useCanvasPositions } from "./useCanvasSnapshotCache";
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import type { KeyboardEvent, PointerEvent, MouseEvent } from "react";
import {
    clampZoom,
    constrainCamera,
    validateSurface,
    CANVAS_RULES,
    resistCanvasEdge,
    type CanvasSurface,
} from "../canvas/canvasRules";

type Camera = import("../canvas/canvasRules").CanvasCamera;
type Point = { x: number; y: number };
const distance = (a: Point, b: Point) => Math.hypot(a.x - b.x, a.y - b.y);

// Preserve the visible top-left of a Plaza spread. After a manual pan past an
// edge, zoom around the pointer on that axis so readers can inspect the rest.
function zoomFrom(
    surface: CanvasSurface,
    previous: Camera,
    zoom: number,
    origin: Point,
    midpoint = origin,
): Camera {
    const { spread } = surface;
    const anchor = (position: number, offset: number | undefined, focus: number, end: number) => {
        const edge = offset === undefined ? -1 : position + offset * previous.zoom;
        const pin = edge >= 0 && Math.min(zoom, previous.zoom) >= CANVAS_RULES.plazaZoom;
        const start = pin ? edge : focus;
        return start + (end - focus) - ((start - position) * zoom) / previous.zoom;
    };
    return {
        x: anchor(previous.x, spread?.left, origin.x, midpoint.x),
        y: anchor(previous.y, spread?.top, origin.y, midpoint.y),
        zoom,
    };
}

/** High-frequency camera geometry stays outside React's content render loop. */
export function useCanvasCamera(
    surface: CanvasSurface,
    initialFocus?: { x: number; y: number; width: number; height: number },
    initialOverview?: { x: number; y: number; width: number; height: number },
    panEnabled = false,
    feedContent?: React.RefObject<HTMLDivElement>,
) {
    const positions = useCanvasPositions();
    const { key } = useLocation();
    validateSurface(surface);
    const activeSurface = useRef(surface);
    const viewportRef = useRef<HTMLDivElement>(null);
    const worldRef = useRef<HTMLDivElement>(null);
    const mapWindowRef = useRef<HTMLSpanElement>(null);
    const headerBounds = useRef({ top: 0, header: 0 });
    const camera = useRef<Camera>({ x: 0, y: 0, zoom: 1 });
    const frame = useRef<number | null>(null);
    const rendered = useRef<Camera | null>(null);
    const animate = useRef(false);
    const lastFrame = useRef(0);
    const pointers = useRef(new Map<number, Point>());
    const suppressClick = useRef(false);
    const gesture = useRef<{ camera: Camera; points: Point[] } | null>(null);
    const [zoom, setZoom] = useState(1);
    const [dragging, setDragging] = useState(false);
    const edge = useRef<Point>({ x: 0, y: 0 });
    const edgeTarget = useRef<Point>({ x: 0, y: 0 });
    const edgeHeld = useRef(false);
    const edgeTimer = useRef<number | undefined>(undefined);

    const paint = useCallback((smooth = false) => {
        animate.current = smooth && !window.matchMedia("(prefers-reduced-motion: reduce)").matches;
        if (worldRef.current)
            worldRef.current.dataset.cameraMoving = String(
                Boolean(
                    animate.current ||
                    edge.current.x ||
                    edge.current.y ||
                    (edgeHeld.current && (edgeTarget.current.x || edgeTarget.current.y)),
                ),
            );
        if (frame.current !== null) return;
        const draw = (time: number) => {
            frame.current = null;
            const viewport = viewportRef.current;
            const world = worldRef.current;
            if (!viewport || !world) return;
            const surface = activeSurface.current;
            const WORLD = surface.bounds;
            const target = constrainCamera(camera.current, surface, {
                width: viewport.clientWidth,
                height: viewport.clientHeight,
            });
            camera.current = target;
            const previous = rendered.current ?? target;
            const progress = animate.current
                ? 1 - Math.exp(-Math.min(40, time - (lastFrame.current || time - 16)) / 65)
                : 1;
            const interpolated = constrainCamera(
                {
                    x: previous.x + (target.x - previous.x) * progress,
                    y: previous.y + (target.y - previous.y) * progress,
                    zoom: previous.zoom + (target.zoom - previous.zoom) * progress,
                },
                surface,
                { width: viewport.clientWidth, height: viewport.clientHeight },
            );
            const pending =
                Math.abs(interpolated.zoom - target.zoom) > 0.0001 ||
                Math.abs(interpolated.x - target.x) > 0.1 ||
                Math.abs(interpolated.y - target.y) > 0.1;
            const next = pending ? interpolated : target;
            rendered.current = next;
            const dt = Math.min(40, time - (lastFrame.current || time - 16));
            const desired = edgeHeld.current ? edgeTarget.current : { x: 0, y: 0 };
            const edgeProgress = window.matchMedia("(prefers-reduced-motion: reduce)").matches
                ? 1
                : 1 - Math.exp(-dt / CANVAS_RULES.edgeReturnMs);
            const edgeAxis = (value: number, target: number) =>
                Math.abs(target - value) < 0.1 ? target : value + (target - value) * edgeProgress;
            edge.current = {
                x: edgeAxis(edge.current.x, desired.x),
                y: edgeAxis(edge.current.y, desired.y),
            };
            lastFrame.current = time;
            const visual = { x: next.x + edge.current.x, y: next.y + edge.current.y };
            const { top, header } = surface.spread ?? headerBounds.current;
            const start = visual.y + top * next.zoom;
            const overlap = String(start < header);
            if (viewport.dataset.overlap !== overlap) viewport.dataset.overlap = overlap;
            if (surface.spread) {
                const { height, controls } = surface.spread;
                const bottomOverlap = String(start + height * next.zoom > controls);
                if (viewport.dataset.bottomOverlap !== bottomOverlap)
                    viewport.dataset.bottomOverlap = bottomOverlap;
            }
            world.dataset.edgeX = String(edge.current.x);
            world.dataset.edgeY = String(edge.current.y);
            world.dataset.logicalX = String(next.x);
            world.dataset.logicalY = String(next.y);
            world.style.transform = `translate3d(${visual.x}px, ${visual.y}px, 0) scale(${next.zoom})`;
            world.style.width = `${WORLD.width}px`;
            world.style.height = `${WORLD.height}px`;
            viewport.style.backgroundSize = `${CANVAS_RULES.gridSize * next.zoom}px ${CANVAS_RULES.gridSize * next.zoom}px`;
            viewport.style.backgroundPosition = `${visual.x}px ${visual.y}px`;
            const mapWindow = mapWindowRef.current;
            if (mapWindow) {
                mapWindow.hidden =
                    viewport.clientWidth >= WORLD.width * next.zoom &&
                    viewport.clientHeight >= WORLD.height * next.zoom;
                mapWindow.style.left = `${Math.max(0, -next.x / next.zoom / WORLD.width) * 100}%`;
                mapWindow.style.top = `${Math.max(0, -next.y / next.zoom / WORLD.height) * 100}%`;
                mapWindow.style.width = `${Math.min(1, viewport.clientWidth / next.zoom / WORLD.width) * 100}%`;
                mapWindow.style.height = `${Math.min(1, viewport.clientHeight / next.zoom / WORLD.height) * 100}%`;
            }
            const returning = Boolean(edge.current.x || edge.current.y);
            const edgePending =
                Math.abs(edge.current.x - desired.x) > 0.1 ||
                Math.abs(edge.current.y - desired.y) > 0.1;
            world.dataset.cameraMoving = String((animate.current && pending) || returning);
            if ((animate.current && pending) || edgePending || (returning && !edgeHeld.current))
                frame.current = requestAnimationFrame(draw);
            else {
                animate.current = false;
                lastFrame.current = 0;
            }
        };
        frame.current = requestAnimationFrame(draw);
    }, []);
    const clearEdge = useCallback(() => {
        if (edgeTimer.current !== undefined) clearTimeout(edgeTimer.current);
        edge.current = { x: 0, y: 0 };
        edgeTarget.current = { x: 0, y: 0 };
        edgeHeld.current = false;
    }, []);
    const releaseEdge = useCallback(() => {
        if (edgeTimer.current !== undefined) clearTimeout(edgeTimer.current);
        edgeHeld.current = false;
        paint();
    }, [paint]);
    const applyPan = useCallback(
        (requested: Camera, accumulate = false) => {
            const viewport = viewportRef.current;
            if (!viewport) return;
            const bounded = constrainCamera(requested, activeSurface.current, {
                width: viewport.clientWidth,
                height: viewport.clientHeight,
            });
            const dx = requested.x - bounded.x,
                dy = requested.y - bounded.y;
            if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) clearEdge();
            else {
                edgeTarget.current.x = dx
                    ? resistCanvasEdge(dx + (accumulate ? edgeTarget.current.x * 1.5 : 0))
                    : 0;
                edgeTarget.current.y = dy
                    ? resistCanvasEdge(dy + (accumulate ? edgeTarget.current.y * 1.5 : 0))
                    : 0;
                edgeHeld.current = Boolean(dx || dy);
            }
            camera.current = bounded;
            paint();
        },
        [paint, clearEdge],
    );
    useEffect(() => {
        if (!panEnabled) {
            for (const id of pointers.current.keys())
                if (viewportRef.current?.hasPointerCapture(id))
                    viewportRef.current.releasePointerCapture(id);
            pointers.current.clear();
            gesture.current = null;
            setDragging(false);
            releaseEdge();
        }
    }, [panEnabled, releaseEdge]);
    const focus = useCallback(
        (rect: { x: number; y: number; width: number; height: number }) => {
            const viewport = viewportRef.current;
            if (!viewport) return;
            clearEdge();
            const next = clampZoom(
                Math.min(
                    1.2,
                    (viewport.clientWidth - 56) / rect.width,
                    (viewport.clientHeight - 120) / rect.height,
                ),
            );
            camera.current = {
                x: viewport.clientWidth / 2 - (rect.x + rect.width / 2) * next,
                y: viewport.clientHeight / 2 - (rect.y + rect.height / 2) * next,
                zoom: next,
            };
            setZoom(next);
            paint(true);
        },
        [paint, clearEdge],
    );
    const fit = useCallback(() => {
        const WORLD = activeSurface.current.bounds;
        const viewport = viewportRef.current;
        if (!viewport) return;
        clearEdge();
        const content = feedContent?.current;
        if (content) {
            const width = viewport.clientWidth;
            const zoom = CANVAS_RULES.plazaZoom;
            // Reserve header space only for the initial composition, never as a clip.
            const { header = 0, top = content.offsetTop } = activeSurface.current.spread ?? {};
            const lead = content.querySelector<HTMLElement>("[data-camera-focus]");
            const gap = lead ? (width < 700 ? 40 : 64) : width < 700 ? 18 : 30;
            const center = lead
                ? (WORLD.width - content.offsetWidth) / 2 + lead.offsetLeft + lead.offsetWidth / 2
                : WORLD.width / 2;
            camera.current = {
                x: width / 2 - center * zoom,
                y: header + gap - (top + (lead?.offsetTop ?? 0)) * zoom,
                zoom,
            };
            setZoom(zoom);
            paint(true);
            return;
        }
        const next = clampZoom(
            Math.min(
                1,
                (viewport.clientWidth - 80) / WORLD.width,
                (viewport.clientHeight - 60) / WORLD.height,
            ),
        );
        camera.current = {
            x: (viewport.clientWidth - WORLD.width * next) / 2,
            y: (viewport.clientHeight - WORLD.height * next) / 2,
            zoom: next,
        };
        setZoom(next);
        paint(true);
    }, [paint, clearEdge, feedContent]);
    // A resize can reach the camera before the measured world is committed.
    // Reframe once the final bounds are available.
    useLayoutEffect(() => {
        const resized =
            activeSurface.current.bounds.width !== surface.bounds.width ||
            activeSurface.current.spread?.header !== surface.spread?.header ||
            activeSurface.current.spread?.top !== surface.spread?.top;
        activeSurface.current = surface;
        if (resized && feedContent?.current) fit();
        else paint();
    }, [surface, paint, feedContent, fit]);
    const zoomAt = useCallback(
        (factor: number, point?: Point) => {
            const viewport = viewportRef.current;
            if (!viewport) return;
            clearEdge();
            const origin = point ?? { x: viewport.clientWidth / 2, y: viewport.clientHeight / 2 };
            const previous = camera.current;
            const next = clampZoom(previous.zoom * factor);
            camera.current = zoomFrom(activeSurface.current, previous, next, origin);
            setZoom(next);
            paint(true);
        },
        [paint, clearEdge],
    );
    const move = useCallback(
        (x: number, y: number) => {
            applyPan(
                {
                    ...camera.current,
                    x: camera.current.x + x,
                    y: camera.current.y + y,
                },
                true,
            );
            if (edgeTimer.current !== undefined) clearTimeout(edgeTimer.current);
            edgeTimer.current = window.setTimeout(releaseEdge, CANVAS_RULES.edgeReleaseDelay);
        },
        [applyPan, releaseEdge],
    );
    useLayoutEffect(() => {
        const viewport = viewportRef.current;
        if (!viewport) return;
        // A focused control can scroll the clipped viewport independently of the camera.
        viewport.scrollLeft = 0;
        viewport.scrollTop = 0;
        const saved = positions?.get(key);
        const resize = () => {
            if (!feedContent) {
                const filters =
                    viewport.parentElement?.querySelector<HTMLElement>(".community-filters");
                headerBounds.current = {
                    top:
                        worldRef.current?.querySelector<HTMLElement>(".community-canvas__content")
                            ?.offsetTop ?? 0,
                    header: filters
                        ? filters.offsetTop + filters.offsetHeight
                        : parseFloat(
                              getComputedStyle(viewport).getPropertyValue("--community-nav-height"),
                          ) || 0,
                };
            }
            if (
                saved &&
                saved.width === viewport.clientWidth &&
                saved.height === viewport.clientHeight
            ) {
                camera.current = { ...saved.camera };
                setZoom(saved.camera.zoom);
                paint();
                return;
            }
            if (feedContent?.current) {
                fit();
                return;
            }
            viewport.clientWidth < 700 && initialFocus
                ? focus(initialFocus)
                : initialOverview
                  ? focus(initialOverview)
                  : fit();
        };
        const observer = new ResizeObserver(resize);
        observer.observe(viewport);
        let nativePinch = false;
        const wheel = (event: WheelEvent) => {
            event.preventDefault();
            if (nativePinch) return;
            const multiplier =
                event.deltaMode === 1 ? 16 : event.deltaMode === 2 ? viewport.clientHeight : 1;
            // Trackpad pinch is delivered as Ctrl+wheel in Chromium/Firefox.
            if (event.altKey || event.ctrlKey || event.metaKey) {
                const bounds = viewport.getBoundingClientRect();
                zoomAt(Math.exp(-event.deltaY * multiplier * 0.006), {
                    x: event.clientX - bounds.left,
                    y: event.clientY - bounds.top,
                });
            } else move(-event.deltaX * multiplier, -event.deltaY * multiplier);
        };
        let gestureScale = 1;
        const nativeGesture = (event: Event) => {
            event.preventDefault();
            const gestureEvent = event as Event & {
                scale: number;
                clientX: number;
                clientY: number;
            };
            if (event.type === "gesturestart") {
                nativePinch = true;
                gestureScale = 1;
                return;
            }
            if (event.type === "gestureend") {
                nativePinch = false;
                return;
            }
            if (!Number.isFinite(gestureEvent.scale) || gestureEvent.scale <= 0) return;
            const rect = viewport.getBoundingClientRect();
            zoomAt(gestureEvent.scale / gestureScale, {
                x: gestureEvent.clientX - rect.left,
                y: gestureEvent.clientY - rect.top,
            });
            gestureScale = gestureEvent.scale;
        };
        viewport.addEventListener("gesturestart", nativeGesture, { passive: false });
        viewport.addEventListener("gesturechange", nativeGesture, { passive: false });
        viewport.addEventListener("gestureend", nativeGesture, { passive: false });
        viewport.addEventListener("wheel", wheel, { passive: false });
        resize();
        return () => {
            if (positions && rendered.current) {
                if (positions.size >= 32) positions.delete(positions.keys().next().value!);
                positions.set(key, {
                    camera: { ...rendered.current },
                    width: viewport.clientWidth,
                    height: viewport.clientHeight,
                });
            }
            observer.disconnect();
            viewport.removeEventListener("wheel", wheel);
            viewport.removeEventListener("gesturestart", nativeGesture);
            viewport.removeEventListener("gesturechange", nativeGesture);
            viewport.removeEventListener("gestureend", nativeGesture);
            if (frame.current !== null) cancelAnimationFrame(frame.current);
            frame.current = null;
            pointers.current.clear();
            if (edgeTimer.current !== undefined) clearTimeout(edgeTimer.current);
        };
    }, [
        fit,
        focus,
        move,
        zoomAt,
        initialFocus,
        initialOverview,
        positions,
        key,
        paint,
        feedContent,
    ]);
    const beginGesture = () => {
        gesture.current = { camera: { ...camera.current }, points: [...pointers.current.values()] };
    };
    const selectionStart = useRef<Point | null>(null);
    const onPointerDown = (event: PointerEvent<HTMLDivElement>) => {
        if (event.button !== 0) return;
        selectionStart.current = null;
        if (event.pointerType !== "touch" && !panEnabled) {
            suppressClick.current = false;
            selectionStart.current = { x: event.clientX, y: event.clientY };
            return;
        }
        if (!pointers.current.size) suppressClick.current = false;
        if (rendered.current) camera.current = { ...rendered.current };
        animate.current = false;
        pointers.current.set(event.pointerId, { x: event.clientX, y: event.clientY });
        beginGesture();
        if (event.pointerType !== "touch") {
            event.preventDefault();
            event.currentTarget.setPointerCapture(event.pointerId);
            event.currentTarget.focus({ preventScroll: true });
            setDragging(true);
        }
    };
    const onPointerMove = (event: PointerEvent<HTMLDivElement>) => {
        if (!pointers.current.has(event.pointerId) || !gesture.current) return;
        pointers.current.set(event.pointerId, { x: event.clientX, y: event.clientY });
        const current = [...pointers.current.values()];
        const start = gesture.current;
        if (event.pointerType === "touch") {
            if (current.length === 1 && distance(current[0], start.points[0]) < 5) return;
            suppressClick.current = true;
            event.currentTarget.setPointerCapture(event.pointerId);
            setDragging(true);
        }
        if (current.length >= 2 && start.points.length >= 2) {
            const viewport = viewportRef.current!;
            const bounds = viewport.getBoundingClientRect();
            const origin = {
                x: (start.points[0].x + start.points[1].x) / 2 - bounds.left,
                y: (start.points[0].y + start.points[1].y) / 2 - bounds.top,
            };
            const next = clampZoom(
                (start.camera.zoom * distance(current[0], current[1])) /
                    Math.max(1, distance(start.points[0], start.points[1])),
            );
            const midpoint = {
                x: (current[0].x + current[1].x) / 2 - bounds.left,
                y: (current[0].y + current[1].y) / 2 - bounds.top,
            };
            camera.current = zoomFrom(activeSurface.current, start.camera, next, origin, midpoint);
        } else
            camera.current = {
                ...start.camera,
                x: start.camera.x + current[0].x - start.points[0].x,
                y: start.camera.y + current[0].y - start.points[0].y,
            };
        applyPan(camera.current);
    };
    const onClickCapture = (event: MouseEvent<HTMLDivElement>) => {
        const start = selectionStart.current;
        selectionStart.current = null;
        const dragged = start && distance(start, { x: event.clientX, y: event.clientY }) > 5;
        if (event.detail !== 0 && (suppressClick.current || dragged)) {
            suppressClick.current = false;
            event.preventDefault();
            event.stopPropagation();
        }
    };
    const onPointerUp = (event: PointerEvent<HTMLDivElement>) => {
        pointers.current.delete(event.pointerId);
        if (event.currentTarget.hasPointerCapture(event.pointerId))
            event.currentTarget.releasePointerCapture(event.pointerId);
        if (pointers.current.size) beginGesture();
        else {
            gesture.current = null;
            setDragging(false);
            setZoom(camera.current.zoom);
            releaseEdge();
        }
    };
    const onKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
        if (
            event.target !== event.currentTarget ||
            event.ctrlKey ||
            event.metaKey ||
            event.altKey ||
            event.nativeEvent.isComposing
        )
            return;
        const steps: Record<string, [number, number]> = {
            ArrowLeft: [CANVAS_RULES.panStep, 0],
            ArrowRight: [-CANVAS_RULES.panStep, 0],
            ArrowUp: [0, CANVAS_RULES.panStep],
            ArrowDown: [0, -CANVAS_RULES.panStep],
        };
        if (steps[event.key]) {
            event.preventDefault();
            move(...steps[event.key]);
        }
    };
    const mapDragging = useRef(false);
    const navigateMap = (element: HTMLButtonElement, clientX: number, clientY: number) => {
        const WORLD = activeSurface.current.bounds;
        const rect = element.getBoundingClientRect();
        const viewport = viewportRef.current;
        if (!viewport) return;
        clearEdge();
        const x = Math.max(0, Math.min(1, (clientX - rect.left) / rect.width));
        const y = Math.max(0, Math.min(1, (clientY - rect.top) / rect.height));
        camera.current = {
            ...camera.current,
            x: viewport.clientWidth / 2 - x * WORLD.width * camera.current.zoom,
            y: viewport.clientHeight / 2 - y * WORLD.height * camera.current.zoom,
        };
        paint();
    };
    const onMapClick = (event: MouseEvent<HTMLButtonElement>) => {
        const r = event.currentTarget.getBoundingClientRect();
        navigateMap(
            event.currentTarget,
            event.detail === 0 ? r.left + r.width / 2 : event.clientX,
            event.detail === 0 ? r.top + r.height / 2 : event.clientY,
        );
    };
    const onMapPointerDown = (event: PointerEvent<HTMLButtonElement>) => {
        if (event.button !== 0) return;
        mapDragging.current = true;
        event.currentTarget.setPointerCapture(event.pointerId);
        navigateMap(event.currentTarget, event.clientX, event.clientY);
    };
    const onMapPointerMove = (event: PointerEvent<HTMLButtonElement>) => {
        if (mapDragging.current) navigateMap(event.currentTarget, event.clientX, event.clientY);
    };
    const onMapPointerUp = (event: PointerEvent<HTMLButtonElement>) => {
        mapDragging.current = false;
        if (event.currentTarget.hasPointerCapture(event.pointerId))
            event.currentTarget.releasePointerCapture(event.pointerId);
    };
    return {
        viewportRef,
        worldRef,
        mapWindowRef,
        zoom,
        dragging,
        fit,
        focus,
        zoomAt,
        onMapClick,
        onMapPointerDown,
        onMapPointerMove,
        onMapPointerUp,
        onClickCapture,
        onPointerDown,
        onPointerMove,
        onPointerUp,
        onKeyDown,
    };
}
