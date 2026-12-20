import { useState } from "react";
import { getApiUrl } from "../../../utils/apiBase";
import { ChevronRight, Palette, PanelsTopLeft } from "lucide-react";
import { useTranslation } from "react-i18next";
import type { PlazaSpread, PlazaStory } from "../../../hooks/api/canvasFeed/usePlazaFeed";
import { publicPath } from "../../../utils/basePath";
import { ButtonLink } from "../../ui";
import { CanvasCard } from "./CanvasFeed";

function PlazaArt({ art, cover }: { art: string; cover?: string }) {
    const [failedCover, setFailedCover] = useState<string>();
    return (
        <span className="plaza-art" aria-hidden="true">
            {cover && cover !== failedCover ? (
                <img src={getApiUrl(cover)} alt="" onError={() => setFailedCover(cover)} />
            ) : art === "type" ? (
                <span>글</span>
            ) : (
                <img src={publicPath(`images/${art}.webp`)} alt="" />
            )}
        </span>
    );
}

const illustrations: Record<string, string> = {
    sketch: "plaza/seochon",
    weekend: "plaza/coast",
    type: "type",
    reading: "plaza/reading",
};

const secondaryArt: Record<string, string> = {
    sketch: "explore/ideas",
    weekend: "explore/learn",
    type: "explore/build",
    reading: "explore/agent",
};

type Label = { label: (id: string) => string };
export function PlazaMagazine({
    stories,
    more,
    filtered,
    label,
}: PlazaSpread & Label & { filtered: boolean }) {
    const { t } = useTranslation();
    if (!stories.length)
        return (
            <div className="board-empty">
                <h3>{t(filtered ? "plaza.noMatches" : "boards.noCanvas")}</h3>
            </div>
        );
    const used = new Set<string>();
    const render = (story: PlazaStory, secondary = false) => {
        const pool = secondary ? secondaryArt : illustrations;
        const art = [
            pool[story.slug],
            secondaryArt[story.slug],
            "explore/daily",
            "explore/play",
            ...Object.values(secondaryArt),
            ...Object.values(illustrations),
        ].find((candidate) => !used.has(candidate))!;
        used.add(art);
        const id = story.kind === "board" ? story.board?.id : story.item?.canvas.id;
        return (
            <Story key={story.kind + (id ?? story.title)} story={story} art={art} label={label} />
        );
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

function Story({ story, art, label }: Label & { story: PlazaStory; art: string }) {
    const { t } = useTranslation();
    const topics = story.kind === "board" ? (story.board?.interest_ids ?? [story.interest]) : [];
    return (
        <article className="feed-card" data-subject={story.slug}>
            <PlazaArt
                art={art}
                cover={story.kind === "board" ? story.board?.cover?.url : undefined}
            />
            <div className="plaza-copy">
                <div className="plaza-byline">
                    <PanelsTopLeft role="img" aria-label={t("plaza.board")} />
                    {story.kind === "board" ? (
                        topics.map(label).join(" · ")
                    ) : (
                        <>
                            <span>{story.board}</span>
                            <ChevronRight aria-hidden="true" />
                            <Palette role="img" aria-label={t("plaza.canvas")} />
                        </>
                    )}
                </div>
                <h2 className="plaza-title" data-long={story.title.length > 7} dir="auto">
                    {story.title}
                </h2>
                {story.kind === "board" ? (
                    <p dir="auto">{story.description}</p>
                ) : (
                    <p className="plaza-tags">
                        {story.tags.map((tag) => (
                            <span key={tag}>#{tag}</span>
                        ))}
                    </p>
                )}
            </div>
            {story.kind === "board" && story.board && (
                <ButtonLink
                    appearance="canvas-card"
                    className="plaza-open"
                    aria-label={story.title}
                    to={`/b/${story.board.slug}`}
                />
            )}
            {story.kind === "canvas" && story.item && <CanvasCard item={story.item} plaza />}
        </article>
    );
}
