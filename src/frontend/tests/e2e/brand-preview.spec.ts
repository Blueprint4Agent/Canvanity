import { test, expect } from "../fixtures/browser";
import { captureVisual } from "../fixtures/visual";

test.use({ languagePreference: "ko" });

for (const theme of ["light", "dark"] as const) {
    test(
        "preview uses the saved " + theme + " theme and readable dropdown before hover",
        async ({ page }, info) => {
            // Given: the app theme differs from the operating system.
            await page.setViewportSize({ width: theme === "light" ? 1280 : 390, height: 844 });
            await page.emulateMedia({ colorScheme: theme === "light" ? "dark" : "light" });
            await page.addInitScript(
                (value) => localStorage.setItem("blueprint4fastapi_theme", value),
                theme,
            );
            await page.goto("/brand?preview=home");
            const trigger = page.getByRole("button", { name: "목업 · Plaza" });
            await expect(trigger).toBeVisible();
            await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
            await expect(page.locator(".feed-card")).toHaveCount(6);
            const foreground = await page
                .locator("body")
                .evaluate((el) => getComputedStyle(el).color);
            await page.mouse.move(2, 2);
            await expect(trigger).toHaveCSS("color", foreground);
            await expect(page.locator(".explore-minimap img")).toBeVisible();
            await captureVisual(page, { path: info.outputPath("plaza.png") });
            // When: opening the switcher without hovering an item.
            await trigger.click();
            await page.mouse.move(2, 2);
            const menu = page.getByRole("menu", { name: "화면 미리보기" });
            await expect(menu).toBeInViewport({ ratio: 0.99 });
            await expect(menu.getByRole("menuitem", { name: "쉘프" })).toHaveCSS(
                "color",
                foreground,
            );
            const box = await menu.boundingBox();
            expect(box!.y + box!.height).toBeLessThan((await trigger.boundingBox())!.y);
            await expect(page.getByRole("dialog")).toHaveCount(0);
            await captureVisual(page, { path: info.outputPath("dropdown.png") });
            // Then: Escape, outside clicks and selection dismiss the dropdown.
            await page.keyboard.press("Escape");
            await expect(trigger).toBeFocused();
            await trigger.click();
            await page.mouse.click(2, 2);
            await expect(menu).toHaveCount(0);
            await trigger.click();
            await menu.getByRole("menuitem", { name: "쉘프" }).click();
            await expect(page).toHaveURL(/\/brand\?preview=shelf$/);
            await expect(menu).toHaveCount(0);
            await expect(page.getByRole("heading", { name: "작업 노트" })).toBeVisible();
            await expect(page.locator(".feed-card")).toHaveCount(6);
            await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
        },
    );
}

test("sample pages keep real navigation and do not call account or community endpoints", async ({
    page,
}, info) => {
    // Given: no live config or session and an existing community return destination.
    const requests: string[] = [];
    page.on("request", (request) => {
        if (/^\/(config$|api\/v1\/)/.test(new URL(request.url()).pathname))
            requests.push(request.url());
    });
    await page.addInitScript(() =>
        sessionStorage.setItem("canvanity_last_community_path", "/b/live"),
    );
    await page.goto("/brand");
    const nav = page.getByRole("navigation", { name: "커뮤니티 공간" });
    await expect(nav.getByRole("link", { name: "Plaza" })).toHaveAttribute("aria-current", "page");
    await expect(page.locator(".profile-menu__trigger")).toBeVisible();
    await page.getByRole("button", { name: "다음", exact: true }).click();
    await expect(page.locator(".feed-card").first()).toContainText("성수동");
    // When: following links through the shared navigation, directory and publications.
    await nav.getByRole("link", { name: "Board" }).click();
    await expect(page).toHaveURL(/preview=board$/);
    await expect(page.locator(".community-board")).toHaveCount(4);
    await page.getByRole("link", { name: /주말 여행자/ }).click();
    await expect(page).toHaveURL(/preview=board-home&board=weekend$/);
    await expect(page.locator(".board-home-latest .feed-card")).toHaveCount(3);
    await page.getByRole("button", { name: "보드 가입", exact: true }).click();
    await expect(page.getByRole("button", { name: "보드 탈퇴", exact: true })).toBeVisible();
    await page.getByRole("link", { name: "보드 전체 글" }).click();
    await expect(page).toHaveURL(/preview=posts&board=weekend$/);
    await page.locator(".feed-card").first().click();
    await page.getByRole("dialog").getByRole("link", { name: "작업 노트" }).click();
    await expect(page).toHaveURL(/preview=shelf&board=weekend/);
    await expect(page.locator(".feed-card")).toHaveCount(1);
    await page.goBack();
    await expect(page.locator(".feed-card")).toHaveCount(3);
    await nav.getByRole("link", { name: "My Canvas" }).click();
    await expect(page.locator(".my-canvas-identity")).toContainText("@yoon.draws");
    await page.locator(".profile-menu__trigger").click();
    await page.locator('.profile-menu__dropdown a[href*="preview=profile"]').click();
    await expect(page.locator(".personal-profile")).toContainText("서윤");
    await captureVisual(page, { path: info.outputPath("profile.png") });
    // Then: a reload restores only example data without changing the real return destination.
    await page.goto("/brand?preview=board-home&board=weekend");
    await expect(page.getByRole("button", { name: "보드 가입", exact: true })).toBeVisible();
    expect(await page.evaluate(() => sessionStorage.getItem("canvanity_last_community_path"))).toBe(
        "/b/live",
    );
    expect(requests).toEqual([]);
});
