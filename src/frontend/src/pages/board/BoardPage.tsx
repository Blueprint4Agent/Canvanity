import { Compass, Plus, Search, UserRound, LayoutGrid } from "lucide-react";
import { useEffect, useLayoutEffect, useMemo, useState } from "react";
import { createPortal } from "react-dom";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";
import { CommunityCanvas } from "../../components/features/explore/CommunityCanvas";
import { BoardCreateModal } from "../../components/features/board/BoardCreateModal";
import {
    Button,
    ButtonLink,
    InputField,
    InlineMessage,
    Tooltip,
    Spinner,
} from "../../components/ui";
import { useInterestCatalog } from "../../hooks/api/interests/useInterestCatalog";
import { useAuthContext } from "../../hooks/useAuth";
import { BoardInterest } from "../../components/features/board/BoardInterest";
import {
    BoardShortcuts,
    BoardDirectoryItem,
} from "../../components/features/board/BoardDirectoryItem";
import { createBoardLayout } from "../../utils/boardLayout";
import { useBoardImages } from "../../hooks/api/boards/useBoardImages";
import { useBoardActions, useBoards, type BoardSummary } from "../../hooks/api/boards/useBoards";

export function BoardPage({
    previewSubscriptions,
}: {
    previewSubscriptions?: Pick<BoardSummary, "slug" | "name">[];
}) {
    const { t, i18n } = useTranslation();
    const navigate = useNavigate();
    const { user, loading: authLoading } = useAuthContext();
    const [header, setHeader] = useState<HTMLElement | null>(null);
    useLayoutEffect(() => {
        setHeader(document.querySelector<HTMLElement>(".minimal-header__page-action"));
    }, []);
    const [open, setOpen] = useState(false);
    const [input, setInput] = useState("");
    const [q, setQuery] = useState("");
    const [interest, setInterest] = useState<string>();
    const [mine, setMine] = useState(false);
    const [cursors, setCursors] = useState<(string | undefined)[]>([undefined]);
    const [layout] = useState(createBoardLayout);
    const filtered = !!(q || mine || interest);
    const initial = !filtered && cursors.length === 1;
    const boards = useBoards({
        q,
        mine: mine && !!user,
        cursor: cursors.at(-1),
        interest_id: interest,
    });
    const owned = useBoards({ mine: true, limit: 3, enabled: initial && !!user });
    const shortcuts = owned.data?.items;
    const subscriptions = initial
        ? previewSubscriptions?.filter(
              (board) => !shortcuts?.some((item) => item.slug === board.slug),
          )
        : undefined;
    // Keep the image request set stable while typing, including boards shown in both places.
    const pictures = useMemo(() => {
        if (!shortcuts?.length) return boards.data?.items;
        const items = boards.data?.items ?? [];
        return [
            ...items,
            ...shortcuts.filter((board) => !items.some((item) => item.id === board.id)),
        ];
    }, [boards.data, shortcuts]);
    const images = useBoardImages(pictures);
    const results = boards.data?.items ?? [];
    const spread = filtered
        ? results
        : layout.order.filter((i) => i < results.length).map((i) => results[i]);
    const actions = useBoardActions();
    const catalog = useInterestCatalog();
    useEffect(() => {
        setOpen(false);
        setMine(false);
        setCursors([undefined]);
    }, [user?.id]);
    const close = () => {
        setOpen(false);
        actions.clearError();
    };
    const createLabel = t(user ? "boards.create" : "boards.loginToCreate");
    const createContent = (
        <>
            <Plus size={16} aria-hidden="true" />
            <span>{createLabel}</span>
        </>
    );
    return (
        <>
            {header &&
                createPortal(
                    user ? (
                        <Button
                            appearance="pill"
                            aria-label={createLabel}
                            title={createLabel}
                            onClick={() => {
                                actions.clearError();
                                setOpen(true);
                            }}
                            disabled={!actions.available}
                        >
                            {createContent}
                        </Button>
                    ) : (
                        <ButtonLink
                            appearance="pill"
                            aria-label={createLabel}
                            title={createLabel}
                            to="/login?next=%2Fboard"
                        >
                            {createContent}
                        </ButtonLink>
                    ),
                    header,
                )}
            <CommunityCanvas
                label={t("boards.explore")}
                expandable
                overlay={
                    <form
                        className="community-filters plaza-heading board-list-tools"
                        onSubmit={(event) => {
                            event.preventDefault();
                            setQuery(input.trim());
                            setCursors([undefined]);
                        }}
                    >
                        <InputField
                            label={t("boards.search")}
                            type="search"
                            placeholder={t("boards.search")}
                            value={input}
                            onValueChange={(text) => {
                                setInput(text);
                                if (!text && q) {
                                    setQuery("");
                                    setCursors([undefined]);
                                }
                            }}
                            maxLength={200}
                        />
                        <Tooltip content={t("boards.searchAction")} side="bottom">
                            <Button
                                appearance="canvas"
                                iconOnly
                                type="submit"
                                aria-label={t("boards.searchAction")}
                                disabled={!boards.available}
                            >
                                <Search size={16} />
                            </Button>
                        </Tooltip>
                        {user && (
                            <div
                                role="group"
                                aria-label={t("boards.filter")}
                                className="board-scope"
                            >
                                {[false, true].map((owned) => {
                                    const Icon = owned ? UserRound : LayoutGrid;
                                    const name = t(owned ? "boards.mine" : "boards.all");
                                    return (
                                        <Tooltip key={name} content={name} side="bottom">
                                            <Button
                                                appearance="canvas"
                                                iconOnly
                                                type="button"
                                                aria-label={name}
                                                aria-pressed={mine === owned}
                                                onClick={() => {
                                                    setMine(owned);
                                                    setCursors([undefined]);
                                                }}
                                            >
                                                <Icon size={16} />
                                            </Button>
                                        </Tooltip>
                                    );
                                })}
                            </div>
                        )}
                        <BoardInterest
                            catalog={catalog}
                            value={interest}
                            onChange={(id) => {
                                setInterest(id);
                                setCursors([undefined]);
                            }}
                        />
                    </form>
                }
                contentVersion={JSON.stringify([
                    "boards",
                    i18n.resolvedLanguage,
                    user?.id,
                    boards.data,
                    subscriptions,
                    owned.data,
                    layout,
                    interest,
                    mine,
                    q,
                    catalog.items,
                    images && [...images.keys()],
                    boards.error,
                    boards.loading,
                ])}
            >
                {(!!shortcuts?.length || !!subscriptions?.length) && (
                    <div className="board-shortcuts">
                        {!!shortcuts?.length && (
                            <BoardShortcuts
                                owned
                                boards={shortcuts}
                                images={images}
                                preview={!!previewSubscriptions}
                                onMore={owned.data?.next_cursor ? () => setMine(true) : undefined}
                            />
                        )}
                        {!!subscriptions?.length && (
                            <BoardShortcuts boards={subscriptions} preview />
                        )}
                    </div>
                )}
                <header className="board-list-heading">
                    <h1>
                        <Compass aria-hidden="true" />
                        {t("boards.explore")}
                    </h1>
                </header>
                <section className="board-directory" aria-label={t("boards.directory")}>
                    {authLoading || boards.loading ? <Spinner label={t("boards.loading")} /> : null}
                    {boards.error ? (
                        <div className="board-feedback">
                            <InlineMessage tone="error">
                                {t(`boards.errors.${boards.error}`, {
                                    defaultValue: t("boards.errors.BOARD_UNAVAILABLE"),
                                })}
                            </InlineMessage>
                            <Button onClick={boards.reload}>{t("boards.retry")}</Button>
                        </div>
                    ) : null}
                    {!boards.available && !authLoading ? (
                        <InlineMessage>{t("boards.offline")}</InlineMessage>
                    ) : null}
                    {!boards.loading && !boards.error && boards.data?.items.length === 0 ? (
                        <div className="board-empty board-directory__empty">
                            <h2>{t(filtered ? "boards.noResults" : "boards.emptyTitle")}</h2>
                            <p>{t(filtered ? "boards.noResultsHelp" : "boards.emptyHelp")}</p>
                            {filtered && (
                                <Button
                                    appearance="canvas"
                                    onClick={() => {
                                        setInput("");
                                        setQuery("");
                                        setInterest(undefined);
                                        setMine(false);
                                        setCursors([undefined]);
                                    }}
                                >
                                    {t("boards.clearFilters")}
                                </Button>
                            )}
                        </div>
                    ) : null}
                    <div
                        className="community-boards"
                        data-count={spread.length}
                        data-mirror={layout.mirror}
                    >
                        {spread.map((board, i) => (
                            <BoardDirectoryItem
                                key={board.id}
                                board={board}
                                position={layout.slots[i]}
                                preview={!!previewSubscriptions}
                                image={images?.get(board.id)}
                                interests={catalog.items}
                            />
                        ))}
                    </div>
                    <nav className="board-pagination" aria-label={t("boards.pagination")}>
                        {cursors.length > 1 ? (
                            <Button
                                appearance="canvas"
                                disabled={boards.loading}
                                onClick={() => setCursors((values) => values.slice(0, -1))}
                            >
                                {t("boards.previous")}
                            </Button>
                        ) : null}
                        {boards.data?.next_cursor ? (
                            <Button
                                appearance="canvas"
                                disabled={boards.loading}
                                onClick={() =>
                                    setCursors((values) => [...values, boards.data!.next_cursor!])
                                }
                            >
                                {t("boards.next")}
                            </Button>
                        ) : null}
                    </nav>
                </section>
            </CommunityCanvas>
            {open && user ? (
                <BoardCreateModal
                    catalog={catalog}
                    busy={actions.busy}
                    error={actions.error}
                    onClose={close}
                    onCreate={actions.create}
                    onCreated={(board) => {
                        close();
                        navigate(`/b/${board.slug}`);
                    }}
                />
            ) : null}
        </>
    );
}
