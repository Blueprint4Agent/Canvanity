import { captureVisual } from "../fixtures/visual";
import { expect, test, type Locator } from "../fixtures/browser";

const config = {
    billing_enabled: true,

    api_base_path: "/api/v1",
    app_mode: "development",
    login_enabled: false,
    frontend_base_path: "",
    email_enabled: false,
    oauth_enabled: false,
    oauth_providers: [],
    bootstrap_user: null,
    bootstrap_access_token: null,
};

test.beforeEach(async ({ page }) => {
    // Given: a standalone showcase without a running backend.
    await page.route("**/config", (route) => route.fulfill({ json: config }));
    await page.goto("/show-case");
    await expect(page.locator(".showcase-catalog")).toBeVisible();
});
test("tooltip follows scrolling and flips away from the viewport edge", async ({ page }) => {
    // When: focusing the showcase tooltip, then scrolling its content container.
    const trigger = page.locator('[data-component="Tooltip"] button');
    await trigger.scrollIntoViewIfNeeded();
    await trigger.focus();
    const tooltip = page.getByRole("tooltip");
    await expect(tooltip).toBeVisible();
    await page.locator(".app-main").evaluate((main) => {
        main.scrollTop += 32;
    });
    // Then: the tooltip tracks the actual control, including nested scrolling.
    await expect
        .poll(async () => {
            const control = (await trigger.boundingBox())!;
            const tip = (await tooltip.boundingBox())!;
            return Math.abs(tip.y + tip.height + 8 - control.y);
        })
        .toBeLessThan(1);
    await page.locator(".app-main").evaluate((main) => {
        const control = main.querySelector('[data-component="Tooltip"] button')!;
        main.scrollTop += control.getBoundingClientRect().top - 8;
    });
    await expect(tooltip).toHaveAttribute("data-side", "bottom");
    await expect(tooltip).toBeVisible();
    await page.locator(".app-main").evaluate((main) => {
        main.scrollTop += 200;
    });
    await expect(tooltip).toBeHidden();
});

test("pointer focus does not keep tooltips open after re-hover", async ({ page }) => {
    // Given: a button retains focus after a pointer click.
    const trigger = page.locator('[data-component="Tooltip"] button');
    await trigger.click();
    await expect(trigger).toBeFocused();
    await page.mouse.move(1, 1);
    // When: re-hovering the still-focused button and leaving it again.
    await trigger.hover();
    await expect(page.getByRole("tooltip")).toBeVisible();
    await page.mouse.move(1, 1);
    // Then: pointer-acquired focus must not pin the tooltip open.
    await expect(page.getByRole("tooltip")).toHaveCount(0);
    await expect(trigger).toBeFocused();
});

test("menu items keep a single icon gap and consistent touch height", async ({ page }) => {
    // Given: a rendered shared menu list in the showcase.
    const menu = page.locator('[data-component="MenuList"]');
    await menu.scrollIntoViewIfNeeded();
    // Then: each row has predictable geometry, with no compounded icon margin.
    for (const row of await menu.locator(".menu-list__item").all()) {
        // Measure one animation frame atomically rather than mixing translated frames.
        const { box, icon, label } = await row.evaluate((element) => ({
            box: element.getBoundingClientRect().toJSON(),
            icon: element.querySelector(".menu-list__item-icon")!.getBoundingClientRect().toJSON(),
            label: element
                .querySelector(".menu-list__item-label")!
                .getBoundingClientRect()
                .toJSON(),
        }));
        expect(box.height).toBeGreaterThanOrEqual(32);
        expect(Math.abs(label.x - icon.x - icon.width - 8)).toBeLessThan(1);
        expect(Math.abs(icon.y + icon.height / 2 - box.y - box.height / 2)).toBeLessThan(1);
    }
});

for (const width of [320, 1440]) {
    test(`API key table and creation dialog stay compact at ${width}px`, async ({ page }) => {
        // Given: representative active, expired and disabled key records.
        await page.route("**/config", (route) =>
            route.fulfill({
                json: {
                    ...config,
                    bootstrap_user: {
                        id: 1,
                        name: "Example",
                        email: "example@example.com",
                        role: "user",
                    },
                },
            }),
        );
        await page.route("**/api/v1/api-keys", (route) =>
            route.fulfill({
                json: {
                    items: [
                        {
                            id: 1,
                            name: "Production webhook",
                            key_prefix: "b4_demo",
                            created_at: "2026-01-01T00:00:00Z",
                            expires_at: null,
                            revoked_at: null,
                            request_count: 1234,
                            last_used_at: "2026-01-02T00:00:00Z",
                        },
                        {
                            id: 2,
                            name: "Expired integration",
                            key_prefix: "b4_old",
                            created_at: "2025-01-01T00:00:00Z",
                            expires_at: "2025-02-01T00:00:00Z",
                            revoked_at: null,
                            request_count: 12,
                            last_used_at: null,
                        },
                        {
                            id: 3,
                            name: "Disabled integration",
                            key_prefix: "b4_off",
                            created_at: "2024-01-01T00:00:00Z",
                            expires_at: null,
                            revoked_at: "2025-01-01T00:00:00Z",
                            request_count: 0,
                            last_used_at: null,
                        },
                    ],
                },
            }),
        );
        await page.setViewportSize({ width, height: 900 });
        await page.goto("/settings?section=developers");
        const table = page.getByRole("table");
        await expect(table.getByText("Production webhook")).toBeVisible();
        await expect(table.getByText("Expired", { exact: true })).toBeVisible();
        await expect(table.getByText("Inactive", { exact: true })).toBeVisible();
        await expect(table.getByRole("button", { name: "Delete Production webhook" })).toHaveCount(
            1,
        );
        // Then: only the table region scrolls horizontally on narrow screens.
        expect(
            await page.locator(".app-main").evaluate((e) => e.scrollWidth - e.clientWidth),
        ).toBeLessThanOrEqual(1);
        // When: opening creation, the compact dialog fits the viewport.
        await page.getByRole("button", { name: "Create API key", exact: true }).click();
        const panel = page.locator(".ui-modal__panel--compact");
        await expect(panel.getByLabel("API key name")).toBeVisible();
        const bounds = (await panel.boundingBox())!;
        expect(bounds.width).toBeLessThanOrEqual(360);
        expect(bounds.x).toBeGreaterThanOrEqual(0);
        expect(bounds.x + bounds.width).toBeLessThanOrEqual(width);
        const body = panel.locator(".ui-modal__body");
        const trigger = panel.locator(".developer-create-modal__dropdown button");
        const before = await body.evaluate((e) => ({
            height: e.clientHeight,
            scroll: e.scrollHeight,
        }));
        await trigger.click();
        const menu = page.getByRole("menu", { name: "Expiration" });
        await expect(menu).toBeVisible();
        // Opening the options must never enlarge the modal's scrollable body.
        expect(
            await body.evaluate((e) => ({ height: e.clientHeight, scroll: e.scrollHeight })),
        ).toEqual(before);
        expect(await menu.evaluate((e) => e.closest(".ui-modal__body"))).toBeNull();
        const menuBox = (await menu.boundingBox())!;
        const triggerBox = (await trigger.boundingBox())!;
        expect(Math.abs(menuBox.width - triggerBox.width)).toBeLessThan(1);
        expect(Math.abs(menuBox.y - triggerBox.y - triggerBox.height - 4)).toBeLessThan(1);
        const never = menu.getByRole("menuitem", { name: "No expiration" });
        expect(
            await never.evaluate((e) => {
                const r = e.getBoundingClientRect();
                return e.contains(document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2));
            }),
        ).toBe(true);
        await expect(menu.locator('[aria-current="true"]')).toHaveText("30 days");
        await never.click();
        await expect(page.getByRole("alert")).toContainText("never expires automatically");
        await expect(trigger).toBeFocused();
        await trigger.click();
        await expect(never).toHaveAttribute("aria-current", "true");
        await page.getByRole("menuitem", { name: "30 days", exact: true }).click();
        await expect(page.getByRole("alert")).toHaveCount(0);
        await expect(trigger).toHaveText("30 days");
        // A short viewport flips or bounds the menu; every option remains reachable.
        await page.setViewportSize({ width, height: 360 });
        await trigger.click();
        await expect(menu).toHaveAttribute("data-side", "top");
        const shortBox = (await menu.boundingBox())!;
        expect(shortBox.y).toBeGreaterThanOrEqual(8);
        expect(shortBox.y + shortBox.height).toBeLessThanOrEqual(352);
        await page.keyboard.press("Escape");
        await expect(menu).toHaveCount(0);
        await expect(panel).toBeVisible();
        await expect(trigger).toBeFocused();
        await trigger.click();
        // The upward menu can cover the header center on narrow screens.
        await panel.locator(".ui-modal__header").click({ position: { x: 8, y: 8 } });
        await expect(menu).toHaveCount(0);
    });
}

for (const width of [390, 1440]) {
    test(`dropdown follows its trigger at ${width}px`, async ({ page }) => {
        // Given: the settings language dropdown at mobile/desktop width.
        await page.setViewportSize({ width, height: 900 });
        await page.goto("/settings?section=general");
        const trigger = page.locator(".ui-dropdown__trigger");
        await trigger.hover();
        await expect(trigger).toHaveCSS("background-image", "none");
        await expect(trigger).toHaveCSS("background-color", "rgba(0, 0, 0, 0)");
        await trigger.click();
        // Then: the menu shares both horizontal edges and a 4px vertical gap.
        const button = (await trigger.boundingBox())!;
        const menu = (await page.getByRole("menu").boundingBox())!;
        expect(Math.abs(menu.x - button.x)).toBeLessThan(1);
        expect(Math.abs(menu.width - button.width)).toBeLessThan(1);
        expect(Math.abs(menu.y - button.y - button.height - 4)).toBeLessThan(1);
        await page.getByRole("menuitem", { name: "Korean" }).click();
        await expect(trigger).toContainText("한국어");
        await expect(page.getByRole("menu")).toHaveCount(0);
        await trigger.click();
        await expect(page.locator('.ui-dropdown__item[aria-current="true"]')).toHaveText("한국어");
    });
}

async function textContrast(control: Locator): Promise<number> {
    return control.evaluate((element) => {
        // Composite ancestor backgrounds, including translucent panel/input surfaces.
        const context = document.createElement("canvas").getContext("2d")!;
        function rgba(css: string): number[] {
            context.clearRect(0, 0, 1, 1);
            context.fillStyle = css;
            context.fillRect(0, 0, 1, 1);
            return Array.from(context.getImageData(0, 0, 1, 1).data);
        }
        function composite(top: number[], bottom: number[]): number[] {
            const alpha = top[3] / 255;
            return top
                .slice(0, 3)
                .map((channel, i) => channel * alpha + bottom[i] * (1 - alpha))
                .concat(255);
        }
        function luminance(color: number[]): number {
            const linear = color.slice(0, 3).map((channel) => {
                const value = channel / 255;
                return value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4;
            });
            return linear[0] * 0.2126 + linear[1] * 0.7152 + linear[2] * 0.0722;
        }
        const ancestors: Element[] = [];
        for (let node: Element | null = element; node; node = node.parentElement)
            ancestors.unshift(node);
        const background = ancestors.reduce(
            (color, node) => composite(rgba(getComputedStyle(node).backgroundColor), color),
            [255, 255, 255, 255],
        );
        const foreground = composite(rgba(getComputedStyle(element).color), background);
        const a = luminance(foreground);
        const b = luminance(background);
        return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
    });
}

async function expectReadableHover(control: Locator): Promise<void> {
    // The user-selected pastel brand fill uses white labels; this is a palette
    // regression check, not a WCAG AA claim. Ordinary text surfaces retain 4.5.
    const minimum = await control.evaluate((el) => {
        const style = getComputedStyle(el);
        return style.backgroundImage.includes("linear-gradient") &&
            style.color === "rgb(255, 255, 255)"
            ? 2.5
            : 4.5;
    });
    await expect(control).toBeVisible();
    // Selection can start a background transition before this helper is called.
    // Compare settled before/after states rather than a scheduler-dependent frame.
    await control.evaluate(async (element) => {
        await Promise.all(element.getAnimations().map((animation) => animation.finished));
    });
    expect(await textContrast(control)).toBeGreaterThanOrEqual(minimum);
    await control.hover();
    await control.evaluate(async (element) => {
        await Promise.all(element.getAnimations().map((animation) => animation.finished));
    });
    expect(await textContrast(control)).toBeGreaterThanOrEqual(minimum);
}

for (const colorScheme of ["light", "dark"] as const) {
    for (const mode of ["system", "explicit"] as const) {
        test(`shared actions and surfaces keep ${colorScheme} contrast in ${mode} mode`, async ({
            page,
        }, testInfo) => {
            // Given: both narrow system appearance and explicit desktop appearance.
            const width = mode === "system" ? 390 : 1440;
            await page.setViewportSize({ width, height: 1000 });
            await page.emulateMedia({
                colorScheme:
                    mode === "system" ? colorScheme : colorScheme === "dark" ? "light" : "dark",
            });
            await page.evaluate(
                (theme) => localStorage.setItem("blueprint4fastapi_theme", theme),
                mode === "system" ? "system" : colorScheme,
            );
            await page.reload();
            const sidebar = page.locator(".minimal-header__actions");
            const background = await page
                .locator("body")
                .evaluate((e) => getComputedStyle(e).backgroundColor);
            expect(await sidebar.evaluate((e) => getComputedStyle(e).backgroundColor)).not.toBe(
                background,
            );
            const active = page.locator('.showcase-category[aria-pressed="true"]');
            const inactive = page.locator('.showcase-category[aria-pressed="false"]').first();
            await expectReadableHover(active);
            await expectReadableHover(inactive);
            expect(await active.evaluate((e) => getComputedStyle(e).backgroundColor)).not.toBe(
                await inactive.evaluate((e) => getComputedStyle(e).backgroundColor),
            );
            await page.mouse.move(0, 0);
            await captureVisual(page, {
                path: testInfo.outputPath("surfaces.png"),
                fullPage: false,
            });
            await expectReadableHover(page.locator(".copy-field__button").first());

            // When: using the real shared API-key modal, including its disabled save state.
            await page.getByRole("button", { name: "Create API key", exact: true }).click();
            const dialog = page.getByRole("dialog");
            const cancel = dialog.getByRole("button", { name: "Cancel", exact: true });
            const save = dialog.getByRole("button", { name: "Save", exact: true });
            await expect(save).toBeDisabled();
            for (const action of [cancel, save]) {
                await expect(action).toHaveCSS("background-image", "none");
                await expect(action).toHaveCSS("background-color", "rgba(0, 0, 0, 0)");
            }
            const disabledBackground = await save.evaluate(
                (e) => getComputedStyle(e).backgroundColor,
            );
            await save.hover({ force: true });
            await expect(save).toHaveCSS("background-color", disabledBackground);
            await expectReadableHover(cancel);
            await captureVisual(page, {
                path: testInfo.outputPath("cancel-hover.png"),
                fullPage: false,
            });
            await dialog.getByRole("textbox").fill("Contrast fixture");
            await expectReadableHover(save);
            await save.click();
            await expectReadableHover(
                page.getByRole("dialog").getByRole("button", { name: "Close", exact: true }),
            );
            await page
                .getByRole("dialog")
                .getByRole("button", { name: "Close", exact: true })
                .click();
            await page.getByRole("button", { name: "Delete Showcase", exact: true }).click();
            // Then: danger and neutral actions also retain readable foreground/background pairs.
            await expectReadableHover(page.locator(".modal-button--danger"));
            await expectReadableHover(
                page.getByRole("dialog").getByRole("button", { name: "Cancel", exact: true }),
            );
            expect(
                await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
            ).toBe(true);
        });
    }
}

for (const width of [390, 1440]) {
    test(`SelectionCard is searchable, controlled and keyboard accessible at ${width}px`, async ({
        page,
    }, testInfo) => {
        // Given: a rendered catalogue example of the same control used by the category bar.
        await page.setViewportSize({ width, height: 900 });
        await page.getByRole("searchbox").fill("SelectionCard");
        const example = page.locator('[data-component="SelectionCard"]');
        const first = example.getByRole("button", { name: "Option one" });
        const second = example.getByRole("button", { name: "Option two" });
        const disabled = example.getByRole("button", { name: "Unavailable" });
        await expect(first).toHaveAttribute("aria-pressed", "true");
        await expect(second).toHaveAttribute("aria-pressed", "false");
        await expect(disabled).toBeDisabled();
        // When: selecting by keyboard, then by pointer.
        await second.focus();
        await page.keyboard.press("Enter");
        await expect(second).toHaveAttribute("aria-pressed", "true");
        await expect(first).toHaveAttribute("aria-pressed", "false");
        await first.click();
        // Then: selection stays consumer-owned and the sample fits without overflow.
        await expect(first).toHaveAttribute("aria-pressed", "true");
        await expect(second).toHaveAttribute("aria-pressed", "false");
        await expectReadableHover(first);
        await expectReadableHover(second);
        expect(await example.evaluate((e) => e.scrollWidth <= e.clientWidth)).toBe(true);
        await captureVisual(page, {
            path: testInfo.outputPath("selection-card.png"),
            fullPage: false,
        });
    });
}

for (const width of [390, 1440]) {
    for (const colorScheme of ["light", "dark"] as const) {
        test(`ToastCard appears above the page and expires in ${colorScheme} at ${width}px`, async ({
            page,
        }, testInfo) => {
            // Given: the actual searchable toast demo in either theme.
            await page.setViewportSize({ width, height: 900 });
            await page.emulateMedia({ colorScheme });
            await page.getByRole("searchbox").fill("ToastCard");
            const trigger = page.getByRole("button", { name: "Show toast", exact: true });
            await expect(page.locator(".ui-toast-card")).toHaveCount(0);
            // When: the local example triggers an actual timed viewport toast.
            await trigger.click();
            const toast = page.locator(".ui-toast-card");
            await expect(toast).toHaveCSS("border-width", "0px");
            await expect(toast).toHaveText("Your changes have been saved.");
            await toast.evaluate(async (element) => {
                await Promise.all(element.getAnimations().map((animation) => animation.finished));
            });
            const box = (await toast.boundingBox())!;
            expect(Math.abs(box.x + box.width / 2 - width / 2)).toBeLessThan(1);
            expect(box.y).toBeGreaterThanOrEqual(16);
            expect(box.y).toBeLessThan(24);
            expect(box.width).toBeLessThanOrEqual(width - 32);
            await expect(toast).toHaveCSS("border-radius", "10px");
            expect(await toast.evaluate((el) => getComputedStyle(el, "::after").width)).toBe(
                "13px",
            );
            expect(await textContrast(toast)).toBeGreaterThanOrEqual(4.5);
            await expect(page.locator(".ui-toast-layer")).toHaveCSS("pointer-events", "none");
            await expect(trigger).toBeFocused();
            await captureVisual(page, {
                path: testInfo.outputPath("minimal-toast.png"),
                fullPage: false,
            });
            // Then: it disappears automatically without trapping or moving focus.
            await expect(toast).toHaveCount(0, { timeout: 4500 });
            await expect(trigger).toBeFocused();
        });
    }
}

test("ToastCard replays without stacking and respects reduced motion", async ({ page }) => {
    // Given: reduced motion and a searchable local demo.
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.getByRole("searchbox").fill("ToastCard");
    const trigger = page.getByRole("button", { name: "Show toast", exact: true });
    // When: triggering twice.
    await trigger.click();
    await trigger.click();
    await expect(page.locator(".ui-toast-card")).toHaveCount(1);
    await expect(page.locator(".ui-toast-card")).toHaveCSS("animation-name", "none");
    // Then: leaving the example removes the portal and pending lifecycle.
    await page.getByRole("searchbox").fill("SelectionCard");
    await expect(page.locator(".ui-toast-card")).toHaveCount(0);
});

for (const width of [390, 1440]) {
    for (const theme of ["light", "dark"] as const) {
        test(`compact action menu showcase ${theme} at ${width}px`, async ({ page }, info) => {
            await page.setViewportSize({ width, height: 800 });
            await page.emulateMedia({ colorScheme: theme });
            await page.evaluate(() => localStorage.setItem("b4a_language", "ko"));
            await page.reload();
            await page.getByRole("searchbox").fill("DropdownMenu actions");
            const example = page.locator('[data-component="DropdownMenu actions"]');
            const trigger = example.getByRole("button", { name: "결제수단 관리" });
            await trigger.click();
            const menu = page.getByRole("menu", { name: "결제수단 관리" });
            const remove = menu.getByRole("menuitem", { name: "삭제", exact: true });
            await expect(remove).toHaveClass(/ui-dropdown__item--danger/);
            await expect(remove.locator("svg")).toBeVisible();
            const bounds = (await menu.boundingBox())!;
            const anchor = (await trigger.boundingBox())!;
            expect(
                Math.abs(bounds.x - Math.max(8, Math.min(anchor.x, width - bounds.width - 8))),
            ).toBeLessThan(1);
            await expect(remove).toHaveCSS(
                "color",
                theme === "dark" ? "rgb(255, 92, 77)" : "rgb(217, 45, 32)",
            );
            expect(bounds.width).toBeGreaterThanOrEqual(160);
            expect(bounds.x).toBeGreaterThanOrEqual(8);
            expect(bounds.x + bounds.width).toBeLessThanOrEqual(width - 8);
            expect(bounds.y + bounds.height).toBeLessThanOrEqual(792);
            await captureVisual(page, { path: info.outputPath("action-menu.png"), fullPage: true });
            await page.keyboard.press("Escape");
            await expect(menu).toHaveCount(0);
            await expect(trigger).toBeFocused();
            await trigger.click();
            await remove.click();
            await expect(menu).toHaveCount(0);
            await expect(page.locator(".ui-toast-layer")).toContainText("결제수단을 삭제했습니다.");
        });
    }
}

for (const width of [390, 1440]) {
    for (const theme of ["light", "dark"] as const) {
        test(`text section actions and retry feedback ${theme} at ${width}px`, async ({
            page,
        }, info) => {
            // Given: shared section actions in both themes and viewport sizes.
            await page.setViewportSize({ width, height: 900 });
            await page.emulateMedia({ colorScheme: theme });
            await page.getByRole("searchbox").fill("Button (text section actions)");
            const example = page.locator('[data-component="Button (text section actions)"]');
            const action = example.getByRole("button", { name: "View all" });
            await expect(action).toHaveCSS("background-color", "rgba(0, 0, 0, 0)");
            await expect(example.locator("button:disabled")).toHaveCount(2);
            const titleBox = (await example
                .getByRole("heading", { name: "Transactions" })
                .boundingBox())!;
            const actionBox = (await action.boundingBox())!;
            expect(actionBox.x - titleBox.x - titleBox.width).toBeLessThanOrEqual(16);
            // When: keyboard focus and hover expose an unmistakable text action.
            await action.focus();
            await expect(action).toHaveCSS("outline-style", "solid");
            await action.hover();
            await expect(action).toHaveCSS("text-decoration-line", "none");
            await captureVisual(page, {
                path: info.outputPath("text-actions.png"),
                fullPage: true,
            });
            await action.click();
            await expect(page.locator(".ui-toast-layer")).toBeVisible();
            // Then: the retry example keeps its action inside the alert boundary.
            await page.getByRole("searchbox").fill("StatusCard (retry action)");
            const alert = page
                .locator('[data-component="StatusCard (retry action)"]')
                .getByRole("alert");
            const retry = alert.getByRole("button", { name: "Try again" });
            await expect(retry).toBeVisible();
            const bounds = (await alert.boundingBox())!;
            const buttonBox = (await retry.boundingBox())!;
            expect(buttonBox.x).toBeGreaterThanOrEqual(bounds.x);
            expect(buttonBox.x + buttonBox.width).toBeLessThanOrEqual(bounds.x + bounds.width);
            expect(
                await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
            ).toBe(true);
            await captureVisual(page, {
                path: info.outputPath("retry-feedback.png"),
                fullPage: true,
            });
        });
    }
}

for (const colorScheme of ["light", "dark"] as const) {
    test(`compact SegmentedControl supports keyboard selection in ${colorScheme}`, async ({
        page,
    }, info) => {
        await page.emulateMedia({ colorScheme });
        await page.getByRole("searchbox").fill("SegmentedControl");
        const example = page.locator('[data-component="SegmentedControl"]');
        const active = example.getByRole("group").first();
        const dollar = active.getByRole("button", { name: "Dollar", exact: true });
        const won = active.getByRole("button", { name: "Won", exact: true });
        await expect(dollar).toHaveText("$");
        await expect(won).toHaveText("₩");
        await expect(won).toHaveAttribute("aria-pressed", "true");
        await dollar.focus();
        await page.keyboard.press("Enter");
        await expect(dollar).toHaveAttribute("aria-pressed", "true");
        await expect(won).toHaveAttribute("aria-pressed", "false");
        await expect(example.getByRole("group").last().getByRole("button").first()).toBeDisabled();
        expect((await active.boundingBox())!.width).toBeLessThan(100);
        // DOMRect subtraction can add floating error; compare at 0.01 CSS px precision.
        expect(Math.round((await dollar.boundingBox())!.height * 100) / 100).toBeLessThanOrEqual(
            32,
        );
        await expectReadableHover(dollar);
        await expectReadableHover(won);
        await captureVisual(page, { path: info.outputPath("segmented-control.png") });
    });
}

test("keyboard cards customize, dismiss on blur and persist unrestricted shortcuts", async ({
    page,
}) => {
    let account = {
        id: 41,
        email: "keys@example.com",
        name: "Keys",
        role: "user",
        is_verified: true,
        created_at: "2026-01-01T00:00:00Z",
        keyboard_shortcuts: null as null | { toggleSidebar: string[]; openSettings: string[] },
    };
    await page.route("**/config", (route) =>
        route.fulfill({
            json: { ...config, bootstrap_user: account, bootstrap_access_token: "bootstrap" },
        }),
    );
    await page.route("**/api/v1/auth/me", async (route) => {
        if (route.request().method() === "PATCH")
            account = { ...account, ...route.request().postDataJSON() };
        await route.fulfill({ json: account });
    });
    await page.goto("/settings?section=keyboard");
    await expect(page.getByRole("heading", { name: "Keyboard", exact: true })).toBeVisible();
    const modifier = await page.evaluate(() =>
        /Mac/.test(navigator.userAgent) ? "Meta" : "Control",
    );
    const rows = page.locator(".settings-row");
    await expect(page.getByRole("button", { name: "Toggle menu", exact: true })).toHaveCount(0);
    const profile = page.getByRole("button", { name: "Open profile", exact: true });
    await profile.click();
    await page.getByRole("textbox", { name: "Open profile", exact: true }).press(`${modifier}+,`);
    await expect(page.locator(".ui-toast-card")).toContainText("already uses");
    await expect(rows.locator("[role=alert]")).toHaveCount(0);
    await page.getByRole("heading", { name: "Keyboard", exact: true }).click();
    await expect(page.getByRole("textbox", { name: "Open profile", exact: true })).toHaveCount(0);
    await profile.click();
    await page.getByRole("textbox", { name: "Open profile", exact: true }).press("p");
    await expect(page.getByRole("textbox", { name: "Open profile", exact: true })).toHaveCount(0);
    expect(
        (account.keyboard_shortcuts as unknown as { openProfile: string[] })?.openProfile,
    ).toEqual(["p"]);
    await page.reload();
    await expect(profile.locator("kbd")).toContainText("P");
    await page.keyboard.press("p");
    await expect(page).toHaveURL(/\/profile$/);
    await expect(page.locator(".profile-menu__dropdown")).toHaveCount(0);
    await page.goto("/settings?section=keyboard");
    await page.getByRole("button", { name: "Restore defaults" }).click();
    await expect.poll(() => account.keyboard_shortcuts).toBeNull();
    await page.reload();
    await expect(page.locator(".profile-menu__trigger")).not.toHaveAttribute("aria-keyshortcuts");
    await page.keyboard.press(`${modifier}+b`);
    await expect(page.locator(".profile-menu__dropdown")).toHaveCount(0);
});

for (const width of [320, 390, 1440])
    test(`minimal header and popover stay contained ${width}`, async ({ page }) => {
        await page.setViewportSize({ width, height: 900 });
        await expect(page.locator(".app-sidebar")).toHaveCount(0);
        await expect(page.locator(".app-header--minimal")).toHaveCSS(
            "background-color",
            "rgba(0, 0, 0, 0)",
        );
        const links = page.locator(".minimal-header__resource");
        await expect(links).toHaveCount(3);
        for (const link of await links.all()) {
            await expect(link).toBeVisible();
            await link.hover();
            await expect(page.getByRole("tooltip")).toHaveText(
                (await link.getAttribute("aria-label"))!,
            );
            await page.keyboard.press("Escape");
        }
        const trigger = page.locator(".profile-menu__trigger");
        await trigger.click();
        const menu = page.getByRole("dialog", { name: "Profile menu" });
        await expect(menu).toBeVisible();
        const box = (await menu.boundingBox())!;
        expect(box.x).toBeGreaterThanOrEqual(0);
        expect(box.x + box.width).toBeLessThanOrEqual(width);
        expect(box.y).toBeGreaterThanOrEqual(0);
        await page.keyboard.press("Escape");
        await expect(trigger).toBeFocused();
        await page.goto("/settings?section=appearance");
        await expect(page.locator(".layout-option")).toHaveCount(0);
        const selector = page.locator(".theme-preview-selector");
        await selector.getByRole("button", { name: "Dark mode", exact: true }).click();
        await page.reload();
        await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
        expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(
            true,
        );
    });
