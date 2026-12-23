import { Search, X } from "lucide-react";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { useLocation, useSearchParams } from "react-router-dom";
import { FeedResults } from "../../components/features/canvasFeed/CanvasFeed";
import { CommunityCanvas } from "../../components/features/explore/CommunityCanvas";
import { Button, InlineMessage, InputField, Spinner } from "../../components/ui";
import { useCanvasFeedApi, useTagSearch } from "../../hooks/api/canvasFeed/useCanvasFeedApi";
import { useInterestCatalog } from "../../hooks/api/interests/useInterestCatalog";
import { interestLabel } from "../../utils/profileInterests";

export function HomePage() {
    const { t, i18n } = useTranslation();
    const language = i18n.resolvedLanguage ?? "ko";
    const [params, setParams] = useSearchParams();
    const { state } = useLocation();
    const interest = params.get("interest_id") || undefined;
    const tag = params.get("tag_id") || undefined;
    const feed = useCanvasFeedApi({ kind: "plaza" }, interest, tag);
    const catalog = useInterestCatalog();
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
    const tagName =
        state?.tagName ??
        feed.data?.items[0]?.canvas.tags.find((item) => item.id === tag)?.name ??
        t("feed.tag");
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
            label={t("explore.canvasLabel")}
            onSearch={() => setOpen(true)}
            contentVersion={JSON.stringify([
                "plaza",
                language,
                interest && label(interest),
                tag,
                tagName,
                feed.data,
                feed.error,
                feed.loading,
                feed.available,
                !!feed.previous,
            ])}
            overlay={
                open && (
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
                                            <InlineMessage>{t("feed.unavailable")}</InlineMessage>
                                            <Button onClick={tags.reload}>
                                                {t("boards.retry")}
                                            </Button>
                                        </>
                                    ) : tags.data?.length ? (
                                        tags.data.map((item) => (
                                            <Button
                                                key={item.id}
                                                appearance="canvas"
                                                onClick={() => apply("tag_id", item.id, item.name)}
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
                )
            }
        >
            <div className="plaza-feed">
                <header className="community-heading">
                    <h1 id="home-project-title">Plaza</h1>
                    <p className="explore-intro__tagline">{t("explore.tagline")}</p>
                    <div className="feed-links">
                        <Button
                            appearance="pill-secondary"
                            aria-expanded={open}
                            onClick={() => (open ? close() : setOpen(true))}
                        >
                            <Search size={17} />
                            {t("feed.filter")}
                        </Button>
                        {interest && (
                            <Button
                                appearance="canvas"
                                onClick={() => apply("interest_id")}
                                aria-label={t("feed.remove", { value: label(interest) })}
                            >
                                {label(interest)}
                                <X size={16} />
                            </Button>
                        )}
                        {tag && (
                            <Button
                                appearance="canvas"
                                onClick={() => apply("tag_id")}
                                aria-label={t("feed.remove", { value: tagName })}
                            >
                                #{tagName}
                                <X size={16} />
                            </Button>
                        )}
                    </div>
                </header>
                <FeedResults feed={feed} />
            </div>
        </CommunityCanvas>
    );
}
