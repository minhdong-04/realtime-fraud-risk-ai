/*
 * Playwright E2E Test cho luồng kiểm duyệt Fraud Case (E2E-01, E2E-02).
 */

import { test, expect } from '@playwright/test';

const DEMO_PASSWORD = process.env.DEMO_PASSWORD || 'test-password-123';

test.describe('E2E Fraud Review Workflow', () => {
  test('E2E-01: Analyst đăng nhập và điều hướng tới Fraud Review Queue', async ({ page }) => {
    await page.goto('/login');
    await page.fill('input[name="email"]', 'analyst@fraud-platform.com');
    await page.fill('input[name="password"]', DEMO_PASSWORD);
    await page.click('button[type="submit"]');

    await expect(page).toHaveURL('/analyst');
    await expect(page.locator('h1')).toContainText('Hàng đợi thẩm định');
  });

  test('E2E-02: Analyst xem chi tiết Case và thấy biểu mẫu thẩm định', async ({ page }) => {
    await page.goto('/login');
    await page.fill('input[name="email"]', 'analyst@fraud-platform.com');
    await page.fill('input[name="password"]', DEMO_PASSWORD);
    await page.click('button[type="submit"]');
    await expect(page).toHaveURL('/analyst');

    const firstCaseLink = page.locator('table a[href^="/analyst/"]').first();
    if (await firstCaseLink.isVisible()) {
      await firstCaseLink.click();
      await expect(page.locator('textarea[name="reason"]')).toBeVisible();
    }
  });
});
