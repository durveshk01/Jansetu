const {test,expect}=require('@playwright/test');
test('language persists across navigation and sign-in guard', async({page})=>{
  await page.goto('/');
  await page.getByLabel('Interface language').selectOption('mr');
  await expect(page.getByRole('heading',{level:1})).toContainText('तुमचे शहर');
  await page.getByRole('link',{name:'समस्या नोंदवा',exact:true}).first().click();
  await expect(page.getByRole('heading',{name:'नागरी समस्या नोंदवा'})).toBeVisible();
  await page.reload();
  await expect(page.locator('html')).toHaveAttribute('lang','mr');
  await page.getByLabel('Interface language').selectOption('hi');
  await expect(page.getByRole('heading',{name:'नागरिक समस्या दर्ज करें'})).toBeVisible();
});

test('registration feedback follows the interface language and preserves input', async ({ page }) => {
  await page.route('**/api/auth/register', (route) => route.fulfill({
    status: 409, contentType: 'application/json',
    headers: { 'access-control-allow-origin': '*' },
    body: JSON.stringify({ detail: 'Email is already registered' }),
  }));
  await page.goto('/register');
  await page.getByLabel('Interface language').selectOption('mr');
  await page.locator('#email').fill('localization@example.org');
  await page.locator('#name').fill('परीक्षण नागरिक');
  await page.locator('#password').fill('local-form-test-only');
  await page.getByRole('button', {name: 'खाते तयार करा'}).click();
  const alert = page.locator('form').getByRole('alert');
  await expect(alert).toHaveText('या ईमेलची आधीच नोंदणी झाली आहे.');
  await page.getByLabel('Interface language').selectOption('hi');
  await expect(alert).toHaveText('यह ईमेल पहले ही पंजीकृत है।');
  await expect(page.locator('#name')).toHaveValue('परीक्षण नागरिक');
});
