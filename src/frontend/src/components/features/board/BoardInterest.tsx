import { InterestIcon, X } from "../../../design/icons";
import { useEffect, useId, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import type { useInterestCatalog } from "../../../hooks/api/interests/useInterestCatalog";
import { interestLabel } from "../../../utils/profileInterests";
import { Button, Tooltip } from "../../ui";

export function BoardInterest({
    catalog,
    value,
    onChange,
}: {
    catalog: ReturnType<typeof useInterestCatalog>;
    value?: string;
    onChange: (id?: string) => void;
}) {
    const { t, i18n } = useTranslation();
    const [open, setOpen] = useState(false);
    const root = useRef<HTMLDivElement>(null);
    const panel = useId();
    const label = (id: string) => interestLabel(id, catalog.items, i18n.resolvedLanguage ?? "ko");
    const close = () => {
        setOpen(false);
        root.current
            ?.querySelector<HTMLButtonElement>("button[aria-expanded]")
            ?.focus({ preventScroll: true });
    };
    useEffect(() => {
        if (!open) return;
        const outside = (event: PointerEvent) => {
            if (!root.current?.contains(event.target as Node)) setOpen(false);
        };
        const escape = (event: KeyboardEvent) => {
            if (event.key === "Escape") close();
        };
        document.addEventListener("pointerdown", outside);
        document.addEventListener("keydown", escape);
        return () => {
            document.removeEventListener("pointerdown", outside);
            document.removeEventListener("keydown", escape);
        };
    }, [open]);
    return (
        <div
            ref={root}
            className="board-interest"
            onBlur={(event) => {
                if (event.relatedTarget && !event.currentTarget.contains(event.relatedTarget))
                    setOpen(false);
            }}
        >
            <Tooltip content={t("plaza.interests")} side="bottom" disabled={open}>
                <Button
                    appearance="canvas"
                    iconOnly
                    aria-label={t("plaza.interests")}
                    aria-expanded={open}
                    aria-controls={open ? panel : undefined}
                    data-active={!!value}
                    onClick={() => setOpen(!open)}
                >
                    <InterestIcon size={16} />
                </Button>
            </Tooltip>
            {value && (
                <Button
                    appearance="canvas"
                    data-active="true"
                    className="board-interest__clear"
                    aria-label={t("feed.remove", { value: label(value) })}
                    onClick={() => {
                        onChange();
                        close();
                    }}
                >
                    <span>{label(value)}</span>
                    <X size={13} />
                </Button>
            )}
            {open && (
                <div className="plaza-filter__choices" id={panel}>
                    {catalog.loading ? (
                        <span role="status">{t("feed.loading")}</span>
                    ) : catalog.error ? (
                        <Button onClick={catalog.reload}>{t("boards.retry")}</Button>
                    ) : (
                        !catalog.items.length && <span>{t("explore.noResults")}</span>
                    )}
                    {catalog.items.map(({ id }) => (
                        <Button
                            key={id}
                            appearance="canvas"
                            aria-pressed={id === value}
                            onClick={() => {
                                onChange(id === value ? undefined : id);
                                close();
                            }}
                        >
                            {label(id)}
                        </Button>
                    ))}
                </div>
            )}
        </div>
    );
}
