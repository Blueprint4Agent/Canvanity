import { render } from "@testing-library/react";
import { createPortal } from "react-dom";
import { expect, it } from "vitest";
import { IconProvider } from "../../design/IconProvider";
import { Hand, MousePointer2 } from "../../design/icons";
import { TextProvider } from "../../design/TextProvider";

it("keeps icon overrides in the provider, including portal controls", () => {
    const { unmount } = render(
        <IconProvider icons={{ Hand: "M2 2L12 12" }}>
            {createPortal(<Hand size={18} aria-label="이동" />, document.body)}
            <MousePointer2 />
        </IconProvider>,
    );
    const icon = document.querySelector('[data-icon="Hand"]');
    expect(icon?.getAttribute("aria-label")).toBe("이동");
    expect(icon?.getAttribute("width")).toBe("18");
    expect(icon?.querySelector("path")?.getAttribute("d")).toBe("M2 2L12 12");
    expect(document.querySelector(".lucide-mouse-pointer-2")).not.toBeNull();
    unmount();
});

it("restores document typography on theme change and unmount", () => {
    const root = document.documentElement.style;
    const initial = root.getPropertyValue("--font-family");
    const { rerender, unmount } = render(
        <TextProvider theme={{ family: "serif" }}>본문</TextProvider>,
    );
    expect(root.getPropertyValue("--font-family")).toBe("serif");
    rerender(<TextProvider theme={{ titleWeight: "700" }}>제목</TextProvider>);
    expect(root.getPropertyValue("--font-family")).toBe(initial);
    expect(root.getPropertyValue("--title-weight")).toBe("700");
    unmount();
    expect(root.getPropertyValue("--title-weight")).toBe("");
});
