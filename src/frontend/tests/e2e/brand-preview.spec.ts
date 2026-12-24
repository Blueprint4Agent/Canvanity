import { test, expect } from "../fixtures/browser";
import { setup } from "../fixtures/runtime";
import { captureVisual } from "../fixtures/visual";

test.use({ languagePreference: "ko" });

test("preview uses editorial headlines and keeps the regular navigation typography", async ({
    page,
}) => {
    await page.goto("/brand?preview=home");
    const title = page.locator(".plaza-title").first();
    await expect(title).toHaveCSS("font-family", /AppleMyungjo/);
    await expect(page.locator(".community-navigation a").first()).toHaveCSS("font-family", /Inter/);
    await expect(page.locator("svg.lucide")).toHaveCount(0);
    await expect(page.locator(".plaza-filter svg[data-icon]")).toHaveCount(7);
    const switcher = page.getByRole("button", { name: "목업 · Plaza" });
    const star = page.locator('.plaza-filter [data-icon="RecommendIcon"]');
    await expect(star.locator("path")).toHaveCount(1);
    await expect(page.locator("svg[data-sticker]")).toHaveCount(0);
    const originalTitle = await title.textContent();
    await switcher.click();
    await page.getByRole("menuitem", { name: "스티커 아이콘으로 보기" }).click();
    await expect(star.locator("image")).toHaveCount(1);
    for (const name of [
        "MousePointer2",
        "Hand",
        "EyeOff",
        "Github",
        "BookOpen",
        "ZoomIn",
        "ZoomOut",
        "InterestIcon",
        "RecommendIcon",
        "BoardIcon",
        "Heart",
        "Eye",
        "Scan",
    ]) {
        await expect(page.locator(`svg[data-icon="${name}"][data-sticker]`).first()).toBeVisible();
    }
    await switcher.click();
    await page.getByRole("menuitem", { name: "펜 아이콘으로 보기" }).click();
    await expect(star.locator("path")).toHaveCount(1);
    await expect(page.locator("svg[data-sticker]")).toHaveCount(0);
    await expect(title).toHaveText(originalTitle!);
    await setup(page, "manager", "development");
    await page.goto("/home");
    await expect(page.locator(".minimal-header__resource .lucide-book-open")).toHaveCSS(
        "mask-image",
        "none",
    );
});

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
            const recommended = page.getByRole("region", {
                name: "당신을 위한 추천 캔버스",
                exact: true,
            });
            await expect(recommended).toBeVisible();
            expect([5, 6, 7]).toContain(await recommended.locator(".feed-card").count());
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
    const createBoard = page.locator(".app-header").getByRole("button", { name: "보드 만들기" });
    await createBoard.click();
    await expect(page.getByRole("dialog", { name: "보드 만들기" })).toBeVisible();
    await page.keyboard.press("Escape");
    const titles = await page.locator(".plaza-title").allTextContents();
    await first.click();
    await expect(page.getByRole("dialog")).toHaveCount(0);
    expect([15, 16, 17]).toContain(titles.length);
    expect(new Set(titles).size).toBe(titles.length);
    const subscriptions = page.locator('[data-group="subscriptions"]');
    await page.mouse.move(500, 400);
    const target = (await subscriptions.boundingBox())!;
    await page.mouse.wheel(
        target.x + target.width / 2 - page.viewportSize()!.width / 2,
        target.y - 150,
    );
    await expect(subscriptions).toBeInViewport({ ratio: 0.95 });
    await expect(page.locator(".plaza-title")).toHaveText(titles);
    // When: following links through the shared navigation, directory and publications.
    await nav.getByRole("link", { name: "Board" }).click();
    await expect(page).toHaveURL(/preview=board$/);
    await expect(page.locator(".community-board")).toHaveCount(6);
    await page.getByRole("link", { name: /기차로 하루 여행/ }).click();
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
    await expect(createBoard).toBeVisible();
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
        const spacing = await page
            .locator('[data-group="recommended"] article')
            .evaluateAll((items) => {
                const boxes = items.map((item) => item.getBoundingClientRect());
                return Math.min(
                    ...boxes.flatMap((a, i) =>
                        boxes
                            .slice(i + 1)
                            .map((b) =>
                                Math.max(
                                    a.left - b.right,
                                    b.left - a.right,
                                    a.top - b.bottom,
                                    b.top - a.bottom,
                                ),
                            ),
                    ),
                );
            });
        expect(spacing).toBeGreaterThan((width - 2 * inset) * 0.035);
        const aligned = await page.locator(".plaza-feed article").evaluateAll((cards) =>
            cards.every((card) => {
                const rect = (selector: string) =>
                    card.querySelector(selector)!.getBoundingClientRect();
                const art = rect(":scope > .plaza-art");
                const copy = rect(".plaza-copy");
                const excerpt = card.querySelector(".plaza-excerpt")!;
                const lines =
                    excerpt.clientHeight / parseFloat(getComputedStyle(excerpt).lineHeight);
                return (
                    (art.bottom <= copy.top + 1 || art.right <= copy.left + 1) &&
                    (rect(".plaza-details").bottom <= rect(".plaza-excerpt").top + 1 ||
                        rect(".plaza-details").right <= rect(".plaza-excerpt").left + 1) &&
                    Math.abs(lines - Math.round(lines)) < 0.08 &&
                    copy.bottom <= card.getBoundingClientRect().bottom + 1
                );
            }),
        );
        expect(aligned).toBe(true);
    }
    const switcher = await page.locator(".brand-controls").boundingBox();
    const tools = await page.locator(".explore-map").boundingBox();
    expect(tools!.x).toBeGreaterThan(switcher!.x + switcher!.width);
    // Then: each subject occurs once and every canvas shows its source.
    await expect(page.locator(".plaza-switch")).toHaveCount(0);
    const cards = spread.locator("article");
    const subjects = await cards.evaluateAll((items) => items.map((item) => item.dataset.subject));
    expect([3, 4]).toContain(subjects.length);
    expect(new Set(subjects).size).toBe(subjects.length);
    const canvases = cards.filter({ has: page.locator(".plaza-tags") });
    await expect(canvases).toHaveCount(subjects.length);
    const icon = canvases.first().locator(".plaza-board-icon");
    await expect(icon).toHaveCSS("border-radius", "50%");
    await expect(icon.locator(".plaza-art")).toBeVisible();
    await expect(canvases.first().locator(".plaza-shelf-name")).toHaveText(
        /작업 노트|추천과 질문|모임 소식/,
    );
    await expect(canvases.first().locator(".plaza-excerpt")).toHaveCSS("-webkit-line-clamp", "5");
    await expect(canvases.nth(1).locator(".plaza-excerpt")).toHaveCSS("-webkit-line-clamp", "4");
    await expect(canvases.first().locator(".canvas-author")).toHaveText(/^(서윤|지호|하린|민재)$/);
    await expect(canvases.locator(".canvas-author img, .canvas-author svg")).toHaveCount(0);
    await expect(canvases.first().locator(".plaza-details time")).toHaveAttribute(
        "datetime",
        /^2026-/,
    );
    await expect(canvases.first().locator(".plaza-stats svg")).toHaveCount(2);
    await expect(canvases.first().locator(".plaza-tags")).toContainText("#");
    await page.setViewportSize({ width: 1508, height: 827 });
    // Resizing moves the camera. Measure the artwork and copy in the same frame.
    await expect
        .poll(() =>
            spread.evaluate((node) => {
                const { x, width } = node.getBoundingClientRect();
                if (x !== 74 || width !== 1360) return false;
                const art = [...node.querySelectorAll(".feed-card > .plaza-art")].map((image) =>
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

test("board suggestions occupy their own scene and open board homes and directory", async ({
    page,
}) => {
    // Given: the preview opens on canvases, with no boards interleaved.
    await page.setViewportSize({ width: 1440, height: 850 });
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.goto("/brand?preview=home");
    const group = page.getByRole("region", { name: "추천 보드", exact: true });
    const links = group.locator(".plaza-board");
    const showBoards = page.getByRole("button", { name: "추천 보드", exact: true });
    await expect(group).not.toBeInViewport();
    await expect(page.locator('[data-group="recommended"] .plaza-board')).toHaveCount(0);
    await expect(group.locator(".feed-card")).toHaveCount(0);
    // When: jumping to the boards, all six circular covers have distinct sizes.
    await showBoards.click();
    await expect(group).toBeInViewport({ ratio: 0.98 });
    await expect(links).toHaveCount(6);
    const heading = (await group.getByRole("heading").boundingBox())!;
    await expect(group.locator("header a")).toHaveCount(0);
    const groupRect = (await group.boundingBox())!;
    expect(heading.x + heading.width / 2).toBeCloseTo(groupRect.x + groupRect.width / 2, 0);
    expect((await links.locator(".plaza-board-interest").allTextContents()).sort()).toEqual(
        ["미술", "여행", "디자인", "독서", "사진", "건축"].sort(),
    );
    for (const link of await links.all()) {
        const name = (await link.locator("strong").boundingBox())!;
        const interest = (await link.locator(".plaza-board-interest").boundingBox())!;
        expect(interest.x).toBeGreaterThan(name.x + name.width);
        expect(interest.y).toBeLessThan(name.y + name.height);
    }
    const covers = links.locator(".plaza-art");
    await expect(covers.first()).toHaveCSS("border-radius", "50%");
    const widths = await covers.evaluateAll((els) =>
        els.map((el) => el.getBoundingClientRect().width),
    );
    expect(new Set(widths).size).toBe(6);
    const bounds = await links.evaluateAll((elements) =>
        elements.map((el) => el.getBoundingClientRect().toJSON()),
    );
    for (const [i, a] of bounds.entries()) {
        for (const b of bounds.slice(i + 1)) {
            expect(
                a.right <= b.left || b.right <= a.left || a.bottom <= b.top || b.bottom <= a.top,
            ).toBe(true);
        }
    }
    const name = await links.first().locator("strong").innerText();
    await links.first().click();
    await expect(page.locator(".board-home-heading h1")).toHaveText(name);
    // Then: the main navigation reaches all boards.
    await page
        .getByRole("navigation", { name: "커뮤니티 공간" })
        .getByRole("link", { name: "Boards" })
        .click();
    await expect(page).toHaveURL(/preview=board$/);
    await expect(page.locator(".community-board")).toHaveCount(6);
});

test("board captions clear the minimap on tablets", async ({ page }) => {
    // Given: a tablet viewport with the compact board layout.
    await page.setViewportSize({ width: 699, height: 844 });
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.goto("/brand?preview=home");
    // When: the camera focuses the suggested boards.
    await page.getByRole("button", { name: "추천 보드", exact: true }).click();
    const group = page.getByRole("region", { name: "추천 보드", exact: true });
    await expect(group).toBeInViewport({ ratio: 0.98 });
    // Then: the last board's description remains readable without moving the canvas.
    const last = (await group.locator(".plaza-board").last().boundingBox())!;
    const map = (await page.locator(".explore-map").boundingBox())!;
    expect(last.y + last.height).toBeLessThan(map.y);
});

test("Plaza opens on recommendations and keeps the other magazines within reach", async ({
    page,
}) => {
    await page.setViewportSize({ width: 1440, height: 850 });
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.goto("/brand?preview=home");
    const groups = page.locator(".plaza-group");
    await expect(groups.locator("h2 svg")).toHaveCount(5);
    expect(
        await groups
            .locator("h2 svg")
            .evaluateAll((icons) => icons.map((icon) => icon.getAttribute("data-icon"))),
    ).toEqual(["RecommendIcon", "BoardIcon", "Flame", "Pin", "Clock3"]);
    await expect(groups.locator("h2")).toHaveText([
        "당신을 위한 추천 캔버스",
        "추천 보드",
        "지금 인기 있는 캔버스",
        "핀 보드 소식",
        "새로 올라온 캔버스",
    ]);
    await expect.poll(async () => (await groups.first().boundingBox())?.x).toBe(74);
    const [recommended, boards, popular, subscriptions, latest] = await groups.evaluateAll(
        (nodes) => nodes.map((node) => node.getBoundingClientRect().toJSON()),
    );
    const world = (await page.locator(".explore-world").boundingBox())!;
    const toolbar = (await page.locator(".community-filters").boundingBox())!;
    expect(recommended.top - toolbar.y - toolbar.height).toBeCloseTo(64, 0);
    expect(recommended.left - world.x).toBeGreaterThanOrEqual(540);
    expect(world.x + world.width - popular.right).toBeGreaterThanOrEqual(540);
    expect(recommended.top - world.y).toBeGreaterThanOrEqual(424);
    expect(
        world.y + world.height - Math.max(latest.bottom, subscriptions.bottom),
    ).toBeGreaterThanOrEqual(424);
    expect(recommended.x + recommended.width / 2).toBeCloseTo(720, 0);
    expect(boards.left).toBeGreaterThan(recommended.right);
    expect(popular.left).toBeGreaterThan(boards.right);
    expect(popular.top).toBeGreaterThan(recommended.top);
    expect(subscriptions.top).toBeGreaterThan(Math.max(recommended.bottom, popular.bottom));
    expect(subscriptions.left).toBeGreaterThan(recommended.left);
    expect(subscriptions.left).toBeLessThan(recommended.right);
    expect(latest.left).toBeGreaterThan(subscriptions.right);
    expect(latest.top).toBeGreaterThan(popular.bottom);
    expect(latest.top).toBeLessThan(subscriptions.top);
    expect(latest.top).toBeGreaterThan(boards.bottom);
    for (const group of [boards, popular, subscriptions, latest]) {
        expect(group.width).toBeCloseTo(recommended.width, 0);
    }
    expect(latest.left - subscriptions.right).toBeCloseTo(recommended.width * 0.225, 0);
    await page.mouse.move(640, 420);
    await page.mouse.wheel(popular.left - 110, popular.top - 150);
    await expect(groups.nth(2)).toBeInViewport({ ratio: 0.95 });
    await page.keyboard.press("0");
    await expect
        .poll(async () => (await groups.first().boundingBox())!.x)
        .toBeCloseTo(recommended.x, 0);
});

test("Plaza zoom keeps the lead below the fixed rule until the reader pans", async ({ page }) => {
    // Given: the first spread is fully visible.
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.setViewportSize({ width: 1508, height: 827 });
    await page.goto("/brand?preview=home");
    const spread = page.getByRole("region", { name: "당신을 위한 추천 캔버스", exact: true });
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

test("Plaza exposes seven circular controls and combines interests with tags", async ({ page }) => {
    // Given: the row is visible immediately, including on a narrow phone.
    await page.setViewportSize({ width: 320, height: 820 });
    await page.goto("/brand?preview=home");
    const filters = page.getByRole("group", { name: "플라자 필터" });
    const filter = (name: string) => filters.getByRole("button", { name, exact: true });
    await expect(filters.getByRole("button")).toHaveCount(7);
    await expect(filters.locator(".plaza-filter__divider")).toBeVisible();
    const accent = await page
        .locator(".explore-tools [aria-pressed=true]")
        .evaluate((el) => getComputedStyle(el).color);
    await expect(filters).toBeInViewport({ ratio: 1 });
    const heading = (await page.locator(".plaza-heading").boundingBox())!;
    const row = (await filters.boundingBox())!;
    expect(heading.y + heading.height - 1 - row.y - row.height).toBeGreaterThanOrEqual(8);
    const original = await page.locator(".plaza-title").allTextContents();
    for (const name of [
        "추천",
        "추천 보드",
        "인기",
        "핀",
        "새로 올라온 캔버스",
        "관심사",
        "태그",
    ]) {
        await filter(name).hover();
        await expect(filter(name)).toHaveCSS("border-radius", "50%");
        await expect(filter(name)).toHaveCSS("color", accent);
        await expect(page.getByRole("tooltip")).toHaveText(name);
    }
    // Jump across the same scene and return to the original recommendations.
    for (const name of ["인기", "핀", "새로 올라온 캔버스", "추천 보드", "추천"]) {
        await filter(name).click();
        await expect(filter(name)).toHaveAttribute("aria-pressed", "true");
        const titles: Record<string, string> = {
            추천: "당신을 위한 추천 캔버스",
            인기: "지금 인기 있는 캔버스",
            핀: "핀 보드 소식",
        };
        const section = page.getByRole("region", { name: titles[name] ?? name, exact: true });
        await expect
            .poll(async () => {
                const box = (await section.boundingBox())!;
                return Math.abs(box.x + box.width / 2 - 160) + Math.abs(box.y - 186);
            })
            .toBeLessThan(1);
        await expect(page.locator(".plaza-title")).toHaveText(original);
    }
    await filter("관심사").click();
    await expect(filters.locator(".plaza-filter__choices button")).toHaveCount(40);
    await filter("게임 개발").click();
    await expect(page.locator(".plaza-boards")).toHaveCount(0);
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
    // Then: the result survives a reload, and section navigation restores the original groups.
    await expect(page.locator(".plaza-title")).toHaveText("첫차를 타고 강릉으로");
    await filter("추천").click();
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
    // Move directly to the visible text so Playwright does not scroll the taller spread.
    const title = (await cards.first().locator(".plaza-title").boundingBox())!;
    await page.mouse.move(title.x + title.width / 2, title.y + title.height / 2);
    await expect(cards.first()).toHaveCSS("scale", "1.05");
    await expect(cards.first().locator(".plaza-title")).toHaveCSS("text-decoration-line", "none");
    // Then: the neighboring item is still in place, and reduced motion stops scaling.
    expect(await cards.nth(1).boundingBox()).toEqual(box);
    await page.emulateMedia({ reducedMotion: "reduce" });
    await expect(cards.first()).toHaveCSS("scale", "none");
});

test("Plaza aligns filters with the magazine and limits each group to three selections", async ({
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
    expect(brand.x).toBeLessThan(row.x);
    await expect
        .poll(async () => (await page.locator(".plaza-spread").first().boundingBox())?.x)
        .toBe(row.x);
    expect(row.y).toBeGreaterThan(brand.y + brand.height);
    const boards = nav.getByRole("link", { name: "Boards" });
    await boards.hover();
    await expect(boards).not.toHaveCSS("background-color", "rgba(0, 0, 0, 0)");
    await expect(boards).toHaveCSS("border-radius", "999px");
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
    const directory = page.locator(".community-board");
    await expect(directory).toHaveCount(6);
    const original = await directory.allTextContents();
    for (const name of ["내가 만든 보드", "내가 핀한 보드", "보드 탐색"]) {
        await page.getByRole("button", { name, exact: true }).click();
        const heading = page.getByRole("heading", { name, exact: true });
        await expect
            .poll(async () => {
                const box = (await heading.boundingBox())!;
                return box.x + box.width / 2;
            })
            .toBeCloseTo(160, 0);
        await expect(directory).toHaveText(original);
        await expect(page.locator(".board-shortcuts a")).toHaveCount(3);
    }
    await page.getByRole("button", { name: "둘러보기", exact: true }).click();
    const search = page.getByRole("searchbox", { name: "보드 검색" });
    await search.fill("여행");
    await search.press("Enter");
    await expect(page.locator(".community-board")).toHaveCount(1);
    await expect(page.locator(".community-board")).toContainText("기차로 하루 여행");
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

test("hide layout keeps the camera and restores controls by key or tap", async ({ page }) => {
    // Given: the reader has moved to the newest canvases.
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.goto("/brand?preview=home");
    await page.getByRole("button", { name: "새로 올라온 캔버스" }).click();
    const latest = page.locator('[data-group="latest"]');
    await expect(latest).toBeInViewport();
    const box = await latest.boundingBox();
    // When: hiding the toolbar, everything surrounding the world disappears.
    await page.getByRole("button", { name: "레이아웃 숨기기" }).click();
    await expect(page.locator(".ui-toast-card")).toContainText("H 또는 Esc");
    for (const selector of [
        ".app-header--minimal",
        ".explore-map",
        ".community-filters",
        ".brand-controls",
    ]) {
        await expect(page.locator(selector)).toBeHidden();
    }
    expect(await latest.boundingBox()).toEqual(box);
    // Then: either shortcut or a tap on the background restores the same view.
    const map = page.locator(".explore-map");
    for (const key of ["Escape", "h"]) {
        await page.keyboard.press(key);
        await expect(map).toBeVisible();
        await expect(page.locator(".ui-toast-card")).toHaveCount(0);
        expect(await latest.boundingBox()).toEqual(box);
        await page.keyboard.press("h");
        await expect(map).toBeHidden();
    }
    await page.mouse.click(12, 12);
    await expect(map).toBeVisible();
    await expect(page.getByRole("button", { name: "레이아웃 숨기기" })).toBeVisible();
});

test("board preview keeps subscriptions above the mobile directory and resets empty results", async ({
    page,
}) => {
    // Given: a phone in the offline preview.
    await page.setViewportSize({ width: 320, height: 844 });
    await page.goto("/brand?preview=board");
    const subscribed = page.getByRole("region", { name: "내가 핀한 보드" });
    const owned = page.getByRole("region", { name: "내가 만든 보드", exact: true });
    await expect(page.locator(".plaza-group__title")).toHaveText([
        "내가 만든 보드",
        "내가 핀한 보드",
        "보드 탐색",
    ]);
    await expect(owned.getByRole("link")).toHaveAccessibleName("골목 화첩");
    const shortcuts = subscribed.getByRole("link");
    await expect(shortcuts).toHaveCount(2);
    await expect(shortcuts.first()).toHaveAccessibleName("밤의 독서 모임");
    await expect(shortcuts.last()).toHaveAccessibleName("글자 수집실");
    await expect(
        page.locator(".app-header").getByRole("button", { name: "보드 만들기" }),
    ).toBeVisible();
    const rows = page.locator(".community-board");
    await expect(rows).toHaveCount(6);
    await expect(rows.first().locator(".board-picture")).toHaveCSS("border-radius", "50%");
    await expect(page.locator(".explore-minimap img")).toBeVisible();
    const last = (await rows.last().boundingBox())!;
    expect(last.y + last.height).toBeLessThan(
        (await page.locator(".explore-map").boundingBox())!.y,
    );
    // When: choosing an interest, only matching boards stay on the canvas.
    const interest = page.getByRole("button", { name: "관심사", exact: true });
    await interest.click();
    await expect(page.locator(".board-interest .plaza-filter__choices button")).toHaveCount(40);
    await page.keyboard.press("Escape");
    await expect(interest).toBeFocused();
    await interest.click();
    await page.getByRole("button", { name: "여행", exact: true }).click();
    await expect(rows).toHaveCount(1);
    await expect(rows).toContainText("기차로 하루 여행");
    await expect(subscribed).toHaveCount(0);
    await expect(owned).toHaveCount(0);
    await page.getByRole("button", { name: "내 보드만 검색" }).click();
    // Then: clearing the empty combination restores all boards and subscription links.
    await page.getByRole("button", { name: "필터 초기화" }).click();
    await expect(rows).toHaveCount(6);
    await owned.getByRole("link", { name: "골목 화첩" }).click();
    await expect(page.locator(".board-home-heading h1")).toHaveText("골목 화첩");
});
