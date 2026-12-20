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
            await expect(page.locator(".plaza-magazine")).toBeVisible();
            expect([5, 6, 7]).toContain(await page.locator(".feed-card").count());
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
    await expect(page.locator(".board-pagination")).toHaveCount(0);
    const first = page.locator(".feed-card").first();
    await expect(first).toBeVisible();
    const titles = await page.locator(".plaza-title").allTextContents();
    await first.click();
    await expect(page.getByRole("dialog")).toHaveCount(0);
    expect([5, 6, 7]).toContain(titles.length);
    expect(new Set(titles).size).toBe(titles.length);
    const more = page.locator(".plaza-more .feed-card").last();
    await page.mouse.move(500, 400);
    await page.mouse.wheel(0, 3000);
    await expect(more).toBeInViewport({ ratio: 0.95 });
    await expect(page.locator(".plaza-title")).toHaveText(titles);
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
    await expect(page.getByRole("dialog")).toHaveCount(0);
    await page.getByRole("link", { name: /작업 노트/ }).click();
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

test("Preview mixes distinct subjects without paging and stays centered across sizes", async ({
    page,
}) => {
    // Given: the width can change while the feed is open.
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.goto("/brand");
    const spread = page.locator(".plaza-spread").first();
    await expect(spread).toBeVisible();
    // When: the viewport crosses both desktop and phone breakpoints.
    for (const width of [1508, 1440, 390, 320]) {
        await page.setViewportSize({ width, height: 827 });
        const inset = width < 700 ? 24 : 74;
        await expect
            .poll(async () => {
                const box = await spread.boundingBox();
                return [box?.x, box?.width];
            })
            .toEqual([inset, width - 2 * inset]);
    }
    const switcher = await page.locator(".brand-controls").boundingBox();
    const tools = await page.locator(".explore-map").boundingBox();
    expect(tools!.x).toBeGreaterThan(switcher!.x + switcher!.width);
    // Then: each subject occurs once and both types have readable metadata.
    await expect(page.locator(".plaza-switch")).toHaveCount(0);
    const cards = spread.locator("article");
    const subjects = await cards.evaluateAll((items) => items.map((item) => item.dataset.subject));
    expect([3, 4]).toContain(subjects.length);
    expect(new Set(subjects).size).toBe(subjects.length);
    const canvases = cards.filter({ has: page.locator(".plaza-tags") });
    const boards = cards.filter({ hasNot: page.locator(".plaza-tags") });
    await expect(boards.first().locator(".plaza-byline")).toHaveText(/미술|디자인|여행|독서/);
    await expect(boards.first().locator("p")).not.toBeEmpty();
    await expect(canvases.first().locator(".plaza-byline")).not.toBeEmpty();
    await expect(canvases.first().getByRole("img", { name: "캔버스" })).toBeVisible();
    await expect(canvases.first().locator(".plaza-tags")).toContainText("#");
    await page.setViewportSize({ width: 1508, height: 827 });
    // Resizing moves the camera. Measure the artwork and copy in the same frame.
    await expect
        .poll(() =>
            spread.evaluate((node) => {
                const { x, width } = node.getBoundingClientRect();
                if (x !== 74 || width !== 1360) return false;
                const art = [...node.querySelectorAll(".plaza-art")].map((image) =>
                    image.getBoundingClientRect(),
                );
                if (!art.every((image) => image.height > 30)) return false;
                const copy = node.querySelectorAll(".plaza-copy")[1].getBoundingClientRect();
                return node.getAttribute("data-cover") === "weekend"
                    ? copy.y >= art[1].bottom && Math.abs(copy.x - art[1].x) < 0.5
                    : copy.x >= art[1].right && Math.abs(copy.y - art[1].y) < 0.5;
            }),
        )
        .toBe(true);
    await canvases.first().click();
    await expect(page.getByRole("dialog")).toHaveCount(0);
    await page.keyboard.press("/");
    await page.getByRole("searchbox").fill("여행");
    await page.keyboard.press("Enter");
    await expect(page).toHaveURL(/interest_id=travel/);
    await expect(page.locator(".plaza-title").first()).toContainText("첫차를 타고 강릉으로");
    await expect(page.locator(".plaza-switch")).toHaveCount(0);
});

test("Plaza zoom keeps the lead below the fixed rule until the reader pans", async ({ page }) => {
    // Given: the first spread is fully visible.
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.setViewportSize({ width: 1508, height: 827 });
    await page.goto("/brand?preview=home");
    const spread = page.locator(".plaza-spread").first();
    await expect(spread).toBeVisible();
    const rule = (await page.locator(".plaza-heading").boundingBox())!;
    const lead = (await spread.boundingBox())!;
    expect(lead.y).toBeGreaterThan(rule.y + rule.height);
    // When: zooming through the point where a centered camera used to crop the spread.
    for (const zoom of ["60%", "72%", "86%", "104%"]) {
        await page.locator(".explore-zoom-tools button").first().click();
        await expect(page.locator(".explore-zoom")).toHaveText(zoom);
        await expect
            .poll(async () => (await spread.boundingBox())!.width)
            .toBeGreaterThan(lead.width);
        const box = (await spread.boundingBox())!;
        const headline = await spread.locator(".plaza-title").first().boundingBox();
        expect(headline!.y).toBeGreaterThan(rule.y + rule.height);
        expect(box.y).toBeCloseTo(lead.y, 0);
        expect(box.x).toBeCloseTo(lead.x, 0);
    }
    // Then: the reader can still pan to the bottom and return to the overview.
    await page.mouse.move(800, 550);
    await page.mouse.wheel(0, 3000);
    await expect.poll(async () => (await spread.boundingBox())!.y).toBeLessThan(lead.y);
    await page.keyboard.press("0");
    await expect(page.locator(".explore-zoom")).toHaveText("50%");
    await expect.poll(async () => (await spread.boundingBox())!.y).toBeCloseTo(lead.y, 0);
});

test("Plaza exposes five circular filters and combines interests with tags", async ({ page }) => {
    // Given: the row is visible immediately, including on a narrow phone.
    await page.setViewportSize({ width: 320, height: 820 });
    await page.goto("/brand?preview=home");
    const filters = page.getByRole("group", { name: "플라자 필터" });
    const filter = (name: string) => filters.getByRole("button", { name, exact: true });
    await expect(filters.getByRole("button")).toHaveCount(5);
    await expect(filters.locator(".plaza-filter__divider")).toBeVisible();
    const accent = await page
        .locator(".explore-tools [aria-pressed=true]")
        .evaluate((el) => getComputedStyle(el).color);
    await expect(filters).toBeInViewport({ ratio: 1 });
    const heading = (await page.locator(".plaza-heading").boundingBox())!;
    const row = (await filters.boundingBox())!;
    expect(heading.y + heading.height - 1 - row.y - row.height).toBeGreaterThanOrEqual(8);
    const original = await page.locator(".plaza-title").allTextContents();
    for (const name of ["전체", "보드", "캔버스", "관심사", "태그"]) {
        await filter(name).hover();
        await expect(filter(name)).toHaveCSS("border-radius", "50%");
        await expect(filter(name)).toHaveCSS("color", accent);
        await expect(page.getByRole("tooltip")).toHaveText(name);
    }
    // When: switching types and choosing both facets.
    await filter("보드").click();
    await expect(page.locator(".feed-card")).toHaveCount(4);
    await expect(page.locator(".plaza-tags")).toHaveCount(0);
    await filter("캔버스").click();
    await expect(page.locator(".plaza-tags")).toHaveCount(7);
    await filter("관심사").click();
    await expect(filters.locator(".plaza-filter__choices button")).toHaveCount(40);
    await filter("게임 개발").click();
    await expect(
        page.getByRole("heading", { name: "조건에 맞는 콘텐츠가 없습니다" }),
    ).toBeVisible();
    await expect(filter("관심사")).toHaveAttribute("aria-expanded", "true");
    await filter("여행").click();
    await expect(filter("여행")).toHaveAttribute("aria-pressed", "true");
    await expect(filter("게임 개발")).toHaveAttribute("aria-pressed", "true");
    await filter("게임 개발 필터 해제").click();
    await expect(page.locator(".plaza-tags")).toHaveCount(3);
    await filter("태그").click();
    await filter("#강릉").click();
    await expect(filter("태그")).toHaveAttribute("aria-expanded", "true");
    await filter("#군산").click();
    await expect(page.locator(".plaza-title")).toHaveCount(2);
    await filter("#군산 필터 해제").click();
    await expect(filter("#강릉 필터 해제")).toBeVisible();
    await expect(filter("여행 필터 해제")).toBeVisible();
    await expect(filter("태그")).toHaveAttribute("aria-expanded", "true");
    // Then: the result survives a reload, and All restores a mixed selection.
    await expect(page.locator(".plaza-title")).toHaveText("첫차를 타고 강릉으로");
    await filter("전체").click();
    await expect(page.locator(".plaza-title")).toHaveText(original);
    await page.goBack();
    await page.reload();
    await expect(page.locator(".plaza-title")).toHaveText("첫차를 타고 강릉으로");
    await filter("태그").click();
    await page.keyboard.press("Escape");
    await expect(filter("태그")).toHaveAttribute("aria-expanded", "false");
    await expect(filter("태그")).toBeFocused();
    await filter("관심사").click();
    await page.mouse.click(2, 2);
    await expect(filter("관심사")).toHaveAttribute("aria-expanded", "false");
});

test("Plaza hover enlarges the picture and type together without moving the adjacent story", async ({
    page,
}) => {
    // Given: the reader allows motion.
    await page.emulateMedia({ reducedMotion: "no-preference" });
    await page.goto("/brand?preview=home");
    await expect(page.locator(".explore-minimap img")).toBeVisible();
    const cards = page.locator(".plaza-magazine article");
    await page.mouse.move(2, 2);
    const box = await cards.nth(1).boundingBox();
    // When: hovering the first item.
    await cards.first().hover();
    await expect(cards.first()).toHaveCSS("scale", "1.02");
    await expect(cards.first().locator(".plaza-title")).toHaveCSS("text-decoration-line", "none");
    // Then: the neighboring item is still in place, and reduced motion stops scaling.
    expect(await cards.nth(1).boundingBox()).toEqual(box);
    await page.emulateMedia({ reducedMotion: "reduce" });
    await expect(cards.first()).toHaveCSS("scale", "none");
});

test("Plaza keeps each filter group below the brand and limits it to three selections", async ({
    page,
}) => {
    // Given: a compact row below the shared navigation.
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.setViewportSize({ width: 1440, height: 830 });
    await page.goto("/brand?preview=home");
    const toolbar = page.locator(".plaza-filter");
    const button = (name: string) => toolbar.getByRole("button", { name, exact: true });
    const header = page.locator(".app-header--minimal");
    const nav = page.locator(".community-navigation");
    await expect(toolbar).toBeVisible();
    const before = await nav.boundingBox();
    const row = (await toolbar.boundingBox())!;
    const brand = (await header.locator(".minimal-header__brand").boundingBox())!;
    expect(row.x).toBeCloseTo(brand.x, 0);
    expect(row.y).toBeGreaterThan(brand.y + brand.height);
    // When: a fourth choice in either group would exceed the limit.
    for (const [name, values] of [
        ["관심사", ["미술", "여행", "독서", "디자인"]],
        ["태그", ["#서울", "#강릉", "#군산", "#산책"]],
    ] as const) {
        await button(name).click();
        for (const value of values.slice(0, 3)) await button(value).click();
        const url = page.url();
        await button(values[3]).click();
        await expect(page.locator(".ui-toast-card")).toContainText(name);
        await expect(page.locator(".ui-toast-card")).toContainText("최대 3개");
        await expect(button(values[3])).toHaveAttribute("aria-pressed", "false");
        await expect(page).toHaveURL(url);
        await button(values[0] + " 필터 해제").click();
        await button(values[3]).click();
        await expect(button(values[3])).toHaveAttribute("aria-pressed", "true");
    }
    // Then: six chips fit on one line, the navigation stays put, and other pages show their own tools.
    await page.keyboard.press("Escape");
    expect(await nav.boundingBox()).toEqual(before);
    await expect(toolbar.locator('[data-visible="true"]')).toHaveCount(6);
    for (const width of [1440, 390, 320]) {
        await page.setViewportSize({ width, height: 830 });
        await expect(toolbar).toBeInViewport({ ratio: 1 });
        const centers = await toolbar
            .locator('[data-visible="true"], button[aria-expanded]')
            .evaluateAll((nodes) =>
                nodes.map((n) => {
                    const r = n.getBoundingClientRect();
                    return Math.round(r.y + r.height / 2);
                }),
            );
        expect(Math.max(...centers) - Math.min(...centers)).toBeLessThanOrEqual(1);
    }
    await nav.getByRole("link", { name: "Boards" }).click();
    await expect(toolbar).toHaveCount(0);
    await page.getByRole("button", { name: "내가 만든 보드" }).click();
    await expect(page.locator(".community-board")).toHaveCount(1);
    await page.getByRole("button", { name: "둘러보기", exact: true }).click();
    const search = page.getByRole("searchbox", { name: "보드 검색" });
    await search.fill("여행");
    await search.press("Enter");
    await expect(page.locator(".community-board")).toHaveCount(1);
    await expect(page.locator(".community-board")).toContainText("주말 여행자");
    await nav.getByRole("link", { name: "My Canvas" }).click();
    await expect(page.locator(".community-filters")).toHaveCount(0);
});

test("preview profile menu opens settings and keeps navigation inside the preview", async ({
    page,
}) => {
    // Given: no live config, account or service requests should be needed.
    const requests: string[] = [];
    page.on("request", (request) => {
        if (/^\/(api\/v1\/|config$)/.test(new URL(request.url()).pathname))
            requests.push(request.url());
    });
    await page.goto("/brand?preview=home");
    // When: the user opens settings from the profile and switches sections.
    await page.locator(".profile-menu__trigger").click();
    await page.locator('.profile-menu__dropdown a[href*="preview=settings"]').click();
    await expect(page.locator(".settings-layout")).toContainText("yoon@example.com");
    for (const section of ["general", "keyboard", "appearance", "support", "developers"]) {
        await page.locator('a[href*="preview=settings&section=' + section + '"]').click();
        await expect(page).toHaveURL(new RegExp("preview=settings&section=" + section + "$"));
        if (section === "support" || section === "developers")
            await expect(page.locator(".settings-layout")).toContainText("실제 서비스에서");
    }
    // Then: the section survives a refresh without contacting the service.
    await page.reload();
    await expect(page.locator(".settings-layout")).toContainText("실제 서비스에서");
    expect(requests).toEqual([]);
});
