/*
 * Playwright E2E Test cho thao tác ML Engineer Promote / Rollback (E2E-03, E2E-04).
 */

import { test, expect } from '@playwright/test';

const DEMO_PASSWORD = process.env.DEMO_PASSWORD || 'test-password-123';

test.describe('E2E ML Engineer Model Operations', () => {
  test('E2E-03: ML Engineer truy cập Model Registry', async ({ page }) => {
    await page.goto('/login');
    await page.fill('input[name="email"]', 'mlengineer@fraud-platform.com');
    await page.fill('input[name="password"]', DEMO_PASSWORD);
    await page.click('button[type="submit"]');

    await expect(page).toHaveURL('/ml-engineer');
    await expect(page.locator('h1')).toContainText('Mô hình và MLOps');
  });
});
