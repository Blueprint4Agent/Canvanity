import { Plus } from "../../design/icons";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";
import { useBoardActions } from "../../hooks/api/boards/useBoards";
import { useInterestCatalog } from "../../hooks/api/interests/useInterestCatalog";
import { useAuthContext } from "../../hooks/useAuth";
import { Button, ButtonLink } from "../../components/ui";
import { BoardCreateModal } from "../../components/features/board/BoardCreateModal";

export function BoardCreateAction() {
    const { t } = useTranslation();
    const { user } = useAuthContext();
    const navigate = useNavigate();
    const [open, setOpen] = useState(false);
    const actions = useBoardActions();
    const catalog = useInterestCatalog();
    const label = t(user ? "boards.create" : "boards.loginToCreate");
    const content = (
        <>
            <Plus size={16} aria-hidden="true" />
            <span>{t("boards.create")}</span>
        </>
    );
    return (
        <div className="minimal-header__page-action">
            {user ? (
                <Button
                    appearance="text"
                    aria-label={label}
                    title={label}
                    disabled={!actions.available}
                    onClick={() => {
                        actions.clearError();
                        setOpen(true);
                    }}
                >
                    {content}
                </Button>
            ) : (
                <ButtonLink
                    appearance="text"
                    aria-label={label}
                    title={label}
                    to="/login?next=%2Fboard"
                >
                    {content}
                </ButtonLink>
            )}
            {open && user && (
                <BoardCreateModal
                    catalog={catalog}
                    busy={actions.busy}
                    error={actions.error}
                    onClose={() => setOpen(false)}
                    onCreate={actions.create}
                    onCreated={(board) => {
                        setOpen(false);
                        navigate(`/b/${board.slug}`);
                    }}
                />
            )}
        </div>
    );
}
