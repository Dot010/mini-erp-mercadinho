import { expect, test, type Page } from "@playwright/test";

const SENHA = "mercadinho-demo";

async function entrar(page: Page, email: string) {
  await page.goto("/login");
  await page.getByLabel("E-mail").fill(email);
  await page.getByLabel("Senha", { exact: true }).fill(SENHA);
  await page.getByRole("button", { name: "Entrar" }).click();
}

test("a Bia vende um café e o dono vê no painel", async ({ page }) => {
  // 1. A Bia entra e cai direto no caixa.
  await entrar(page, "bia@mercadinho.com");
  await expect(page).toHaveURL(/\/caixa$/);

  // 2. Bipa o café (o leitor "digita" o código e aperta Enter).
  const leitor = page.getByLabel(/Código de barras/);
  await leitor.fill("7890000000004");
  await leitor.press("Enter");
  await expect(page.getByRole("button", { name: "Remover Café 500g" })).toBeVisible();

  // 3. Finaliza com o F9: abre o Pix. Na demo, a gente faz o papel do banco.
  await page.keyboard.press("F9");
  await expect(page.getByRole("img", { name: "QR Code do Pix" })).toBeVisible();
  await page.getByRole("button", { name: "Simular aprovado" }).click();
  await expect(page.getByRole("status")).toContainText("última venda");

  // 4. Sai e entra como dono: o painel mostra a venda de hoje.
  await page.getByRole("button", { name: "Sair" }).click();
  await entrar(page, "dono@mercadinho.com");
  await expect(page).toHaveURL(/\/painel$/);
  await expect(page.getByText("Café 500g")).toBeVisible();
});

test("a Bia passa o queijo pela etiqueta da balança e vende fiado", async ({ page }) => {
  await entrar(page, "bia@mercadinho.com");

  // A etiqueta da balança: produto 00002 (queijo), 357 gramas.
  const leitor = page.getByLabel(/Código de barras/);
  await leitor.fill("2000020003577");
  await leitor.press("Enter");
  await expect(page.getByRole("cell", { name: "0,357 kg" })).toBeVisible();
  await expect(page.getByText("17,81").first()).toBeVisible(); // 0,357 x 49,90

  // Fiado para a Dona Cida.
  await page.getByRole("button", { name: "Fiado", exact: true }).click();
  await page.getByLabel("Cliente do fiado").fill("Cida");
  await page.getByRole("button", { name: /Dona Cida/ }).click();
  await page.keyboard.press("F9");
  await expect(page.getByRole("status")).toContainText("fiado");

  // Na caderneta, a compra aparece no que ela deve.
  await page.getByRole("link", { name: "Fiado" }).click();
  await expect(page.getByRole("row", { name: /Dona Cida/ })).toContainText("17,81");
});
