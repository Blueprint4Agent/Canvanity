import { ArrowLeft, ArrowRight, X } from "lucide-react";
import { type ReactNode, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { useLocation, useSearchParams } from "react-router-dom";
import { PlazaResults, PlazaStory } from "../../components/features/canvasFeed/CanvasFeed";
import { CommunityCanvas } from "../../components/features/explore/CommunityCanvas";
import { Button, ButtonLink, InlineMessage, InputField, Spinner } from "../../components/ui";
import { useBoards } from "../../hooks/api/boards/useBoards";
import { useCanvasFeedApi, useTagSearch } from "../../hooks/api/canvasFeed/useCanvasFeedApi";
import { useInterestCatalog } from "../../hooks/api/interests/useInterestCatalog";
import { interestLabel } from "../../utils/profileInterests";

const sections = ["boards", "canvases", "interests"] as const;
type Section = (typeof sections)[number];

export function HomePage({
    magazine,
}: {
    magazine?: { content: ReactNode; version: string; filter: ReactNode };
}) {
    const { t, i18n } = useTranslation();
    const language = i18n.resolvedLanguage ?? "ko";
    const [params, setParams] = useSearchParams();
    const { state } = useLocation();
    const interest = params.get("interest_id") || undefined;
    const tag = params.get("tag_id") || undefined;
    const boards = useBoards("", false, undefined);
    const view = magazine ? null : params.get("view");
    const section: Section =
        interest || tag
            ? "canvases"
            : (sections.find((name) => name === view) ??
              (boards.data?.items.length === 0 ? "canvases" : "boards"));
    const index = sections.indexOf(section);
    const select = (name: Section) => {
        const next = new URLSearchParams(params);
        next.set("view", name);
        next.delete("interest_id");
        next.delete("tag_id");
        next.delete("search");
        setParams(next);
        setOpen(false);
    };
    const feed = useCanvasFeedApi(
        magazine || section === "interests" ? null : { kind: "plaza" },
        interest,
        tag,
    );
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
        if (magazine) next.set("kind", "canvas");
        else next.set("view", "canvases");
        if (id) next.set(key, id);
        else next.delete(key);
        setParams(next, { state: { tagName: key === "tag_id" ? name : state?.tagName } });
        setOpen(false);
        setInput("");
        setSubmitted(null);
    };
    const directory = section === "boards" ? boards : catalog;
    const entries = section === "boards" ? boards.data?.items : catalog.items;
    const renderDirectory = () => {
        if (directory.loading) return <Spinner label={t("feed.loading")} />;
        if (section === "boards" && !boards.available)
            return <InlineMessage>{t("boards.offline")}</InlineMessage>;
        if (directory.error)
            return (
                <div className="board-feedback">
                    <InlineMessage tone="error">{t("feed.unavailable")}</InlineMessage>
                    <Button onClick={directory.reload}>{t("boards.retry")}</Button>
                </div>
            );
        if (!entries?.length)
            return (
                <div className="board-empty">
                    <h3>{t(section === "boards" ? "boards.noResults" : "explore.noResults")}</h3>
                </div>
            );
        return (
            <div className="plaza-spread">
                {entries.slice(0, 4).map((item, i) => {
                    if (!("slug" in item))
                        return (
                            <Button
                                key={item.id}
                                appearance="canvas-card"
                                className="feed-card"
                                onClick={() => apply("interest_id", item.id)}
                            >
                                <PlazaStory
                                    section="interests"
                                    heading={label(item.id)}
                                    index={i}
                                />
                            </Button>
                        );
                    const latest = feed.data?.items.find((post) => post.board.id === item.id);
                    const story = (
                        <PlazaStory
                            section="boards"
                            heading={item.name}
                            caption={latest?.canvas.title || item.description}
                            index={i}
                        />
                    );
                    return (
                        <ButtonLink
                            key={item.id}
                            appearance="canvas-card"
                            className="feed-card"
                            to={`/b/${item.slug}`}
                        >
                            {story}
                        </ButtonLink>
                    );
                })}
            </div>
        );
    };
    return (
        <CommunityCanvas
            expandable
            label={t("explore.canvasLabel")}
            onSearch={() => setOpen(true)}
            contentVersion={JSON.stringify([
                "plaza",
                magazine?.version,
                language,
                interest && label(interest),
                tag,
                tagName,
                section,
                section !== "canvases" && [
                    entries?.slice(0, 4),
                    directory.error,
                    directory.loading,
                ],
                feed.data?.items.slice(0, 4),
                feed.error,
                feed.loading,
                feed.available,
            ])}
            overlay={
                <>
                    <header className="plaza-heading">
                        <div className="plaza-heading__label">
                            <h1 id="home-project-title">Plaza</h1>
                            {!magazine && (
                                <>
                                    <span aria-hidden="true">/</span>
                                    <b aria-hidden="true">0{index + 1}</b>
                                    <span aria-live="polite">{t(`plaza.${section}`)}</span>
                                </>
                            )}
                        </div>
                        {magazine ? (
                            magazine.filter
                        ) : (
                            <div className="feed-links">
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
                        )}
                    </header>
                    {!magazine && (
                        <nav className="plaza-switch" aria-label={t("plaza.navigation")}>
                            <Button
                                appearance="canvas"
                                iconOnly
                                aria-label={t("plaza.previous")}
                                onClick={() =>
                                    select(
                                        sections[(index + sections.length - 1) % sections.length],
                                    )
                                }
                            >
                                <ArrowLeft size={22} strokeWidth={1.6} />
                            </Button>
                            {sections.map((name) => (
                                <Button
                                    appearance="canvas"
                                    iconOnly
                                    className="plaza-dot"
                                    key={name}
                                    aria-label={t(`plaza.${name}`)}
                                    title={t(`plaza.${name}`)}
                                    aria-current={section === name ? "page" : undefined}
                                    onClick={() => select(name)}
                                >
                                    <span aria-hidden="true" />
                                </Button>
                            ))}
                            <Button
                                appearance="canvas"
                                iconOnly
                                aria-label={t("plaza.next")}
                                onClick={() => select(sections[(index + 1) % sections.length])}
                            >
                                <ArrowRight size={22} strokeWidth={1.6} />
                            </Button>
                        </nav>
                    )}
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
            <div className="plaza-feed" key={section} data-turn={view === section}>
                {magazine ? (
                    magazine.content
                ) : section === "canvases" ? (
                    <PlazaResults feed={feed} />
                ) : (
                    renderDirectory()
                )}
            </div>
        </CommunityCanvas>
    );
}
