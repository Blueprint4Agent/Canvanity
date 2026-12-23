import { expect, test } from "../fixtures/browser";
import { setup } from "../fixtures/runtime";
import { exampleBoard, exampleHome } from "../fixtures/boards";
import { captureVisual } from "../fixtures/visual";

test.use({ languagePreference: "ko" });
for (const width of [390, 1440])
    for (const colorScheme of ["light", "dark"] as const) {
        test(`board creation keeps drafts and opens a real home ${width} ${colorScheme}`, async ({
            page,
        }, info) => {
            await page.setViewportSize({ width, height: 1000 });
            await page.emulateMedia({ colorScheme });
            await setup(page, "user", "production");
            let created = false;
            let posts = 0;
            await page.route("**/api/v1/boards?*", (route) =>
                route.fulfill({
                    json: { items: created ? [exampleBoard] : [], next_cursor: null },
                }),
            );
            await page.route("**/api/v1/boards", async (route) => {
                const body = route.request().postDataJSON();
                expect(body.name).toBe("에이전트 연구소");
                expect(body.interest_ids).toHaveLength(3);
                expect(body.visibility).toBe("public");
                posts++;
                if (posts === 1)
                    return route.fulfill({
                        status: 409,
                        json: { detail: { error: "BOARD_SLUG_TAKEN", message: "Address taken" } },
                    });
                created = true;
                return route.fulfill({
                    status: 201,
                    json: { ...exampleBoard, slug: body.slug, interest_ids: body.interest_ids },
                });
            });
            await page.route("**/api/v1/boards/by-slug/*", (route) =>
                route.fulfill({ json: exampleHome({ ...exampleBoard, slug: "my-agent-lab" }) }),
            );
            await page.goto("/board");
            await expect(page.getByText("첫 보드를 만들어 보세요")).toBeVisible();
            await page.getByRole("button", { name: "보드 만들기", exact: true }).click();
            const modal = page.getByRole("dialog", { name: "보드 만들기" });
            await modal.getByLabel("보드 이름", { exact: true }).fill("에이전트 연구소");
            await modal.getByLabel("보드 주소", { exact: true }).fill("agent-lab");
            await modal.getByLabel("보드 소개", { exact: true }).fill("함께 나누는 개발 이야기");
            const interests = modal.getByRole("group", { name: "공식 관심사 목록" });
            const options = interests.getByRole("button");
            for (const index of [0, 1, 2]) await options.nth(index).click();
            await expect(options.nth(3)).toBeDisabled();
            await expect(modal.getByText("3/3")).toBeVisible();
            await captureVisual(page, {
                path: info.outputPath("create-board.png"),
                fullPage: true,
            });
            await modal.getByRole("button", { name: "보드 만들기", exact: true }).click();
            await expect(
                modal.getByText("이미 사용 중인 주소입니다. 다른 주소를 입력해 주세요."),
            ).toBeVisible();
            await expect(modal.getByLabel("보드 이름", { exact: true })).toHaveValue(
                "에이전트 연구소",
            );
            await expect(modal.getByLabel("보드 소개", { exact: true })).toHaveValue(
                "함께 나누는 개발 이야기",
            );
            await modal.getByLabel("보드 주소", { exact: true }).fill("my-agent-lab");
            await modal.getByRole("button", { name: "보드 만들기", exact: true }).click();
            await expect(page).toHaveURL(/\/b\/my-agent-lab$/);
            await expect(
                page.getByRole("heading", { name: "에이전트 연구소", exact: true }),
            ).toBeVisible();
            await expect(page.getByText("보드 개설자 · 뉴커머")).toBeVisible();
            await expect(page.getByRole("button", { name: "보드 탈퇴", exact: true })).toHaveCount(
                0,
            );
            await expect(
                page.getByRole("heading", { name: "공지사항", exact: true }),
            ).toBeVisible();
            await expect(
                page.getByRole("heading", { name: "자유 이야기", exact: true }),
            ).toBeVisible();
            await expect(page.getByText("아직 게시글이 없습니다")).toBeVisible();
            await expect(page.getByRole("link", { name: "Boards", exact: true })).toHaveAttribute(
                "aria-current",
                "page",
            );
            await page.reload();
            await expect(
                page.getByRole("heading", { name: "에이전트 연구소", exact: true }),
            ).toBeVisible();
            await expect(page.locator(".explore-minimap img")).toBeVisible();
            await captureVisual(page, { path: info.outputPath("board-home.png"), fullPage: true });
            expect(posts).toBe(2);
            expect(
                await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
            ).toBe(true);
        });
    }

test("public entry signs in before creation and private home does not leak data", async ({
    page,
}) => {
    await setup(page, null, "production");
    await page.goto("/board");
    await expect(page.getByRole("link", { name: "로그인하고 보드 만들기" })).toHaveAttribute(
        "href",
        "/login?next=%2Fboard",
    );
    await page.route("**/api/v1/boards/by-slug/private-board", (route) =>
        route.fulfill({
            status: 404,
            json: { detail: { error: "BOARD_NOT_FOUND", message: "Not found" } },
        }),
    );
    await page.goto("/b/private-board");
    await expect(page.getByText("보드가 없거나 접근할 수 없습니다.")).toBeVisible();
    await expect(page.getByRole("heading", { name: "공지사항" })).toHaveCount(0);
});

for (const width of [390, 1440])
    for (const colorScheme of ["light", "dark"] as const) {
        test(`public Board join and leave reload server membership at ${width}px ${colorScheme}`, async ({
            page,
        }, info) => {
            await page.setViewportSize({ width, height: 1000 });
            await page.emulateMedia({ colorScheme });
            await setup(page, "user", "production");
            let joined = false;
            let joinAttempts = 0;
            let leaveAttempts = 0;
            await page.route("**/api/v1/boards/by-slug/agent-lab", (route) => {
                const home = exampleHome({ ...exampleBoard, owner_id: 2 });
                home.membership = joined ? { ...home.membership!, role: "member" } : null;
                for (const shelf of home.shelves) {
                    shelf.capabilities.create_canvas = false;
                    shelf.capabilities.create_comment = joined && shelf.purpose === "general";
                }
                return route.fulfill({ json: home });
            });
            await page.route(`**/api/v1/boards/${exampleBoard.id}/join`, (route) => {
                joinAttempts++;
                if (joinAttempts === 1)
                    return route.fulfill({
                        status: 403,
                        json: { detail: { error: "BOARD_FORBIDDEN" } },
                    });
                joined = true;
                return route.fulfill({
                    json: {
                        role: "member",
                        status: "active",
                        grade_id: "20000000-0000-4000-8000-000000000001",
                        grade_name: "뉴커머",
                    },
                });
            });
            await page.route(`**/api/v1/boards/${exampleBoard.id}/membership`, (route) => {
                leaveAttempts++;
                if (leaveAttempts === 1)
                    return route.fulfill({
                        status: 503,
                        json: { detail: { error: "BOARD_UNAVAILABLE" } },
                    });
                joined = false;
                return route.fulfill({ status: 204 });
            });
            await page.goto("/b/agent-lab");
            await page.getByRole("button", { name: "보드 가입", exact: true }).click();
            await expect(page.getByText("이 보드에서 요청한 작업을 할 수 없습니다.")).toBeVisible();
            await page.getByRole("button", { name: "보드 가입", exact: true }).click();
            await expect(page.getByText("보드 회원 · 뉴커머")).toBeVisible();
            await expect(page.getByRole("button", { name: "보드 가입", exact: true })).toHaveCount(
                0,
            );
            await page.reload();
            await expect(page.getByText("보드 회원 · 뉴커머")).toBeVisible();
            await page.getByRole("button", { name: "보드 탈퇴", exact: true }).click();
            const dialog = page.getByRole("dialog", { name: "보드를 탈퇴할까요?" });
            await captureVisual(page, {
                path: info.outputPath("leave-membership.png"),
                fullPage: true,
            });
            await dialog.getByRole("button", { name: "취소", exact: true }).click();
            expect(leaveAttempts).toBe(0);
            await page.getByRole("button", { name: "보드 탈퇴", exact: true }).click();
            await dialog.getByRole("button", { name: "탈퇴하기", exact: true }).click();
            await expect(
                dialog.getByRole("button", { name: "탈퇴하기", exact: true }),
            ).toBeEnabled();
            await expect(dialog).toBeVisible();
            await dialog.getByRole("button", { name: "탈퇴하기", exact: true }).click();
            await expect(dialog).toHaveCount(0);
            await expect(
                page.getByRole("button", { name: "보드 가입", exact: true }),
            ).toBeVisible();
            expect(joinAttempts).toBe(2);
            expect(leaveAttempts).toBe(2);
        });
    }

test("guest Board login link preserves the same Board destination", async ({ page }) => {
    await setup(page, null, "production");
    const home = exampleHome();
    home.membership = null;
    await page.route("**/api/v1/boards/by-slug/agent-lab", (route) =>
        route.fulfill({ json: home }),
    );
    await page.goto("/b/agent-lab");
    await expect(page.getByRole("link", { name: "로그인하고 가입" })).toHaveAttribute(
        "href",
        "/login?next=%2Fb%2Fagent-lab",
    );
    await expect(page.getByRole("button", { name: "보드 탈퇴", exact: true })).toHaveCount(0);
});

test("board directory combines search with one interest, resets cursors and loads board media", async ({
    page,
}) => {
    // Given: existing board data with an avatar and a second page.
    await setup(page, "user", "production");
    const avatar = { id: "80000000-0000-4000-8000-000000000011" };
    const requests: URLSearchParams[] = [];
    await page.route("**/api/v1/boards?*", (route) => {
        const params = new URL(route.request().url()).searchParams;
        if (params.get("mine") === "true")
            return route.fulfill({ json: { items: [], next_cursor: null } });
        requests.push(params);
        const next = params.has("cursor");
        return route.fulfill({
            json: {
                items: [
                    next ? { ...exampleBoard, name: "다음 보드" } : { ...exampleBoard, avatar },
                ],
                next_cursor: next ? null : "page2",
            },
        });
    });
    await page.route(`**/api/v1/boards/${exampleBoard.id}/media/avatar/${avatar.id}`, (route) =>
        route.fulfill({ path: "public/images/plaza/seochon.webp", contentType: "image/webp" }),
    );
    await page.goto("/board");
    const image = page.locator(".community-board img");
    await expect(image).toHaveAttribute("src", /^blob:/);
    await expect
        .poll(() => image.evaluate((el: HTMLImageElement) => el.naturalWidth))
        .toBeGreaterThan(0);
    await expect(page.locator(".board-shortcuts")).toHaveCount(0);
    // When: applying an interest from a later page of a search.
    const input = page.getByRole("searchbox", { name: "보드 검색" });
    await input.fill("연구");
    await input.press("Enter");
    await expect.poll(() => requests.at(-1)?.get("q")).toBe("연구");
    await page.getByRole("button", { name: "다음", exact: true }).click();
    await expect(page.locator(".community-board")).toContainText("다음 보드");
    await expect(page.locator(".board-picture")).toHaveText("다");
    await page.getByRole("button", { name: "관심사", exact: true }).click();
    await page.getByRole("button", { name: "미술", exact: true }).click();
    // Then: the server receives both filters without the previous page cursor.
    await expect(image).toBeVisible();
    expect(requests.at(-1)?.get("q")).toBe("연구");
    expect(requests.at(-1)?.get("interest_id")).toBe("art");
    expect(requests.at(-1)?.has("cursor")).toBe(false);
    await page.locator(".board-interest__clear").click();
    await expect.poll(() => requests.at(-1)?.has("interest_id")).toBe(false);
});

test("the directory shows owned shortcuts independently of the public page and opens the full owner filter", async ({
    page,
}) => {
    // Given: none of the first six boards in the directory are owned by this user.
    await setup(page, "user", "production");
    const rows = Array.from({ length: 10 }, (_, i) => ({
        ...exampleBoard,
        slug: "board-" + i,
        name: "보드 " + i,
        id: "10000000-0000-4000-8000-" + String(i + 1).padStart(12, "0"),
    }));
    await page.route("**/api/v1/boards?*", (route) => {
        const params = new URL(route.request().url()).searchParams;
        const boards = params.get("mine") === "true" ? rows.slice(6) : rows.slice(0, 6);
        const limit = Number(params.get("limit"));
        return route.fulfill({
            json: {
                items: boards.slice(0, limit),
                next_cursor: boards.length > limit ? "more" : null,
            },
        });
    });
    await page.goto("/board");
    const owned = page.getByRole("region", { name: "내가 만든 보드", exact: true });
    const shortcuts = owned.getByRole("link");
    await expect(shortcuts).toHaveCount(3);
    for (const [index, name] of ["보드 6", "보드 7", "보드 8"].entries()) {
        await expect(shortcuts.nth(index)).toHaveAccessibleName(name);
    }
    const cards = page.locator(".community-board");
    await expect(cards).toHaveCount(6);
    const order = await cards.allTextContents();
    expect(new Set(order).size).toBe(6);
    // When: typing does not shuffle the current results. More applies the existing owner scope.
    const input = page.getByRole("searchbox", { name: "보드 검색" });
    await input.fill("보드");
    expect(await cards.allTextContents()).toEqual(order);
    await input.clear();
    await owned.getByRole("button", { name: "더 보기" }).click();
    // Then: the owner filter includes all four, even those outside the shortcuts.
    await expect(owned).toHaveCount(0);
    await expect(cards).toHaveCount(4);
    await expect(cards.last()).toContainText("보드 9");
    await expect(page.getByRole("button", { name: "내가 만든 보드" })).toHaveAttribute(
        "aria-pressed",
        "true",
    );
});
