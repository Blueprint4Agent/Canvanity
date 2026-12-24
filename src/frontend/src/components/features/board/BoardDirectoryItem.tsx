import { ChevronRight, Lock, Pin, UserRound } from "../../../design/icons";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";
import type { BoardSummary } from "../../../hooks/api/boards/useBoards";
import { interestLabel, type InterestItem } from "../../../utils/profileInterests";
import { Button } from "../../ui";
import type { BoardPosition } from "../../../utils/boardLayout";
import { Artwork, illustrations } from "./BoardArtwork";

type PictureProps = {
    board: Pick<BoardSummary, "name" | "slug">;
    preview: boolean;
    image?: string;
};

function BoardPicture({ board, preview, image }: PictureProps) {
    const art = preview && Object.hasOwn(illustrations, board.slug) && illustrations[board.slug];
    return (
        <span className="board-picture" data-cover={board.slug} aria-hidden="true">
            {art ? (
                <Artwork art={art} />
            ) : image ? (
                <img src={image} alt="" />
            ) : (
                Array.from(board.name)[0]
            )}
        </span>
    );
}

type BoardLabel = PictureProps["board"] &
    Pick<BoardSummary, "description" | "interest_ids"> &
    Partial<Pick<BoardSummary, "id" | "visibility">>;

function BoardCaption({
    board,
    interests,
    shortcut,
}: {
    board: BoardLabel;
    interests: InterestItem[];
    shortcut?: boolean;
}) {
    const Name = shortcut ? "strong" : "h2";
    const { t, i18n } = useTranslation();
    return (
        <div className="community-board__caption">
            <div className="board-meta">
                <Name className="board-meta__name">{board.name}</Name>
                {board.visibility === "private" && (
                    <span>
                        <Lock size={24} aria-hidden="true" />
                        {t("boards.private")}
                    </span>
                )}
                {board.interest_ids.map((id) => (
                    <span className="board-meta__interest" key={id}>
                        {interestLabel(id, interests, i18n.resolvedLanguage ?? "ko")}
                    </span>
                ))}
            </div>
            <p>{board.description || t("boards.noDescription")}</p>
        </div>
    );
}

export function BoardShortcuts({
    interests,
    boards,
    owned,
    focused,
    preview,
    images,
    onMore,
}: {
    boards: BoardLabel[];
    interests: InterestItem[];
    owned?: boolean;
    focused: boolean;
    preview: boolean;
    images?: Map<string, string>;
    onMore?: () => void;
}) {
    const { t } = useTranslation();
    const Icon = owned ? UserRound : Pin;
    const heading = owned ? "owned-heading" : "subscribed-heading";
    return (
        <section
            className={owned ? "board-owned" : "board-subscriptions"}
            aria-labelledby={heading}
            data-camera-focus={focused || undefined}
        >
            <header className="plaza-group__heading">
                <h2 className="plaza-group__title" id={heading}>
                    <Icon aria-hidden="true" />
                    {t(owned ? "boards.mine" : "boards.subscriptions")}
                </h2>
            </header>
            {onMore && (
                <Button appearance="canvas" onClick={onMore}>
                    {t("boards.moreOwned")}
                    <ChevronRight aria-hidden="true" />
                </Button>
            )}
            <div>
                {boards.map((board) => (
                    <Link aria-label={board.name} key={board.slug} to={`/b/${board.slug}`}>
                        <BoardPicture
                            board={board}
                            preview={preview}
                            image={board.id ? images?.get(board.id) : undefined}
                        />
                        <BoardCaption shortcut board={board} interests={interests} />
                    </Link>
                ))}
            </div>
        </section>
    );
}

export function BoardDirectoryItem({
    board,
    interests,
    position,
    image,
    preview,
}: PictureProps & {
    board: BoardSummary;
    interests: InterestItem[];
    position: BoardPosition;
}) {
    return (
        <Link
            to={`/b/${board.slug}`}
            className="community-board"
            ref={(node) => {
                node?.style.setProperty("--size", String(position.size));
                node?.style.setProperty("--shift", String(position.shift));
            }}
        >
            <BoardPicture board={board} image={image} preview={preview} />
            <BoardCaption board={board} interests={interests} />
        </Link>
    );
}
