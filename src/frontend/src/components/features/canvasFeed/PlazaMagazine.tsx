import {
    ChevronRight,
    Clock3,
    Flame,
    BoardIcon,
    Pin,
    Eye,
    Heart,
    RecommendIcon,
} from "../../../design/icons";
import { formatDateYYYYMMDD } from "../../../utils/date";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";
import type { PlazaBoard, PlazaSpread, PlazaStory } from "../../../utils/plazaSpread";
import { Artwork, illustrations } from "../board/BoardArtwork";
import { CanvasAuthor, CanvasCard } from "./CanvasFeed";

const secondaryArt: Record<string, string> = {
    sketch: "explore/ideas",
    weekend: "explore/learn",
    type: "explore/build",
    reading: "explore/agent",
};

export const plazaSections = [
    { name: "recommended", Icon: RecommendIcon },
    { name: "suggestedBoards", Icon: BoardIcon },
    { name: "popular", Icon: Flame },
    { name: "subscriptions", Icon: Pin },
    { name: "latest", Icon: Clock3 },
] as const;
export type PlazaSection = (typeof plazaSections)[number]["name"];
export type PlazaGroups = {
    popular: PlazaStory[];
    subscriptions: PlazaStory[];
    latest: PlazaStory[];
    suggestedBoards: PlazaBoard[];
};

export function PlazaMagazine({
    groups,
    stories,
    more,
    filtered,
    interestLabel,
    active = "recommended",
}: PlazaSpread & {
    filtered: boolean;
    interestLabel: (id: string) => string;
    groups?: PlazaGroups;
    active?: PlazaSection;
}) {
    const { t } = useTranslation();
    if (groups) {
        return (
            <div className="plaza-groups">
                {plazaSections.map(({ name, Icon }) => (
                    <section
                        key={name}
                        className="plaza-group"
                        data-group={name}
                        data-camera-focus={name === active || undefined}
                        aria-labelledby={`plaza-${name}`}
                    >
                        <header className="plaza-group__heading">
                            <h2 id={`plaza-${name}`} className="plaza-group__title">
                                <Icon aria-hidden="true" />
                                <span>{t(`plaza.headings.${name}`)}</span>
                            </h2>
                        </header>
                        {name === "suggestedBoards" ? (
                            <SuggestedBoards
                                boards={groups.suggestedBoards}
                                interestLabel={interestLabel}
                            />
                        ) : (
                            <Magazine
                                stories={name === "recommended" ? stories : groups[name]}
                                more={name === "recommended" ? more : []}
                                section={name}
                            />
                        )}
                    </section>
                ))}
            </div>
        );
    }
    if (!stories.length)
        return (
            <div className="board-empty">
                <h3>{t(filtered ? "plaza.noMatches" : "boards.noCanvas")}</h3>
            </div>
        );
    return <Magazine stories={stories} more={more} />;
}

function Magazine({ stories, more, section }: PlazaSpread & { section?: PlazaSection }) {
    const used = new Set<string>();
    const render = (story: PlazaStory, secondary = false) => {
        const pool = secondary || section === "popular" ? secondaryArt : illustrations;
        const art = [
            ...(section === "subscriptions"
                ? ["explore/daily", "explore/play", "explore/agent"]
                : []),
            pool[story.slug] ?? illustrations.sketch,
            secondaryArt[story.slug],
            "explore/daily",
            "explore/play",
            ...Object.values(secondaryArt),
            ...Object.values(illustrations),
        ].find((candidate) => candidate && !used.has(candidate))!;
        used.add(art);
        const id = story.item?.canvas.id ?? story.title;
        return <Story key={id} story={story} art={art} grouped={!!section} />;
    };
    return (
        <>
            <div
                className="plaza-spread plaza-magazine"
                data-cover={stories.length > 2 ? stories[0].slug : undefined}
            >
                {stories.map((story) => render(story))}
            </div>
            {!!more.length && (
                <div className="plaza-more">{more.map((story) => render(story, true))}</div>
            )}
        </>
    );
}

function SuggestedBoards({
    boards,
    interestLabel,
}: {
    boards: PlazaBoard[];
    interestLabel: (id: string) => string;
}) {
    return (
        <div className="plaza-boards">
            {boards.map(({ slug, name, description, interestId, diameter, offset, alignStart }) => (
                <Link
                    key={slug}
                    to={`/b/${slug}`}
                    className="plaza-board"
                    data-cover={slug}
                    data-start={alignStart}
                    ref={(node) => {
                        node?.style.setProperty("--diameter", diameter + "cqw");
                        node?.style.setProperty("--offset", offset + "cqw");
                    }}
                >
                    <Artwork art={illustrations[slug]} />
                    <span>
                        <span className="plaza-board-heading">
                            <strong>{name}</strong>
                            <span className="plaza-board-interest">
                                {interestLabel(interestId)}
                            </span>
                        </span>
                        {description}
                    </span>
                </Link>
            ))}
        </div>
    );
}

function Story({ story, art, grouped }: { story: PlazaStory; art: string; grouped: boolean }) {
    const Heading = grouped ? "h3" : "h2";
    const { t } = useTranslation();
    return (
        <article className="feed-card" data-subject={story.slug}>
            <Artwork art={art} />
            <div className="plaza-copy">
                <div className="plaza-byline">
                    <span
                        className="plaza-board-icon"
                        data-cover={story.slug}
                        role="img"
                        aria-label={t("plaza.board")}
                    >
                        {story.item ? (
                            story.board.slice(0, 1)
                        ) : (
                            <Artwork art={illustrations[story.slug]} />
                        )}
                    </span>
                    <span className="plaza-board-name" dir="auto">
                        {story.board}
                    </span>
                    <ChevronRight aria-hidden="true" />
                    <span className="plaza-shelf-name" dir="auto">
                        {story.shelf}
                    </span>
                </div>
                <Heading className="plaza-title" data-long={story.title.length > 7} dir="auto">
                    {story.title}
                </Heading>
                <p className="plaza-tags">
                    {story.tags.map((tag) => (
                        <span key={tag}>#{tag}</span>
                    ))}
                </p>
                <div className="plaza-details">
                    <span className="plaza-credit">
                        <CanvasAuthor id={story.authorId} />
                        <time dateTime={story.publishedAt} title={t("feed.published")}>
                            {formatDateYYYYMMDD(story.publishedAt).replaceAll("/", ".")}
                        </time>
                    </span>
                    {story.stats && (
                        <span className="plaza-stats">
                            <Eye size="1.1em" aria-label={t("feed.views")} />
                            {story.stats.views.toLocaleString()}
                            <Heart size="1em" aria-label={t("feed.likes")} />
                            {story.stats.likes.toLocaleString()}
                        </span>
                    )}
                </div>
                {story.summary && (
                    <p className="plaza-excerpt" dir="auto">
                        {story.summary}
                    </p>
                )}
            </div>
            {story.item && <CanvasCard item={story.item} plaza />}
        </article>
    );
}
