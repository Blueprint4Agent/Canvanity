import { expect, test } from "../fixtures/browser";
import { setup } from "../fixtures/runtime";
import { exampleHome } from "../fixtures/boards";
import { feedItems, tag } from "../fixtures/feed";
import { captureVisual } from "../fixtures/visual";

test.use({ languagePreference: "ko" });

test("board widget, shelf pagination, preview and back restore the correct feed", async ({
    page,
}, info) => {
    // Given: one visible publication and a second page within the shelf.
    await setup(page, "user");
    const home = exampleHome();
    home.widget_data = [{ type: "canvas_collection", id: "latest", items: [feedItems[0]] }];
    await page.route("**/boards/by-slug/agent-lab", (route) => route.fulfill({ json: home }));
    await page.route("**/shelves/*/canvases?*", (route) => {
        const url = new URL(route.request().url());
        expect(url.pathname).toContain(home.shelves[1].id);
        const second = url.searchParams.get("cursor") === "next";
        return route.fulfill({
            json: { items: [feedItems[second ? 1 : 0]], next_cursor: second ? null : "next" },
        });
    });
    // When: a reader follows a shelf and opens the next publication.
    await page.goto("/b/agent-lab");
    await expect(page.locator(".feed-card")).toContainText(feedItems[0].canvas.title);
    await expect(page.getByText("아직 게시글이 없습니다")).toHaveCount(0);
    await expect(page.locator(".explore-minimap img")).toBeVisible();
    await captureVisual(page, { path: info.outputPath("board.png") });
    await page.getByRole("link", { name: /자유 이야기/ }).click();
    await expect(page).toHaveURL(/\/b\/agent-lab\/s\/general$/);
    await page.getByRole("button", { name: "다음", exact: true }).click();
    await expect(page.locator(".feed-card")).toContainText(feedItems[1].canvas.title);
    await page.keyboard.press("+");
    const world = page.locator(".explore-world");
    await expect(world).toHaveAttribute("data-camera-moving", "false");
    const transform = await world.evaluate((node) => node.style.transform);
    await captureVisual(page, { path: info.outputPath("shelf.png") });
    await page.locator(".feed-card").click();
    await page.getByRole("dialog").getByRole("link", { name: home.board.name }).click();
    await expect(page).toHaveURL(/\/b\/agent-lab$/);
    await expect(page.getByRole("heading", { name: home.board.name })).toBeVisible();
    await page.goBack();
    // Then: the server is queried again with the right cursor and camera.
    await expect(page.locator(".feed-card")).toContainText(feedItems[1].canvas.title);
    await expect.poll(() => world.evaluate((node) => node.style.transform)).toBe(transform);
    await page.getByRole("button", { name: "이전", exact: true }).click();
    await expect(page.locator(".feed-card")).toContainText(feedItems[0].canvas.title);
});

test("Plaza combines interest and tag, clears stale responses and handles invalid cursors", async ({
    page,
}, info) => {
    // Given: a request for an expired cursor returns a typed error.
    await setup(page, null);
    await page.route("**/tags?*", (route) => route.fulfill({ json: { items: [tag] } }));
    await page.route("**/api/v1/canvases?*", (route) => {
        const query = new URL(route.request().url()).searchParams;
        if (query.has("cursor"))
            return route.fulfill({
                status: 422,
                json: { detail: { error: "CANVAS_INVALID_CURSOR" } },
            });
        return route.fulfill({
            json: {
                items:
                    query.get("tag_id") === tag.id && query.get("interest_id") === "travel"
                        ? [feedItems[3]]
                        : feedItems,
                next_cursor: "expired",
            },
        });
    });
    // When: both filter types are selected.
    await page.goto("/home");
    await expect(page.locator(".feed-card")).toHaveCount(6);
    await expect(page.locator(".explore-minimap img")).toBeVisible();
    await captureVisual(page, { path: info.outputPath("plaza.png") });
    await page.keyboard.press("/");
    await page.getByRole("searchbox").fill("여행");
    await page.getByRole("searchbox").press("Enter");
    await expect(page).toHaveURL(/interest_id=travel/);
    await page.keyboard.press("/");
    await page.getByRole("searchbox").fill("sketch");
    await page.getByRole("button", { name: "태그 검색", exact: true }).click();
    await page.getByRole("button", { name: "#sketch", exact: true }).click();
    await expect(page.locator(".feed-card")).toHaveCount(1);
    await page.getByRole("button", { name: "다음", exact: true }).click();
    // Then: reset the cursor without discarding filters.
    await page.getByRole("button", { name: "첫 페이지로" }).click();
    await expect(page.locator(".feed-card")).toHaveText(/작은 정원/);
    await page.getByRole("button", { name: "여행 필터 해제" }).click();
    await expect(page.locator(".feed-card")).toHaveCount(6);
});

test("hidden widgets and revoked shelf permissions do not reveal publications", async ({
    page,
}) => {
    // Given: the server omits a widget and denies one shelf.
    await setup(page, null);
    const home = exampleHome();
    home.widget_data = [];
    home.shelves[1].capabilities.read_canvas = false;
    await page.route("**/boards/by-slug/*", (route) => route.fulfill({ json: home }));
    // When: opening the board and then a direct shelf URL.
    await page.goto("/b/agent-lab");
    await expect(page.getByRole("heading", { name: home.board.name })).toBeVisible();
    await expect(page.locator(".board-home-latest")).toHaveCount(0);
    await page.goto("/b/agent-lab/s/general");
    // Then: neither shelf names nor cached entries appear.
    await expect(page.getByText("목록을 찾을 수 없거나 열람 권한이 없습니다.")).toBeVisible();
    await expect(page.getByText("자유 이야기")).toHaveCount(0);
    await expect(page.locator(".feed-card")).toHaveCount(0);
});

test("a hidden shelf is reachable by its own published link and does not enter the menu", async ({
    page,
}) => {
    // Given: a published item comes from a shelf hidden from navigation.
    await setup(page, null);
    const home = exampleHome();
    const [visible, hidden] = home.shelves;
    home.shelves = [visible];
    await page.route("**/boards/by-slug/*", (route) => route.fulfill({ json: home }));
    await page.route("**/shelves/" + hidden.id, (route) =>
        route.fulfill({
            json: {
                shelf: { ...hidden, board_id: home.board.id, is_visible: false },
                board_revision: 1,
            },
        }),
    );
    await page.route("**/shelves/*/canvases?*", (route) =>
        route.fulfill({ json: { items: [feedItems[2]] } }),
    );
    await page.route("**/boards/*/canvases?*", (route) =>
        route.fulfill({ json: { items: [feedItems[3]] } }),
    );
    // When: a visitor follows the direct shelf link.
    await page.goto("/home");
    await page.locator(".feed-card").first().click();
    await page.getByRole("dialog").getByRole("link", { name: hidden.name }).click();
    await expect(page.getByRole("heading", { name: hidden.name })).toBeVisible();
    // Then: access is rechecked, and all board posts remain a distinct feed.
    await expect(page.locator(".feed-card")).toContainText(feedItems[2].canvas.title);
    await expect(
        page.getByRole("navigation", { name: "Shelf" }).getByText(hidden.name),
    ).toHaveCount(0);
    await page.getByRole("link", { name: "보드 전체 글" }).click();
    await expect(page.locator(".feed-card")).toContainText(feedItems[3].canvas.title);
});

test("returning to a mobile shelf drops an unpublished post and its minimap", async ({
    page,
}, info) => {
    // Given: a post is visible on a narrow screen.
    await page.setViewportSize({ width: 390, height: 844 });
    await setup(page, null);
    const home = exampleHome();
    let published = true;
    await page.route("**/boards/by-slug/*", (route) => route.fulfill({ json: home }));
    await page.route("**/shelves/*/canvases?*", (route) =>
        route.fulfill({ json: { items: published ? [feedItems[0]] : [] } }),
    );
    await page.goto("/b/agent-lab/s/general");
    const card = page.locator(".feed-card");
    await expect(card).toBeInViewport({ ratio: 0.95 });
    const image = page.locator(".explore-minimap img");
    await expect(image).toBeVisible();
    await captureVisual(page, { path: info.outputPath("mobile-shelf.png") });
    const original = await image.getAttribute("src");
    // When: the publication is withdrawn while the reader is on the board.
    await card.click();
    await page.getByRole("dialog").getByRole("link", { name: home.board.name }).click();
    await expect(page).toHaveURL(/\/b\/agent-lab$/);
    await expect(page.getByRole("heading", { name: home.board.name })).toBeVisible();
    published = false;
    const refreshed = page.waitForResponse("**/shelves/*/canvases?*");
    await page.goBack();
    expect((await refreshed).ok()).toBe(true);
    // Then: the new, successful empty result replaces both views.
    await expect(page.locator(".shelf-feed").getByText("아직 게시글이 없습니다")).toBeVisible();
    await expect(card).toHaveCount(0);
    await expect(image).toBeVisible();
    await expect(image).not.toHaveAttribute("src", original!);
});
