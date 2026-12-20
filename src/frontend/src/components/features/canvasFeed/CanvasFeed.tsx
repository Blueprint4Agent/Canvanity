import { createContext, useContext, useState } from "react";
import { ArrowUpRight, Lock } from "lucide-react";
import { useTranslation } from "react-i18next";
import type { CanvasFeed, FeedItem } from "../../../hooks/api/canvasFeed/useCanvasFeedApi";
import { publicPath } from "../../../utils/basePath";
import { formatDateYYYYMMDD } from "../../../utils/date";
import { Button, ButtonLink, InlineMessage, Modal, Spinner } from "../../ui";

export const StaticFeed = createContext(false);

const artwork = {
    boards: ["plaza/seochon", "plaza/coast", "type", "plaza/reading"],
    canvases: ["explore/ideas", "explore/agent", "explore/daily", "explore/learn"],
    interests: ["plaza/seochon", "plaza/coast", "type", "plaza/reading"],
};

export function PlazaArt({ art }: { art: string }) {
    return (
        <span className="plaza-art" aria-hidden="true">
            {art === "type" ? (
                <span>글</span>
            ) : (
                <img src={publicPath(`images/${art}.webp`)} alt="" />
            )}
        </span>
    );
}

type StoryProps = {
    section: keyof typeof artwork;
    index: number;
    heading: string;
    caption?: string | null;
};

export function PlazaStory({ section, index, heading, caption }: StoryProps) {
    const example = useContext(StaticFeed);
    const lead = index === 0;
    const art = artwork[section][index];
    return (
        <>
            <PlazaArt art={art} />
            <span className="plaza-title" data-long={heading.length > 7}>
                {!lead && <i aria-hidden="true">{String(index + 1).padStart(2, "0")}</i>}
                <strong dir="auto">{heading}</strong>
                {(!example || section === "interests") && <ArrowUpRight aria-hidden="true" />}
            </span>
            {lead && caption && (
                <span className="plaza-caption" dir="auto">
                    {caption}
                </span>
            )}
        </>
    );
}

function CanvasCard({ item, index }: { item: FeedItem; index?: number }) {
    const { t } = useTranslation();
    const [open, setOpen] = useState(false);
    const { board, shelf, canvas, published_at } = item;
    const boardPath = `/b/${board.slug}`;
    const example = useContext(StaticFeed);
    const body =
        index !== undefined ? (
            <PlazaStory
                section="canvases"
                heading={canvas.title}
                caption={board.name}
                index={index}
            />
        ) : (
            <>
                <span className="feed-card__meta">
                    {canvas.visibility === "members" && (
                        <Lock size={15} aria-label={t("feed.members")} />
                    )}
                    <span>
                        {board.name} · {shelf.name}
                    </span>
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
                className="feed-card"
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

export function PlazaResults({ feed }: { feed: CanvasFeed }) {
    if (!feed.data) return <FeedStatus feed={feed} />;
    if (!feed.data.items.length) return <CanvasCards items={[]} />;
    return (
        <div className="plaza-spread">
            {feed.data.items.slice(0, 4).map((item, index) => (
                <CanvasCard key={item.canvas.id} item={item} index={index} />
            ))}
        </div>
    );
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
