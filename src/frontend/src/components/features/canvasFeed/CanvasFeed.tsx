import { createContext, useContext, useState } from "react";
import { ArrowUpRight, Lock } from "../../../design/icons";
import { useTranslation } from "react-i18next";
import type { CanvasFeed, FeedItem } from "../../../hooks/api/canvasFeed/useCanvasFeedApi";
import { formatDateYYYYMMDD } from "../../../utils/date";
import { Button, ButtonLink, InlineMessage, Modal, Spinner } from "../../ui";

export const StaticFeed = createContext<ReadonlyMap<number, string> | null>(null);

export function CanvasAuthor({ id }: { id: number | null }) {
    const authors = useContext(StaticFeed);
    const { t } = useTranslation();
    if (id == null) return null;
    return (
        <span className="canvas-author" title={t("feed.author")}>
            {authors?.get(id) ?? "#" + id}
        </span>
    );
}

export function CanvasCard({ item, plaza = false }: { item: FeedItem; plaza?: boolean }) {
    const { t } = useTranslation();
    const [open, setOpen] = useState(false);
    const { board, shelf, canvas, published_at } = item;
    const boardPath = `/b/${board.slug}`;
    const example = useContext(StaticFeed);
    const body = plaza ? null : (
        <>
            <span className="feed-card__meta">
                {canvas.visibility === "members" && (
                    <Lock size={15} aria-label={t("feed.members")} />
                )}
                <span>
                    {board.name} › {shelf.name}
                </span>
                <CanvasAuthor id={canvas.author_id} />
                <time dateTime={published_at}>{formatDateYYYYMMDD(published_at)}</time>
            </span>
            <strong dir="auto">{canvas.title}</strong>
            {canvas.summary && (
                <span className="feed-card__summary" dir="auto">
                    {canvas.summary}
                </span>
            )}
            {canvas.tags.length > 0 && (
                <span className="feed-card__tags">
                    {canvas.tags.map((tag) => "#" + tag.name).join("  ")}
                </span>
            )}
        </>
    );
    if (example)
        return (
            <article className="feed-card">
                <div className="feed-story">{body}</div>
            </article>
        );
    return (
        <>
            <Button
                appearance="canvas-card"
                className={plaza ? "plaza-open" : "feed-card"}
                aria-label={t("feed.preview", { title: canvas.title })}
                aria-haspopup="dialog"
                onClick={() => setOpen(true)}
            >
                {body}
            </Button>
            {open && (
                <Modal
                    open
                    keyboardDismissible
                    title={canvas.title}
                    className="feed-preview"
                    onClose={() => setOpen(false)}
                >
                    <p className="muted">
                        {t("feed.published")} · {formatDateYYYYMMDD(published_at)}{" "}
                        {canvas.visibility === "members" && t("feed.members")}
                    </p>
                    {canvas.summary && (
                        <p className="feed-preview__summary" dir="auto">
                            {canvas.summary}
                        </p>
                    )}
                    <div className="feed-links">
                        {canvas.tags.map((tag) => (
                            <ButtonLink
                                key={tag.id}
                                appearance="canvas"
                                to={`/home?tag_id=${tag.id}`}
                                state={{ tagName: tag.name }}
                                onClick={() => setOpen(false)}
                            >
                                #{tag.name}
                            </ButtonLink>
                        ))}
                    </div>
                    <div className="feed-links">
                        <ButtonLink
                            appearance="canvas"
                            to={boardPath}
                            onClick={() => setOpen(false)}
                        >
                            {board.name}
                            <ArrowUpRight size={16} />
                        </ButtonLink>
                        <ButtonLink
                            appearance="canvas"
                            to={`${boardPath}/s/${shelf.slug}?shelf_id=${shelf.id}`}
                            onClick={() => setOpen(false)}
                        >
                            {shelf.name}
                            <ArrowUpRight size={16} />
                        </ButtonLink>
                    </div>
                </Modal>
            )}
        </>
    );
}

export function CanvasCards({ items }: { items: FeedItem[] }) {
    const { t } = useTranslation();
    if (!items.length)
        return (
            <div className="board-empty feed-empty">
                <h3>{t("boards.noCanvas")}</h3>
            </div>
        );
    return (
        <div className="feed-cards">
            {items.map((item) => (
                <CanvasCard key={item.canvas.id} item={item} />
            ))}
        </div>
    );
}

function FeedStatus({
    feed,
}: {
    feed: Pick<CanvasFeed, "loading" | "available" | "error" | "retry">;
}) {
    const { t } = useTranslation();
    if (feed.loading) return <Spinner label={t("feed.loading")} />;
    if (!feed.available) return <InlineMessage>{t("boards.offline")}</InlineMessage>;
    if (feed.error)
        return (
            <div className="board-feedback">
                <InlineMessage tone="error">{t(`feed.${feed.error}`)}</InlineMessage>
                <Button onClick={feed.retry}>
                    {t(feed.error === "invalidCursor" ? "feed.first" : "boards.retry")}
                </Button>
            </div>
        );
    return null;
}

export function FeedResults({ feed }: { feed: CanvasFeed }) {
    const { t } = useTranslation();
    if (!feed.data) return <FeedStatus feed={feed} />;
    return (
        <>
            <CanvasCards items={feed.data.items} />
            {(feed.previous || feed.next) && (
                <nav className="board-pagination" aria-label={t("feed.pages")}>
                    <Button
                        appearance="pill-secondary"
                        disabled={!feed.previous}
                        onClick={feed.previous}
                    >
                        {t("boards.previous")}
                    </Button>
                    <Button appearance="pill-secondary" disabled={!feed.next} onClick={feed.next}>
                        {t("boards.next")}
                    </Button>
                </nav>
            )}
        </>
    );
}
