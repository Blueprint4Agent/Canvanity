import { useLayoutEffect, type ReactNode } from "react";

const properties = {
    family: "--font-family",
    size: "--font-size",
    weight: "--font-weight",
    lineHeight: "--line-height",
    handwriting: "--font-handwriting",
    titleFamily: "--title-family",
    titleWeight: "--title-weight",
    menuFamily: "--menu-family",
    menuWeight: "--menu-weight",
} as const;

export type TextTheme = Readonly<Partial<Record<keyof typeof properties, string>>>;
export interface TextProviderProps {
    theme?: TextTheme;
    children: ReactNode;
}

// One document-level theme also reaches dialogs rendered in portals.
export function TextProvider({ theme, children }: TextProviderProps) {
    useLayoutEffect(() => {
        if (!theme) return;
        const style = document.documentElement.style;
        const previous = new Map<string, string>();
        for (const key of Object.keys(properties) as (keyof TextTheme)[]) {
            const value = theme[key];
            if (!value) continue;
            const property = properties[key];
            previous.set(property, style.getPropertyValue(property));
            style.setProperty(property, value);
        }
        return () => {
            for (const [property, value] of previous) {
                if (value) style.setProperty(property, value);
                else style.removeProperty(property);
            }
        };
    }, [theme]);
    return children;
}
