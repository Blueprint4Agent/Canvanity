import { Compass, Search, UserRound, LayoutGrid, Pin } from "../../design/icons";
import { useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { CommunityCanvas } from "../../components/features/explore/CommunityCanvas";
import { Button, InputField, InlineMessage, Tooltip, Spinner } from "../../components/ui";
import { useInterestCatalog } from "../../hooks/api/interests/useInterestCatalog";
import { useAuthContext } from "../../hooks/useAuth";
import { BoardInterest } from "../../components/features/board/BoardInterest";
import {
    BoardShortcuts,
    BoardDirectoryItem,
} from "../../components/features/board/BoardDirectoryItem";
import { createBoardLayout } from "../../utils/boardLayout";
import { useBoardImages } from "../../hooks/api/boards/useBoardImages";
import { useBoards, type BoardSummary } from "../../hooks/api/boards/useBoards";

const destinations = [
    ["all", LayoutGrid],
    ["mine", UserRound],
    ["subscriptions", Pin],
    ["explore", Compass],
] as const;
type Destination = (typeof destinations)[number][0];

export function BoardPage({
    previewSubscriptions,
}: {
    previewSubscriptions?: Pick<BoardSummary, "slug" | "name" | "description" | "interest_ids">[];
}) {
    const { t, i18n } = useTranslation();
    const { user, loading: authLoading } = useAuthContext();
    const [input, setInput] = useState("");
    const [q, setQuery] = useState("");
    const [interest, setInterest] = useState<string>();
    const [mine, setMine] = useState(false);
    const [cursors, setCursors] = useState<(string | undefined)[]>([undefined]);
    const [destination, setDestination] = useState<{ name: Destination } | null>(null);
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
    const shortcuts = initial ? owned.data?.items : undefined;
    const subscriptions = initial
        ? previewSubscriptions?.filter(
              (board) => !shortcuts?.some((item) => item.slug === board.slug),
          )
        : undefined;
    const grouped = !!(shortcuts?.length || subscriptions?.length);
    const active = destination?.name ?? "all";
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
    const catalog = useInterestCatalog();
    useEffect(() => {
        setDestination(null);
        setMine(false);
        setCursors([undefined]);
    }, [user?.id]);
    return (
        <CommunityCanvas
            label={t("boards.explore")}
            expandable
            focusRequest={grouped ? destination : null}
            onResetFocus={grouped && destination ? () => setDestination(null) : undefined}
            overlay={
                <form
                    className="community-filters plaza-heading board-list-tools"
                    onSubmit={(event) => {
                        event.preventDefault();
                        setDestination(null);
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
                    {(grouped || user) && (
                        <div role="group" aria-label={t("boards.filter")} className="board-scope">
                            {destinations.map(([name, Icon]) => {
                                if (grouped) {
                                    if (name === "mine" && !shortcuts?.length) return null;
                                    if (name === "subscriptions" && !subscriptions?.length)
                                        return null;
                                } else if (name !== "all" && name !== "mine") return null;
                                const label = t(
                                    name === "mine" && !grouped
                                        ? "boards.mineOnly"
                                        : `boards.${name}`,
                                );
                                return (
                                    <Tooltip key={name} content={label} side="bottom">
                                        <Button
                                            appearance="canvas"
                                            iconOnly
                                            type="button"
                                            aria-label={label}
                                            aria-pressed={
                                                grouped
                                                    ? active === name
                                                    : mine === (name === "mine")
                                            }
                                            onClick={() => {
                                                if (grouped) {
                                                    setDestination({ name });
                                                } else {
                                                    setMine(name === "mine");
                                                    setCursors([undefined]);
                                                }
                                            }}
                                        >
                                            <Icon size={16} />
                                        </Button>
                                    </Tooltip>
                                );
                            })}
                        </div>
                    )}
                    <span className="plaza-filter__divider" aria-hidden="true" />
                    <BoardInterest
                        catalog={catalog}
                        value={interest}
                        onChange={(id) => {
                            setDestination(null);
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
            {grouped && (
                <div className="board-shortcuts" data-camera-focus={active === "all" || undefined}>
                    {!!shortcuts?.length && (
                        <BoardShortcuts
                            owned
                            focused={active === "mine"}
                            boards={shortcuts}
                            interests={catalog.items}
                            images={images}
                            preview={!!previewSubscriptions}
                            onMore={owned.data?.next_cursor ? () => setMine(true) : undefined}
                        />
                    )}
                    {!!subscriptions?.length && (
                        <BoardShortcuts
                            focused={active === "subscriptions"}
                            boards={subscriptions}
                            interests={catalog.items}
                            preview
                        />
                    )}
                </div>
            )}
            <header
                data-camera-focus={(grouped && active === "explore") || undefined}
                className="board-list-heading plaza-group__heading"
            >
                <h1 className="plaza-group__title">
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
    );
}
