import { X } from "../../design/icons";
import { useMemo, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { useLocation, useSearchParams } from "react-router-dom";
import { PlazaFilter, type Facet } from "../../components/features/canvasFeed/PlazaFilter";
import {
    PlazaMagazine,
    type PlazaGroups,
    type PlazaSection,
} from "../../components/features/canvasFeed/PlazaMagazine";
import { plazaFilters } from "../../utils/plazaFilters";
import { CommunityCanvas } from "../../components/features/explore/CommunityCanvas";
import { Button, InlineMessage, InputField, Spinner } from "../../components/ui";
import type { PlazaSpread } from "../../utils/plazaSpread";
import { usePlazaFeed } from "../../hooks/api/canvasFeed/usePlazaFeed";
import { useTagSearch } from "../../hooks/api/canvasFeed/useCanvasFeedApi";
import { useInterestCatalog } from "../../hooks/api/interests/useInterestCatalog";
import { interestLabel } from "../../utils/profileInterests";

export function HomePage({ preview }: { preview?: PlazaSpread & { groups?: PlazaGroups } }) {
    const { t, i18n } = useTranslation();
    const language = i18n.resolvedLanguage ?? "ko";
    const [search, setParams] = useSearchParams();
    const params = useMemo(() => plazaFilters(search), [search]);
    const { state } = useLocation();
    const feed = usePlazaFeed(params, !preview);
    const spread = preview ?? feed.data;
    const [destination, setDestination] = useState<{ name: PlazaSection } | null>(null);
    const active = preview?.groups ? (destination?.name ?? "recommended") : undefined;
    const goToSection = (name: PlazaSection) => {
        if (!preview?.groups) {
            const next = new URLSearchParams(params);
            next.delete("interest_id");
            next.delete("tag_id");
            next.delete("search");
            setParams(next);
        }
        setDestination({ name });
    };
    const knownTags = [...(spread?.stories ?? []), ...(spread?.more ?? [])].flatMap(
        (story) => story.item?.canvas.tags ?? [],
    );
    for (const id of params.getAll("tag_id")) {
        const name = state?.tagNames?.[id] ?? state?.tagName;
        if (typeof name === "string" && !knownTags.some((tag) => tag.id === id))
            knownTags.push({ id, name });
    }
    const catalog = useInterestCatalog();
    const [facet, setFacet] = useState<Facet | null>(null);
    const filterTags = useTagSearch(facet === "tag_id" || params.has("tag_id") ? "" : null);
    const [open, setOpen] = useState(false);
    const [input, setInput] = useState("");
    const [submitted, setSubmitted] = useState<string | null>(null);
    const tags = useTagSearch(open ? submitted : null);
    const needle = input.trim().toLocaleLowerCase();
    const matches = catalog.items.filter((item) =>
        [item.name_ko, item.name_en, item.id, ...(item.aliases ?? [])].some((name) =>
            name.toLocaleLowerCase().includes(needle),
        ),
    );
    const label = (id: string) => interestLabel(id, catalog.items, language);
    const requested = params.get("search") === "1";
    useEffect(() => {
        if (requested) setOpen(true);
    }, [requested]);
    const close = () => {
        setOpen(false);
        setInput("");
        setSubmitted(null);
        if (requested) {
            const next = new URLSearchParams(params);
            next.delete("search");
            setParams(next, { replace: true, state });
        }
    };
    const apply = (key: "tag_id" | "interest_id", id?: string, name?: string) => {
        const next = new URLSearchParams(params);
        next.delete("search");
        if (id) next.set(key, id);
        else next.delete(key);
        setParams(next, { state: { tagName: key === "tag_id" ? name : state?.tagName } });
        setOpen(false);
        setInput("");
        setSubmitted(null);
    };
    return (
        <CommunityCanvas
            expandable
            focusRequest={preview?.groups ? destination : null}
            onResetFocus={preview?.groups && destination ? () => setDestination(null) : undefined}
            label={t("explore.canvasLabel")}
            onSearch={() => setOpen(true)}
            contentVersion={JSON.stringify([
                "plaza",
                language,
                spread,
                catalog.items,
                feed.loading,
                feed.error,
                feed.available,
            ])}
            overlay={
                <>
                    <header className="plaza-heading community-filters">
                        <h1 className="sr-only" id="home-project-title">
                            Plaza
                        </h1>
                        <PlazaFilter
                            active={active}
                            onSection={preview ? goToSection : undefined}
                            params={params}
                            knownTags={knownTags}
                            catalog={catalog}
                            tags={filterTags}
                            facet={facet}
                            setFacet={setFacet}
                        />
                    </header>
                    {open && (
                        <section
                            className="explore-search"
                            aria-label={t("feed.filter")}
                            onKeyDown={(event) => {
                                if (event.key === "Escape") close();
                            }}
                        >
                            <form
                                onSubmit={(event) => {
                                    event.preventDefault();
                                    if (matches.length === 1 && needle && !catalog.error)
                                        apply("interest_id", matches[0].id);
                                    else setSubmitted(input.trim());
                                }}
                            >
                                <InputField
                                    autoFocus
                                    type="search"
                                    label={t("feed.filter")}
                                    placeholder={t("explore.searchPlaceholder")}
                                    value={input}
                                    maxLength={40}
                                    onValueChange={(value) => {
                                        setInput(value);
                                        setSubmitted(null);
                                    }}
                                />
                                <Button
                                    appearance="pill-secondary"
                                    onClick={() => setSubmitted(input.trim())}
                                >
                                    {t("feed.findTag")}
                                </Button>
                            </form>
                            <h3>{t("feed.interests")}</h3>
                            <div className="explore-search__results">
                                {catalog.loading ? (
                                    <Spinner label={t("feed.loading")} />
                                ) : catalog.error ? (
                                    <Button onClick={catalog.reload}>{t("boards.retry")}</Button>
                                ) : matches.length ? (
                                    matches.map((item) => (
                                        <Button
                                            key={item.id}
                                            appearance="canvas"
                                            onClick={() => apply("interest_id", item.id)}
                                        >
                                            {label(item.id)}
                                        </Button>
                                    ))
                                ) : (
                                    <p>{t("explore.noResults")}</p>
                                )}
                            </div>
                            {submitted !== null && (
                                <>
                                    <h3>{t("feed.tag")}</h3>
                                    <div className="explore-search__results">
                                        {tags.loading ? (
                                            <Spinner label={t("feed.loading")} />
                                        ) : tags.error || !tags.available ? (
                                            <>
                                                <InlineMessage>
                                                    {t("feed.unavailable")}
                                                </InlineMessage>
                                                <Button onClick={tags.reload}>
                                                    {t("boards.retry")}
                                                </Button>
                                            </>
                                        ) : tags.data?.length ? (
                                            tags.data.map((item) => (
                                                <Button
                                                    key={item.id}
                                                    appearance="canvas"
                                                    onClick={() =>
                                                        apply("tag_id", item.id, item.name)
                                                    }
                                                >
                                                    #{item.name}
                                                </Button>
                                            ))
                                        ) : (
                                            <p>{t("feed.noTags")}</p>
                                        )}
                                    </div>
                                </>
                            )}
                            <Button
                                appearance="canvas"
                                iconOnly
                                aria-label={t("explore.closeSearch")}
                                onClick={close}
                            >
                                <X size={16} />
                            </Button>
                        </section>
                    )}
                </>
            }
        >
            <div className="plaza-feed">
                {spread ? (
                    <PlazaMagazine
                        interestLabel={label}
                        {...spread}
                        active={active}
                        filtered={!!preview || params.has("interest_id") || params.has("tag_id")}
                    />
                ) : feed.loading ? (
                    <Spinner label={t("feed.loading")} />
                ) : !feed.available ? (
                    <InlineMessage>{t("boards.offline")}</InlineMessage>
                ) : (
                    <div className="board-feedback">
                        <InlineMessage tone="error">
                            {t(`feed.${feed.error ?? "unavailable"}`)}
                        </InlineMessage>
                        <Button onClick={feed.reload}>{t("boards.retry")}</Button>
                    </div>
                )}
            </div>
        </CommunityCanvas>
    );
}
