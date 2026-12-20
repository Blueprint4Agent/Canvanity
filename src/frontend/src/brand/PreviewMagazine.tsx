import { ChevronRight, Palette, PanelsTopLeft } from "lucide-react";
import { useSearchParams } from "react-router-dom";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { HomePage } from "../pages/main/HomePage";
import { PlazaArt } from "../components/features/canvasFeed/CanvasFeed";
import { PreviewFilter } from "./PreviewFilter";
import { interestLabel } from "../utils/profileInterests";
import { createPreviewSpread, filterPreviewSpread, interests } from "./examples";

const illustrations: Record<string, string> = {
    sketch: "plaza/seochon",
    weekend: "plaza/coast",
    type: "type",
    reading: "plaza/reading",
};

export function PreviewHome() {
    const [sample] = useState(() => createPreviewSpread());
    const [params] = useSearchParams();
    const spread = filterPreviewSpread(sample, params);
    return (
        <HomePage
            magazine={{
                version: JSON.stringify(spread),
                content: <PreviewMagazine {...spread} />,
                filter: <PreviewFilter />,
            }}
        />
    );
}

type Spread = ReturnType<typeof createPreviewSpread>;

const secondaryArt: Record<string, string> = {
    sketch: "explore/ideas",
    weekend: "explore/learn",
    type: "explore/build",
    reading: "explore/agent",
};

function PreviewMagazine({ stories, more }: Spread) {
    const { t } = useTranslation();
    if (!stories.length)
        return (
            <div className="board-empty">
                <h3>{t("plaza.noMatches")}</h3>
            </div>
        );
    const used = new Set<string>();
    const render = (story: Spread["stories"][number], secondary = false) => {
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
        return <Story key={story.title} story={story} art={art} />;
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

function Story({ story, art }: { story: Spread["stories"][number]; art: string }) {
    const { t, i18n } = useTranslation();
    return (
        <article className="feed-card" data-subject={story.slug}>
            <PlazaArt art={art} />
            <div className="plaza-copy">
                <div className="plaza-byline">
                    <PanelsTopLeft role="img" aria-label={t("plaza.board")} />
                    {story.kind === "board" ? (
                        interestLabel(story.interest, interests, i18n.resolvedLanguage ?? "ko")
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
        </article>
    );
}
