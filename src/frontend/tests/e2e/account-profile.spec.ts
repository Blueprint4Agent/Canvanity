import { captureVisual } from "../fixtures/visual";
import { expect, test, type Page } from "../fixtures/browser";

async function setup(page: Page, emailEnabled = true) {
    let user = {
        id: 7,
        name: "Profile User",
        email: "profile@example.com",
        role: "user",
        is_verified: true,
        created_at: "2026-01-15T12:00:00Z",
        has_password: true,
        oauth_providers: ["google"],
        bio: "Building useful things, one day at a time.",
        location: "KR:11",
        profile_image_url: null,
    };
    const stats = { writes: 0, reads: 0, failSave: false };
    await page.addInitScript(() => {
        sessionStorage.setItem("template_access_token", "profile-token");
        localStorage.setItem("b4a_language", "en");
    });
    await page.route("**/config", (route) =>
        route.fulfill({
            json: {
                app_mode: "development",
                api_base_path: "/api/v1",
                frontend_base_path: "",
                login_enabled: true,
                email_enabled: emailEnabled,
                oauth_enabled: true,
                oauth_providers: ["google"],
                billing_enabled: true,
            },
        }),
    );
    await page.route("**/api/v1/auth/me", (route) => {
        if (route.request().method() === "PATCH") {
            stats.writes++;
            if (stats.failSave)
                return route.fulfill({
                    status: 503,
                    json: {
                        detail: { error: "PROFILE_UPDATE_FAILED", message: "Profile save failed" },
                    },
                });
            user = { ...user, ...route.request().postDataJSON() };
        }
        return route.fulfill({ json: user });
    });
    await page.route("**/api/v1/billing/subscription", (route) => {
        stats.reads++;
        return route.fulfill({
            json: { plan: "pro_monthly", status: "active", has_subscription: true },
        });
    });
    return stats;
}

for (const width of [390, 1440])
    for (const theme of ["light", "dark"] as const) {
        test(`personal profile and account use clean ${theme} layouts at ${width}px`, async ({
            page,
        }, info) => {
            // Given: a private profile and a real server snapshot shape for the current plan.
            const stats = await setup(page);
            await page.setViewportSize({ width, height: 1000 });
            await page.emulateMedia({ colorScheme: theme });
            await page.goto("/profile");
            await expect(page.getByRole("heading", { name: "Profile User" })).toBeVisible();
            await expect(page.locator(".personal-profile__details")).toContainText("Pro");
            await expect(page.locator(".personal-profile__details")).toContainText("Seoul");
            await expect(page.locator(".app-main")).toHaveCSS(
                "background-image",
                /linear-gradient/,
            );
            for (const trigger of await page
                .locator(".profile-edit-trigger, .editable-avatar__trigger")
                .all()) {
                await expect(trigger).toHaveCSS("background-color", "rgba(0, 0, 0, 0)");
                await expect(trigger).toHaveCSS("background-image", "none");
            }
            const edit = page.locator(".editable-avatar__edit");
            await page.getByRole("button", { name: "Choose photo" }).focus();
            await expect(edit).toHaveCSS("opacity", "1");
            expect(
                await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
            ).toBe(true);
            await captureVisual(page, { path: info.outputPath("profile.png"), fullPage: true });
            // When: navigation happens inside the app, it reuses the subscription owner.
            await page.locator(".profile-menu__trigger").click();
            await page.getByRole("link", { name: "Settings", exact: true }).click();
            await expect(page.getByRole("heading", { name: "Account", exact: true })).toBeVisible();
            await expect(page.getByRole("button", { name: "Go to profile" })).toBeVisible();
            await expect(
                page.locator(".settings-row").filter({ hasText: "Current plan" }),
            ).toContainText("Pro");
            await expect(page.locator('input[type="password"]')).toHaveCount(0);
            await expect(
                page.locator('.app-sidebar a[href="/settings?section=profile"]'),
            ).toHaveCount(0);
            await expect(page.locator(".settings-content-card")).toHaveCSS("opacity", "1");
            const geometry = () =>
                page.locator(".settings-content-card").evaluate((shell) => {
                    const header = shell.querySelector("header")!;
                    const row = shell.querySelector(".settings-row")!;
                    const r = row.getBoundingClientRect();
                    const s = getComputedStyle(row);
                    return {
                        gap:
                            Math.round((r.top - header.getBoundingClientRect().bottom) * 1000) /
                            1000,
                        width: r.width,
                        padding: s.padding,
                        radius: s.borderRadius,
                        background: s.background,
                    };
                });
            const account = await geometry();
            await captureVisual(page, { path: info.outputPath("account.png"), fullPage: true });
            const modalGeometry = () =>
                page.getByRole("dialog").evaluate((dialog) => {
                    const code = dialog.querySelector(".account-deletion-code-row")!;
                    const recipient = dialog.querySelector(".account-deletion-recipient")!;
                    const style = getComputedStyle(recipient);
                    return {
                        codeWidth: code.getBoundingClientRect().width,
                        recipientWidth: recipient.getBoundingClientRect().width,
                        padding: style.padding,
                        border: style.borderRadius,
                    };
                });
            await page.getByRole("button", { name: "Change password", exact: true }).click();
            const passwordGeometry = await modalGeometry();
            await captureVisual(page, {
                path: info.outputPath("password-dialog.png"),
                fullPage: true,
            });
            await page
                .getByRole("dialog")
                .getByRole("button", { name: "Cancel", exact: true })
                .click();
            const remove = page.getByRole("button", { name: "Delete account", exact: true });
            await remove.hover();
            await expect(remove).toHaveCSS("background-color", "rgba(0, 0, 0, 0)");
            await remove.click();
            expect(await modalGeometry()).toEqual(passwordGeometry);
            await page
                .getByRole("dialog")
                .getByRole("button", { name: "Cancel", exact: true })
                .click();
            expect(stats.reads).toBe(1);
            // Then: account uses the exact General row/header geometry and surfaces.
            await page.goto("/settings?section=general");
            await expect(page.locator(".settings-content-card")).toHaveCSS("opacity", "1");
            expect(await geometry()).toEqual(account);
            await captureVisual(page, { path: info.outputPath("general.png"), fullPage: true });
        });
    }

test("account rows open from their labels and leave disabled actions alone", async ({ page }) => {
    // Given: email is disabled, so password changes are unavailable.
    await setup(page, false);
    await page.goto("/settings?section=account");
    const row = (name: string) =>
        page
            .locator(".settings-row")
            .filter({ has: page.getByRole("button", { name, exact: true }) });
    // When: the pointer is on the label side, away from the arrow.
    const label = { position: { x: 15, y: 32 } };
    await row("Change password").click(label);
    await expect(page.getByRole("dialog")).toHaveCount(0);
    // Then: enabled rows navigate without highlighting the arrow background.
    await row("Go to profile").hover(label);
    await expect(row("Go to profile").getByRole("button")).toHaveCSS(
        "background-color",
        "rgba(0, 0, 0, 0)",
    );
    await row("Go to profile").click(label);
    await expect(page).toHaveURL(/\/profile$/);
    await page.goBack();
    await row("Manage plan").click(label);
    await expect(page).toHaveURL(/section=billing/);
});

test("profile edit saves once, synchronizes sidebar, keeps failed drafts and survives reload", async ({
    page,
}) => {
    const stats = await setup(page);
    await page.goto("/profile");
    await page.getByRole("button", { name: "Edit profile" }).click();
    const dialog = page.getByRole("dialog", { name: "Edit profile" });
    await dialog.getByLabel("Name", { exact: true }).fill("Updated Profile");
    await dialog.getByLabel("Bio", { exact: true }).fill("A new bio\nwith two lines.");
    await dialog.getByRole("button", { name: /City \/ region/ }).click();
    await page.getByRole("menuitem", { name: "Busan-gwangyeoksi", exact: true }).click();
    expect(stats.writes).toBe(0);
    await dialog.getByRole("button", { name: "Save", exact: true }).click();
    await expect(dialog).toHaveCount(0);
    await expect(page.getByRole("heading", { name: "Updated Profile" })).toBeVisible();
    await page.locator(".profile-menu__trigger").click();
    await expect(page.locator(".profile-menu__dropdown")).toContainText("Updated Profile");
    await page.keyboard.press("Escape");
    expect(stats.writes).toBe(1);
    await page.reload();
    await expect(page.locator(".personal-profile__bio")).toContainText("with two lines");
    stats.failSave = true;
    await page.getByRole("button", { name: "Edit profile" }).click();
    await dialog.getByLabel("Name", { exact: true }).fill("Unsaved");
    await dialog.getByRole("button", { name: "Save", exact: true }).click();
    await expect(dialog).toBeVisible();
    await expect(dialog.getByLabel("Name", { exact: true })).toHaveValue("Unsaved");
    await expect(page.getByRole("heading", { name: "Updated Profile" })).toBeVisible();
});

test("password modal requires emailed code, validates confirmation and clears on success", async ({
    page,
}, info) => {
    await setup(page);
    let sends = 0,
        saves = 0;
    await page.route("**/api/v1/auth/me/password/code", (route) => {
        sends++;
        return route.fulfill({ json: { expires_in: 600, retry_after: 30 } });
    });
    await page.route("**/api/v1/auth/me/password/code/verify", (route) =>
        route.fulfill({ json: { message: "Code verified." } }),
    );
    await page.route("**/api/v1/auth/me/password", (route) => {
        saves++;
        expect(route.request().postDataJSON()).toEqual({
            code: "123456",
            password: "NewPassword123!",
        });
        return route.fulfill({ json: { message: "Password changed." } });
    });
    await page.goto("/settings?section=account");
    await expect(page.locator('input[type="password"]')).toHaveCount(0);
    await page.getByRole("button", { name: "Change password" }).click();
    const dialog = page.getByRole("dialog", { name: "Change password" });
    await expect(dialog.getByRole("button", { name: "Change password" })).toBeDisabled();
    await dialog.getByRole("button", { name: "Send code" }).click();
    await expect(dialog.getByRole("button", { name: /Resend code \(\d+s\)/ })).toBeDisabled();
    await dialog.getByLabel("6-digit verification code").fill("123456");
    await dialog.getByRole("button", { name: "Verify code", exact: true }).click();
    await expect(dialog.getByRole("button", { name: "Verified", exact: true })).toBeDisabled();
    await dialog.getByLabel("New password", { exact: true }).fill("NewPassword123!");
    await expect(dialog.locator(".validation-card").first()).toHaveClass(/validation-card--ok/);
    await dialog.getByLabel("Confirm new password", { exact: true }).fill("Wrong123!");
    await expect(dialog.locator(".validation-card").last()).toHaveClass(/validation-card--no/);
    await expect(dialog.getByRole("button", { name: "Change password" })).toBeDisabled();
    await dialog.getByLabel("Confirm new password", { exact: true }).fill("NewPassword123!");
    await expect(dialog.locator(".validation-card").last()).toHaveClass(/validation-card--ok/);
    await captureVisual(page, { path: info.outputPath("password-modal.png"), fullPage: true });
    await dialog.getByRole("button", { name: "Change password" }).click();
    await expect(dialog).toHaveCount(0);
    expect(sends).toBe(1);
    expect(saves).toBe(1);
});

test("disabled email blocks password and deletion but keeps profile navigation", async ({
    page,
}) => {
    await setup(page, false);
    await page.goto("/settings?section=account");
    await expect(page.getByRole("button", { name: "Change password" })).toBeDisabled();
    await expect(page.getByRole("button", { name: "Delete account", exact: true })).toBeDisabled();
    await page.getByRole("button", { name: "Go to profile", exact: true }).click();
    await expect(page).toHaveURL(/\/profile$/);
});

test("profile bio enforces 100 characters, expands naturally and preserves sidebar state", async ({
    page,
}, info) => {
    // Given: the expanded app sidebar and a short saved bio.
    await setup(page);
    await page.goto("/home");
    await page.getByRole("link", { name: "My Canvas", exact: true }).click();
    await page.getByRole("link", { name: "Edit profile", exact: true }).click();
    await expect(page).toHaveURL(/\/profile$/);
    await expect(page.locator(".app-sidebar")).toHaveCount(0);
    const before = (await page.locator(".personal-profile__bio").boundingBox())!.height;
    await page.getByRole("button", { name: "Edit profile" }).click();
    const dialog = page.getByRole("dialog", { name: "Edit profile" });
    const bio = dialog.getByRole("textbox", { name: "Bio", exact: true });
    // When: a longer draft is entered, the counter and client limit agree.
    await bio.fill("x".repeat(101));
    await expect(bio).toHaveValue("x".repeat(100));
    await expect(dialog.getByText("100/100", { exact: true })).toBeVisible();
    const text = Array.from({ length: 10 }, () => "Hello").join("\n");
    await bio.fill(text);
    const add = dialog.getByRole("button", { name: "Add photo" });
    await expect(add).toHaveClass(/ui-button/);
    await expect(add).toHaveCSS("border-radius", "8px");
    await expect(dialog.getByRole("button", { name: "Remove photo" })).toBeDisabled();
    await captureVisual(page, { path: info.outputPath("profile-editor.png"), fullPage: true });
    await dialog.getByRole("button", { name: "Save", exact: true }).click();
    await expect(dialog).toHaveCount(0);
    // Then: every line remains visible without a fixed-height clamp.
    const body = page.locator(".personal-profile__bio");
    await expect(body).toHaveText(text);
    expect((await body.boundingBox())!.height).toBeGreaterThan(before * 3);
    expect(await body.evaluate((el) => el.scrollHeight <= el.clientHeight)).toBe(true);
});

test("name bio and country-region can be edited in place without opening a modal", async ({
    page,
}, info) => {
    const stats = await setup(page);
    await page.goto("/profile");
    await page.getByRole("button", { name: "Profile User", exact: true }).click();
    const nameForm = page.locator(".profile-inline-form--name");
    await expect(nameForm.getByRole("textbox", { name: "Name" })).toBeFocused();
    await nameForm.getByRole("textbox", { name: "Name" }).fill("Inline Name");
    await nameForm.getByRole("button", { name: "Save", exact: true }).click();
    await expect(page.getByRole("heading", { name: "Inline Name" })).toBeVisible();
    await page
        .getByRole("button", { name: "Building useful things, one day at a time.", exact: true })
        .click();
    const bioForm = page.locator(".profile-inline-form--bio");
    await bioForm.getByRole("textbox", { name: "Bio" }).fill("A calm workspace.\nMade with care.");
    await expect(bioForm.getByText("33/100", { exact: true })).toBeVisible();
    await captureVisual(page, { path: info.outputPath("inline-bio.png"), fullPage: true });
    await bioForm.getByRole("button", { name: "Save", exact: true }).click();
    await page.getByRole("button", { name: /Seoul-teukbyeolsi/ }).click();
    const locationForm = page.locator(".personal-profile__details .profile-inline-form");
    await locationForm.getByRole("button", { name: /Country:/ }).click();
    await page.getByRole("menuitem", { name: "United States", exact: true }).click();
    await expect(locationForm.getByRole("button", { name: "Save", exact: true })).toBeDisabled();
    await locationForm.getByRole("button", { name: /City \/ region/ }).click();
    await page.getByRole("menuitem", { name: "California", exact: true }).click();
    await locationForm.getByRole("button", { name: "Save", exact: true }).click();
    await expect(page.locator(".personal-profile__details")).toContainText(
        "California, United States",
    );
    await expect(page.getByRole("dialog")).toHaveCount(0);
    expect(stats.writes).toBe(3);
    await page.locator(".profile-menu__trigger").click();
    await page.getByRole("link", { name: "Settings", exact: true }).click();
    await expect(
        page
            .locator(".settings-row")
            .filter({ has: page.getByRole("heading", { name: "Name", exact: true }) }),
    ).toContainText("Inline Name");
});

test("compact inline edits preserve metadata geometry and account names share the profile owner", async ({
    page,
}, info) => {
    await setup(page);
    await page.goto("/profile");
    await page.locator(".personal-profile").evaluate(async (node) => {
        await Promise.all(node.getAnimations().map((animation) => animation.finished));
    });
    const strip = page.locator(".personal-profile__details");
    const before = (await strip.boundingBox())!.y;
    await page.getByRole("button", { name: "Profile User", exact: true }).click();
    expect(Math.abs((await strip.boundingBox())!.y - before)).toBeLessThanOrEqual(2);
    const nameInput = page.locator(".profile-inline-form--name input");
    const nameWidth = (await nameInput.boundingBox())!.width;
    await nameInput.fill("Profile User                    ");
    expect((await nameInput.boundingBox())!.width).toBe(nameWidth);
    await captureVisual(page, { path: info.outputPath("compact-name.png"), fullPage: true });
    await page
        .locator(".profile-inline-form--name")
        .getByRole("button", { name: "Cancel", exact: true })
        .click();
    await page
        .getByRole("button", { name: "Building useful things, one day at a time.", exact: true })
        .click();
    await expect(page.locator(".profile-inline-form--bio textarea")).toHaveCSS("height", "96px");
    await page.locator(".profile-inline-form--bio textarea").fill("Introduction" + " ".repeat(80));
    await expect(page.locator(".profile-inline-form--bio textarea")).toHaveCSS("height", "96px");
    await captureVisual(page, { path: info.outputPath("compact-bio.png"), fullPage: true });
    await page
        .locator(".profile-inline-form--bio")
        .getByRole("button", { name: "Cancel", exact: true })
        .click();
    const height = (await strip.boundingBox())!.height;
    await page.getByRole("button", { name: /Seoul-teukbyeolsi/ }).click();
    expect((await strip.boundingBox())!.height).toBe(height);
    await captureVisual(page, { path: info.outputPath("location-popover.png"), fullPage: true });
    await page
        .locator(".profile-location-popover")
        .getByRole("button", { name: "Cancel", exact: true })
        .click();
    await page.locator(".profile-menu__trigger").click();
    await page.getByRole("link", { name: "Settings", exact: true }).click();
    const edit = page.getByRole("button", { name: "Edit name", exact: true });
    await expect(edit).toHaveCSS("border-radius", "6px");
    await expect(page.getByRole("button", { name: "Change password", exact: true })).toHaveCSS(
        "border-radius",
        "6px",
    );
    await edit.click();
    const form = page.locator(".account-name-form");
    await form.getByRole("textbox", { name: "Name", exact: true }).fill("Account Name");
    await form.getByRole("button", { name: "Save", exact: true }).click();
    await expect(form).toHaveCount(0);
    await page.getByRole("button", { name: "Go to profile", exact: true }).click();
    await expect(page.getByRole("heading", { name: "Account Name" })).toBeVisible();
});

for (const width of [390, 1440])
    test(`country options scroll internally without enlarging the page at ${width}px`, async ({
        page,
    }) => {
        await setup(page);
        await page.setViewportSize({ width, height: 900 });
        await page.goto("/profile");
        await page.getByRole("button", { name: /Seoul-teukbyeolsi/ }).click();
        const height = await page.evaluate(() => document.documentElement.scrollHeight);
        await page.getByRole("button", { name: /Country:/ }).click();
        const menu = page.getByRole("menu", { name: "Country", exact: true });
        await expect(menu).toHaveCSS("overflow-y", "auto");
        expect(await menu.evaluate((el) => el.scrollHeight > el.clientHeight)).toBe(true);
        expect((await menu.boundingBox())!.height).toBeLessThanOrEqual(288);
        expect(await page.evaluate(() => document.documentElement.scrollHeight)).toBe(height);
        await menu.hover();
        await page.mouse.wheel(0, 500);
        await expect.poll(() => menu.evaluate((el) => el.scrollTop)).toBeGreaterThan(0);
        expect(await page.evaluate(() => document.documentElement.scrollHeight)).toBe(height);
    });

test("My Canvas and profile stay separate with account and dropdown profile links", async ({
    page,
}) => {
    await setup(page);
    await page.goto("/settings?section=account");
    await expect(page.getByRole("button", { name: "Go to profile" })).toBeVisible();
    await page.locator(".profile-menu__trigger").click();
    await expect(page.locator('.profile-menu__dropdown a[href="/profile"]')).toHaveCount(1);
    await page.keyboard.press("Escape");
    await page.getByRole("button", { name: "Go to profile", exact: true }).click();
    await expect(page.locator(".section-navigation")).toHaveCount(0);
    await page.getByRole("link", { name: "My Canvas", exact: true }).click();
    await page.getByRole("link", { name: "Edit profile", exact: true }).click();
    await expect(page).toHaveURL(/\/profile$/);
    await expect(page.locator(".section-navigation")).toHaveCount(0);
    await page.reload();
    await expect(page.getByRole("heading", { name: "Profile User" })).toBeVisible();
    await expect(page.locator(".section-navigation")).toHaveCount(0);
});

test("code request errors stay beside the verification input above password fields", async ({
    page,
}) => {
    await setup(page);
    await page.route("**/api/v1/auth/me/password/code", (route) =>
        route.fulfill({
            status: 429,
            json: {
                detail: {
                    error: "PASSWORD_CHANGE_CODE_THROTTLED",
                    details: { remaining_seconds: 30 },
                },
            },
        }),
    );
    await page.goto("/settings?section=account");
    await page.getByRole("button", { name: "Change password", exact: true }).click();
    const dialog = page.getByRole("dialog");
    await dialog.getByRole("button", { name: "Send code", exact: true }).click();
    const feedback = dialog.locator(".account-verification-feedback");
    await expect(feedback).toBeVisible();
    expect((await feedback.boundingBox())!.y).toBeGreaterThan(
        (await dialog.locator(".account-deletion-code-row").boundingBox())!.y,
    );
    expect((await feedback.boundingBox())!.y).toBeLessThan(
        (await dialog.getByLabel("New password", { exact: true }).boundingBox())!.y,
    );
});

test("deletion verifies codes separately and resending resets confirmation after 30 seconds", async ({
    page,
}) => {
    await setup(page);
    await page.clock.install();
    let deletes = 0;
    await page.route("**/api/v1/auth/me/deletion-code", (route) =>
        route.fulfill({ json: { expires_in: 600, retry_after: 30 } }),
    );
    await page.route("**/api/v1/auth/me/deletion-code/verify", (route) =>
        route.fulfill({ json: { message: "Code verified." } }),
    );
    await page.goto("/settings?section=account");
    await page.getByRole("button", { name: "Delete account", exact: true }).click();
    const dialog = page.getByRole("dialog");
    const action = dialog.getByRole("button", { name: "Delete account", exact: true });
    await dialog.getByRole("button", { name: "Send code", exact: true }).click();
    await dialog.getByLabel("6-digit verification code").fill("123456");
    await expect(action).toBeDisabled();
    await dialog.getByRole("button", { name: "Verify code", exact: true }).click();
    await expect(action).toBeEnabled();
    await expect(dialog.getByRole("button", { name: /Resend code/ })).toBeDisabled();
    await page.clock.setFixedTime((await page.evaluate(() => Date.now())) + 31000);
    await page.clock.runFor(1000);
    await dialog.getByRole("button", { name: "Resend code", exact: true }).click();
    await expect(action).toBeDisabled();
    await expect(dialog.getByLabel("6-digit verification code")).toHaveValue("");
    await dialog.getByLabel("6-digit verification code").fill("654321");
    await dialog.getByRole("button", { name: "Verify code", exact: true }).click();
    await expect(action).toBeEnabled();
    await page.route("**/api/v1/auth/me", (route) => {
        if (route.request().method() === "DELETE") {
            deletes++;
            return route.fulfill({ status: 204 });
        }
        return route.fallback();
    });
    await action.click();
    await expect.poll(() => deletes).toBe(1);
});

test("profile shortcut preserves navigation and does not fire while typing", async ({ page }) => {
    await setup(page);
    await page.goto("/settings?section=account");
    await expect(page.getByRole("button", { name: "Go to profile" })).toBeVisible();
    const mac = await page.evaluate(() => /Mac/i.test(navigator.userAgent));
    const key = mac ? "Meta+Shift+p" : "Control+Shift+p";
    await page.keyboard.press(key);
    await expect(page).toHaveURL(/\/profile$/);
    await page.getByRole("button", { name: "Profile User", exact: true }).click();
    await page.keyboard.press(key);
    await expect(page.locator(".profile-inline-form--name")).toBeVisible();
});

test("profile uses the shared entrance animation and respects reduced motion", async ({ page }) => {
    await setup(page);
    await page.emulateMedia({ reducedMotion: "no-preference" });
    await page.goto("/profile");
    const profile = page.locator(".personal-profile");
    await expect(profile).toHaveCSS("animation-name", "page-enter");
    await expect(profile).toHaveCSS("animation-duration", "0.22s");
    await page.emulateMedia({ reducedMotion: "reduce" });
    await expect(profile).toHaveCSS("animation-name", "none");
});

test("showcase exposes transparent edit save and cancel icons", async ({ page }) => {
    await setup(page);
    await page.goto("/show-case");
    const sample = page.locator('[data-component="Button (transparent icons)"]');
    await sample.scrollIntoViewIfNeeded();
    await expect(sample.getByRole("button")).toHaveCount(3);
    for (const button of await sample.getByRole("button").all()) {
        await page.mouse.move(0, 0);
        await expect(button).toHaveCSS("background-color", "rgba(0, 0, 0, 0)");
        await button.hover();
        await expect(button).not.toHaveCSS("background-color", "rgba(0, 0, 0, 0)");
        await expect(button).toHaveCSS("text-decoration-line", "none");
    }
});

test("outside clicks discard inline profile drafts without saving", async ({ page }) => {
    const stats = await setup(page);
    await page.goto("/profile");
    await page.getByRole("button", { name: "Profile User", exact: true }).click();
    await page.locator(".profile-inline-form--name input").fill("Discard this name");
    await page.locator(".personal-profile__privacy").click();
    await expect(page.locator(".profile-inline-form")).toHaveCount(0);
    await expect(page.getByRole("heading", { name: "Profile User" })).toBeVisible();
    await page
        .getByRole("button", { name: "Building useful things, one day at a time.", exact: true })
        .click();
    await page.locator(".profile-inline-form--bio textarea").fill("Discard this bio");
    await page.locator(".personal-profile__privacy").click();
    await expect(page.locator(".profile-inline-form")).toHaveCount(0);
    await page.getByRole("button", { name: /Seoul-teukbyeolsi/ }).click();
    await page.locator(".personal-profile__privacy").click();
    await expect(page.locator(".profile-inline-form")).toHaveCount(0);
    expect(stats.writes).toBe(0);
});

test("handle and official interests save, reload and appear on My Canvas", async ({ page }) => {
    const stats = await setup(page);
    await page.goto("/profile");
    await page.getByRole("button", { name: "Edit profile", exact: true }).click();
    const dialog = page.getByRole("dialog", { name: "Edit profile" });
    await dialog.getByRole("textbox", { name: "Handle", exact: true }).fill("@Canvas_최혁");
    for (const label of ["Development", "AI", "Writing"])
        await dialog
            .getByRole("group", { name: "Official interests" })
            .getByRole("button", { name: label, exact: true })
            .click();
    await dialog.getByRole("button", { name: "Save", exact: true }).click();
    await expect(dialog).toHaveCount(0);
    expect(stats.writes).toBe(1);
    await expect(page.locator(".personal-profile__handle")).toHaveText("@canvas_최혁");
    await expect(page.locator(".personal-profile__hero .profile-interest-tag")).toHaveText([
        "Development",
        "AI",
        "Writing",
    ]);
    await page.reload();
    await page.getByRole("link", { name: "My Canvas", exact: true }).click();
    await expect(page.locator(".my-canvas-identity")).toContainText("@canvas_최혁");
    await expect(page.locator(".my-canvas-identity .profile-interest-tag")).toHaveText([
        "Development",
        "AI",
        "Writing",
    ]);
    await page.getByRole("link", { name: "Edit profile", exact: true }).click();
    await page.getByRole("button", { name: "Edit interests", exact: true }).click();
    const picker = page.getByRole("dialog", { name: "Edit interests", exact: true });
    for (const label of ["Development", "AI", "Writing"])
        await picker.getByRole("button", { name: `Remove interest ${label}`, exact: true }).click();
    await picker.getByRole("button", { name: "Save", exact: true }).click();
    await expect(page.locator(".personal-profile__hero .profile-interest-tag")).toHaveCount(0);
});

test("official interest search supports aliases and the eight-item limit without free creation", async ({
    page,
}) => {
    await setup(page);
    await page.goto("/profile");
    await page.getByRole("button", { name: "Edit interests", exact: true }).click();
    const picker = page.getByRole("dialog", { name: "Edit interests", exact: true });
    const search = picker.getByRole("searchbox", { name: "Search interests", exact: true });
    await search.fill("인공지능");
    await expect(
        picker.getByRole("group", { name: "Official interests" }).getByRole("button"),
    ).toHaveCount(1);
    await picker.getByRole("button", { name: "AI", exact: true }).click();
    await search.fill("FastAPI-unlisted");
    await expect(picker).toContainText("No matching interests");
    await expect(picker.getByRole("button", { name: /create|suggest|add.*FastAPI/i })).toHaveCount(
        0,
    );
    await search.fill("");
    const choices = picker.getByRole("group", { name: "Official interests" });
    for (const label of [
        "Development",
        "Design",
        "UI & UX",
        "Game development",
        "Gaming",
        "Photography",
        "Travel",
    ])
        await choices.getByRole("button", { name: label, exact: true }).click();
    await expect(picker).toContainText("8/8");
    await expect(choices.getByRole("button", { name: "Music", exact: true })).toBeDisabled();
    await choices.getByRole("button", { name: "Travel", exact: true }).click();
    await expect(choices.getByRole("button", { name: "Music", exact: true })).toBeEnabled();
    await picker.getByRole("button", { name: "Save", exact: true }).click();
    await expect(page.locator(".personal-profile__hero .profile-interest-tag")).toHaveCount(7);
    await page.getByRole("button", { name: "Remove interest AI", exact: true }).click();
    await expect(page.locator(".personal-profile__hero .profile-interest-tag")).toHaveCount(6);
});

test("inline handle keeps failed drafts and interests use a cancellable search modal", async ({
    page,
}) => {
    await setup(page);
    await page.goto("/profile");
    await page.getByRole("button", { name: "Set handle", exact: true }).click();
    const form = page.locator(".profile-inline-form--handle");
    await expect(page.getByRole("dialog")).toHaveCount(0);
    await form.getByRole("textbox", { name: "Handle", exact: true }).fill("inline_user");
    await form.getByRole("button", { name: "Save", exact: true }).click();
    await page.getByRole("button", { name: "Edit interests", exact: true }).click();
    const picker = page.getByRole("dialog", { name: "Edit interests", exact: true });
    await picker.getByRole("button", { name: "AI", exact: true }).click();
    await picker.getByRole("button", { name: "Cancel", exact: true }).click();
    await expect(page.locator(".personal-profile__hero .profile-interest-tag")).toHaveCount(0);
    await page.getByRole("button", { name: "Set handle", exact: true }).click();
    await form.getByRole("textbox", { name: "Handle", exact: true }).fill("taken_handle");
    await page.route("**/api/v1/auth/me", (route) =>
        route.request().method() === "PATCH"
            ? route.fulfill({
                  status: 409,
                  json: { detail: { error: "HANDLE_ALREADY_EXISTS", message: "Already in use" } },
              })
            : route.fallback(),
    );
    await form.getByRole("button", { name: "Save", exact: true }).click();
    await expect(page.getByRole("alert")).toContainText("That handle is already in use");
    await expect(form.getByRole("textbox", { name: "Handle", exact: true })).toHaveValue(
        "taken_handle",
    );
    await page.keyboard.press("Escape");
    await expect(page.locator(".personal-profile__handle")).toHaveText("@inline_user");
});

test("Korean picker shows balanced official topics, resolves lifestyle aliases and stores IDs", async ({
    page,
}) => {
    await setup(page);
    await page.addInitScript(() => localStorage.setItem("b4a_language", "ko"));
    await page.goto("/profile");
    await page.getByRole("button", { name: "관심사 편집", exact: true }).click();
    const picker = page.getByRole("dialog", { name: "관심사 편집", exact: true });
    const options = picker.getByRole("group", { name: "공식 관심사 목록" });
    await expect(options.getByRole("button")).toHaveCount(40);
    await expect(options.getByRole("button").first()).toHaveText("일상");
    await expect(picker).not.toContainText("settings.profile.");
    await picker.getByRole("searchbox", { name: "관심사 검색", exact: true }).fill("강아지");
    await options.getByRole("button", { name: "반려동물", exact: true }).click();
    const write = page.waitForRequest(
        (request) => request.url().endsWith("/api/v1/auth/me") && request.method() === "PATCH",
    );
    await picker.getByRole("button", { name: "저장", exact: true }).click();
    expect((await write).postDataJSON().interests).toEqual(["pets"]);
    await expect(page.locator(".personal-profile__hero .profile-interest-tag")).toHaveText(
        "반려동물",
    );
});
