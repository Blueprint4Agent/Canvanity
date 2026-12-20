import { Hash, Heart, LayoutGrid, PanelsTopLeft, Palette, X } from "lucide-react";
import { useEffect, useLayoutEffect, useId, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { useSearchParams } from "react-router-dom";
import { Button, Tooltip } from "../components/ui";
import { interestLabel } from "../utils/profileInterests";
import { interests, previewTags } from "./examples";

const categories = [
    { kind: "all", Icon: LayoutGrid },
    { kind: "board", Icon: PanelsTopLeft },
    { kind: "canvas", Icon: Palette },
] as const;
const facets = [
    { key: "interest_id", label: "plaza.interests", Icon: Heart },
    { key: "tag_id", label: "feed.tag", Icon: Hash },
] as const;
type Facet = (typeof facets)[number]["key"];

function FilterChip({ value, remove }: { value?: string; remove: () => void }) {
    const { t } = useTranslation();
    const slot = useRef<HTMLSpanElement>(null);
    const [lastValue, setLastValue] = useState(value);
    const label = value || lastValue;
    useLayoutEffect(() => {
        if (value) setLastValue(value);
        const node = slot.current;
        if (!node) return;
        const chip = node.firstElementChild;
        if (!value || !chip) {
            node.style.width = "0px";
            return;
        }
        const measure = () => {
            node.style.width = chip.getBoundingClientRect().width + "px";
        };
        measure();
        const reveal = () => node.scrollIntoView({ block: "nearest", inline: "nearest" });
        if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) reveal();
        const observer = new ResizeObserver(measure);
        observer.observe(chip);
        const onTransitionEnd = (event: TransitionEvent) => {
            if (event.propertyName === "width") reveal();
        };
        node.addEventListener("transitionend", onTransitionEnd);
        return () => {
            observer.disconnect();
            node.removeEventListener("transitionend", onTransitionEnd);
        };
    }, [value]);
    return (
        <span ref={slot} className="plaza-filter__slot" aria-hidden={!value} data-visible={!!value}>
            {label && (
                <span className="plaza-filter__chip">
                    <span title={label}>{label}</span>
                    <Button
                        appearance="canvas"
                        iconOnly
                        disabled={!value}
                        aria-label={t("feed.remove", { value: label })}
                        onClick={remove}
                    >
                        <X size={13} />
                    </Button>
                </span>
            )}
        </span>
    );
}

export function PreviewFilter() {
    const { t, i18n } = useTranslation();
    const [params, setParams] = useSearchParams();
    const [facet, setFacet] = useState<Facet | null>(null);
    const root = useRef<HTMLDivElement>(null);
    const panel = useId();
    const category = params.get("kind") ?? "all";
    const stacked = params.getAll("interest_id").length + params.getAll("tag_id").length >= 3;
    const close = () => setFacet(null);
    useEffect(() => {
        if (!facet) return;
        const outside = (e: PointerEvent) => {
            if (!root.current?.contains(e.target as Node)) close();
        };
        const escape = (e: KeyboardEvent) => {
            if (e.key !== "Escape") return;
            e.preventDefault();
            close();
            root.current
                ?.querySelector<HTMLButtonElement>('button[aria-expanded="true"]')
                ?.focus({ preventScroll: true });
        };
        document.addEventListener("pointerdown", outside);
        document.addEventListener("keydown", escape);
        return () => {
            document.removeEventListener("pointerdown", outside);
            document.removeEventListener("keydown", escape);
        };
    }, [facet]);
    const apply = (key: Facet | "kind", value: string) => {
        const next = new URLSearchParams(params);
        next.delete("search");
        if (key === "kind" && value === "all") {
            next.delete("kind");
            next.delete("interest_id");
            next.delete("tag_id");
        } else {
            if (key === "kind" && value === "board") next.delete("tag_id");
            if (key === "tag_id" && category === "board") next.set("kind", "canvas");
            if (key === "kind") next.set(key, value);
            else if (params.getAll(key).includes(value)) next.delete(key, value);
            else next.append(key, value);
        }
        setParams(next);
        if (key === "kind") close();
    };
    const options = {
        tag_id: previewTags.map(({ id, name }) => ({ id, label: "#" + name })),
        interest_id: interests.map(({ id }) => ({
            id,
            label: interestLabel(id, interests, i18n.resolvedLanguage ?? "ko"),
        })),
    };
    return (
        <div
            className="plaza-filter"
            data-stacked={stacked}
            ref={root}
            role="group"
            aria-label={t("plaza.filter")}
        >
            {categories.map(({ kind, Icon }) => (
                <Tooltip key={kind} content={t("plaza." + kind)} side="bottom">
                    <Button
                        appearance="canvas"
                        iconOnly
                        aria-label={t("plaza." + kind)}
                        aria-pressed={category === kind}
                        onClick={() => apply("kind", kind)}
                    >
                        <Icon size={17} />
                    </Button>
                </Tooltip>
            ))}
            <span className="plaza-filter__divider" aria-hidden="true" />
            <div className="plaza-filter__topics">
                {facets.map(({ key, label, Icon }) => {
                    const selected = params.getAll(key);
                    return (
                        <div className="plaza-filter__topic" key={key}>
                            <Tooltip content={t(label)} side="bottom" disabled={facet !== null}>
                                <Button
                                    appearance="canvas"
                                    iconOnly
                                    aria-label={t(label)}
                                    aria-expanded={facet === key}
                                    aria-controls={facet === key ? panel : undefined}
                                    data-active={!!selected.length}
                                    onClick={() => setFacet(facet === key ? null : key)}
                                >
                                    <Icon size={17} />
                                </Button>
                            </Tooltip>
                            <div className="plaza-filter__chips">
                                {options[key].map(({ id, label }) => (
                                    <FilterChip
                                        key={id}
                                        value={selected.includes(id) ? label : undefined}
                                        remove={() => apply(key, id)}
                                    />
                                ))}
                            </div>
                        </div>
                    );
                })}
            </div>
            {facet && (
                <div className="plaza-filter__choices" id={panel}>
                    {options[facet].map(({ id, label }) => (
                        <Button
                            key={id}
                            appearance="canvas"
                            aria-pressed={params.getAll(facet).includes(id)}
                            onClick={() => apply(facet, id)}
                        >
                            {label}
                        </Button>
                    ))}
                </div>
            )}
        </div>
    );
}
