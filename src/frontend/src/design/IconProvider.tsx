import { createContext, forwardRef, useContext, type ReactNode } from "react";
import type { LucideIcon, LucideProps } from "lucide-react";

export type IconName = keyof typeof import("./icons") | "Github";
type Sprite = Readonly<{ sheet: string; x: number; y: number; columns: number; rows: number }>;
export type IconSet = Readonly<Record<IconName, string | Sprite>>;
export type IconComponent = LucideIcon;

export interface IconProviderProps {
    /** SVG path data in a 24 × 24 viewBox or a square sprite cell. Missing entries retain their default icon. */
    icons: Partial<IconSet>;
    children: ReactNode;
}

const IconContext = createContext<Partial<IconSet>>({});

export function IconProvider({ icons, children }: IconProviderProps) {
    return <IconContext.Provider value={icons}>{children}</IconContext.Provider>;
}

export function provideIcon(name: IconName, DefaultIcon: IconComponent): IconComponent {
    const Component = forwardRef<SVGSVGElement, LucideProps>((props, ref) => {
        const icon = useContext(IconContext)[name];
        if (!icon) return <DefaultIcon ref={ref} {...props} />;
        const {
            size = 24,
            color = "currentColor",
            strokeWidth = 1.9,
            absoluteStrokeWidth,
            children,
            ...rest
        } = props;
        const labelled = rest["aria-label"] || rest["aria-labelledby"] || rest.role;
        return (
            <svg
                ref={ref}
                xmlns="http://www.w3.org/2000/svg"
                width={size}
                height={size}
                viewBox="0 0 24 24"
                fill="none"
                stroke={color}
                strokeWidth={
                    absoluteStrokeWidth && Number(size)
                        ? (Number(strokeWidth) * 24) / Number(size)
                        : strokeWidth
                }
                strokeLinecap="round"
                strokeLinejoin="round"
                data-icon={name}
                data-sticker={typeof icon !== "string" || undefined}
                aria-hidden={labelled ? undefined : true}
                {...rest}
            >
                {typeof icon === "string" ? (
                    <path d={icon} />
                ) : (
                    <image
                        href={icon.sheet}
                        x={-24 * icon.x}
                        y={-24 * icon.y}
                        width={24 * icon.columns}
                        height={24 * icon.rows}
                    />
                )}
                {children}
            </svg>
        );
    });
    Component.displayName = name;
    return Component;
}

const DefaultGithubMark = forwardRef<SVGSVGElement, LucideProps>(function DefaultGithubMark() {
    return <span className="app-sidebar__github-mark" aria-hidden="true" />;
});
export const GithubMark = provideIcon("Github", DefaultGithubMark);
