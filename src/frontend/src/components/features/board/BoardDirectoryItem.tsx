import { Lock } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";
import type { BoardSummary } from "../../../hooks/api/boards/useBoards";
import { interestLabel, type InterestItem } from "../../../utils/profileInterests";
import { Artwork, illustrations } from "./BoardArtwork";

type PictureProps = {
    board: Pick<BoardSummary, "name" | "slug">;
    preview: boolean;
    image?: string;
};

export function BoardPicture({ board, preview, image }: PictureProps) {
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

export function BoardDirectoryItem({
    board,
    interests,
    image,
    preview,
}: PictureProps & {
    board: BoardSummary;
    interests: InterestItem[];
}) {
    const { t, i18n } = useTranslation();
    return (
        <Link to={`/b/${board.slug}`} className="community-board">
            <BoardPicture board={board} image={image} preview={preview} />
            <div className="community-board__caption">
                <h2>{board.name}</h2>
                <p>{board.description || t("boards.noDescription")}</p>
                <div className="board-meta">
                    {board.visibility === "private" && (
                        <span>
                            <Lock size={24} aria-hidden="true" />
                            {t("boards.private")}
                        </span>
                    )}
                    {board.interest_ids.map((id) => (
                        <span key={id}>
                            {interestLabel(id, interests, i18n.resolvedLanguage ?? "ko")}
                        </span>
                    ))}
                </div>
            </div>
        </Link>
    );
}
