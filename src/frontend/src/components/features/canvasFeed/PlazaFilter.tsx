import { Hash, Heart, LayoutGrid, PanelsTopLeft, Palette, X } from "lucide-react";
import { useEffect, useLayoutEffect, useId, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { useSearchParams } from "react-router-dom";
import { Button, Tooltip } from "../../ui";
import { interestLabel } from "../../../utils/profileInterests";
import { useToast } from "../../../hooks/useToast";
import { PLAZA_FILTER_LIMIT } from "../../../utils/plazaFilters";
import type { useInterestCatalog } from "../../../hooks/api/interests/useInterestCatalog";
import type { useTagSearch, FeedTag } from "../../../hooks/api/canvasFeed/useCanvasFeedApi";

const categories = [
    { kind: "all", Icon: LayoutGrid },
    { kind: "board", Icon: PanelsTopLeft },
    { kind: "canvas", Icon: Palette },
] as const;
const facets = [
    { key: "interest_id", label: "plaza.interests", Icon: Heart },
    { key: "tag_id", label: "feed.tag", Icon: Hash },
] as const;
export type Facet = (typeof facets)[number]["key"];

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

export function PlazaFilter({
    params,
    knownTags,
    catalog,
    tags,
    facet,
    setFacet,
}: {
    catalog: ReturnType<typeof useInterestCatalog>;
    tags: ReturnType<typeof useTagSearch>;
    facet: Facet | null;
    setFacet: (value: Facet | null) => void;
    params: URLSearchParams;
    knownTags: FeedTag[];
}) {
    const { t, i18n } = useTranslation();
    const [, setParams] = useSearchParams();
    const root = useRef<HTMLDivElement>(null);
    const panel = useId();
    const interests = catalog.items;
    const source = facet === "tag_id" ? tags : catalog;
    const category = params.get("kind") ?? "all";
    const toast = useToast();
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
            else if (params.getAll(key).length >= PLAZA_FILTER_LIMIT) {
                toast(
                    t(key === "interest_id" ? "plaza.interestLimit" : "plaza.tagLimit", {
                        limit: PLAZA_FILTER_LIMIT,
                    }),
                );
                return;
            } else next.append(key, value);
        }
        const tagNames = Object.fromEntries(
            options.tag_id
                .filter((tag) => next.getAll("tag_id").includes(tag.id))
                .map((tag) => [tag.id, tag.label.slice(1)]),
        );
        setParams(next, { state: { tagNames } });
        if (key === "kind") close();
    };
    const options = {
        tag_id: [
            ...new Map(
                [...(tags.data ?? []), ...knownTags].map((tag) => [tag.id, tag.name]),
            ).entries(),
        ].map(([id, name]) => ({ id, label: "#" + name })),
        interest_id: interests.map(({ id }) => ({
            id,
            label: interestLabel(id, interests, i18n.resolvedLanguage ?? "ko"),
        })),
    };
    for (const { key, label } of facets) {
        for (const id of params.getAll(key)) {
            if (!options[key].some((option) => option.id === id))
                options[key].push({ id, label: t(label) });
        }
    }
    return (
        <div className="plaza-filter" ref={root} role="group" aria-label={t("plaza.filter")}>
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
                    {source.loading ? (
                        <span role="status">{t("feed.loading")}</span>
                    ) : source.error ? (
                        <Button onClick={source.reload}>{t("boards.retry")}</Button>
                    ) : !options[facet].length ? (
                        <span>{t(facet === "tag_id" ? "feed.noTags" : "explore.noResults")}</span>
                    ) : null}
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
