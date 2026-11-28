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
