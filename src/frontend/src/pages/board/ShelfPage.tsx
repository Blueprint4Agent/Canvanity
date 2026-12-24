import { ArrowLeft } from "../../design/icons";
import { useTranslation } from "react-i18next";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { FeedResults } from "../../components/features/canvasFeed/CanvasFeed";
import { CommunityCanvas } from "../../components/features/explore/CommunityCanvas";
import { useClientPagination } from "../../hooks/collections/useClientPagination";
import { Button, ButtonLink, InlineMessage, Pagination, Spinner } from "../../components/ui";
import { useBoardHome } from "../../hooks/api/boards/useBoards";
import { useCanvasFeedApi, useDirectShelf } from "../../hooks/api/canvasFeed/useCanvasFeedApi";

export function ShelfPage() {
    const { slug = "", shelfSlug } = useParams();
    const { t, i18n } = useTranslation();
    const home = useBoardHome(slug);
    const shelves = home.data?.shelves.filter((s) => s.capabilities.read_canvas);
    const menu = useClientPagination(shelves ?? [], 6, home.data?.board.id);
    const [params] = useSearchParams();
    // Menu visibility and direct read permission are independent.
    const requestedId = params.get("shelf_id");
    const listed = shelves?.find(
        (s) => s.slug === shelfSlug && (!requestedId || s.id === requestedId),
    );
    const directId =
        home.data &&
        shelfSlug &&
        !listed &&
        requestedId &&
        /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/i.test(requestedId)
            ? requestedId
            : null;
    const direct = useDirectShelf(directId);
    const detail = direct.data;
    const shelf =
        listed ??
        (detail &&
        detail.id === directId &&
        detail.slug === shelfSlug &&
        detail.board_id === home.data?.board.id &&
        detail.capabilities.read_canvas
            ? detail
            : undefined);
    const board = home.data?.board;
    const feed = useCanvasFeedApi(
        shelf
            ? { kind: "shelf", id: shelf.id }
            : !shelfSlug && board
              ? { kind: "board", id: board.id }
              : null,
    );
    const boardPath = `/b/${slug}`;
    const denied = feed.error === "inaccessible";
    return (
        <CommunityCanvas
            boardDetail
            label={t("boards.shelves")}
            contentVersion={JSON.stringify([
                "shelf",
                slug,
                shelfSlug,
                i18n.resolvedLanguage,
                home.data,
                menu.page,
                home.error,
                detail,
                direct.error,
                feed.loading,
                feed.data,
                feed.error,
                feed.previous !== undefined,
            ])}
        >
            <header className="community-heading board-home-heading">
                <ButtonLink appearance="canvas" to={boardPath}>
                    <ArrowLeft size={15} />
                    {home.data?.board.name ?? t("feed.boardHome")}
                </ButtonLink>
                {board && !denied && <h1>{shelfSlug ? shelf?.name : t("feed.boardPosts")}</h1>}
            </header>
            {home.loading || (directId && direct.loading) ? (
                <Spinner label={t("boards.loading")} />
            ) : !home.available ? (
                <InlineMessage>{t("boards.offline")}</InlineMessage>
            ) : home.error || (shelfSlug && !shelf) || denied ? (
                <div className="board-feedback">
                    <InlineMessage>
                        {t(
                            home.error === "BOARD_UNAVAILABLE" || direct.error === "unavailable"
                                ? "feed.unavailable"
                                : "feed.inaccessible",
                        )}
                    </InlineMessage>
                    <Button onClick={direct.error ? direct.reload : home.reload}>
                        {t("boards.retry")}
                    </Button>
                </div>
            ) : (
                <section className="shelf-feed" aria-label={shelf?.name ?? t("feed.boardPosts")}>
                    {shelf?.description && <p className="board-description">{shelf.description}</p>}
                    <nav className="feed-links shelf-switch" aria-label={t("boards.shelves")}>
                        <Link
                            to={`${boardPath}/posts`}
                            aria-current={!shelfSlug ? "page" : undefined}
                        >
                            {t("feed.boardPosts")}
                        </Link>
                        {menu.visibleItems.map((s) => (
                            <Link
                                key={s.id}
                                aria-current={s.id === shelf?.id ? "page" : undefined}
                                to={`${boardPath}/s/${s.slug}`}
                            >
                                {s.name}
                            </Link>
                        ))}
                    </nav>
                    <Pagination
                        ariaLabel={t("boards.shelves")}
                        currentPage={menu.page}
                        totalPages={menu.totalPages}
                        onPageChange={menu.setPage}
                        previousLabel={t("boards.previous")}
                        nextLabel={t("boards.next")}
                    />
                    <FeedResults feed={feed} />
                </section>
            )}
        </CommunityCanvas>
    );
}
