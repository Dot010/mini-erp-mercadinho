const BASE =
  import.meta.env.VITE_API_URL ?? (import.meta.env.DEV ? "http://localhost:8000/api" : "/api");
const CHAVE_TOKEN = "balcao:token";

export function lerToken() {
  return localStorage.getItem(CHAVE_TOKEN);
}

export function guardarToken(token: string | null) {
  if (token) localStorage.setItem(CHAVE_TOKEN, token);
  else localStorage.removeItem(CHAVE_TOKEN);
}

export class ErroApi extends Error {
  status: number;
  espera: number;
  corpo: unknown;

  constructor(status: number, mensagem: string, espera = 0, corpo: unknown = null) {
    super(mensagem);
    this.status = status;
    this.espera = espera;
    this.corpo = corpo;
  }
}

function mensagemDoErro(status: number, corpo: unknown) {
  if (corpo && typeof corpo === "object") {
    if ("detail" in corpo) return String(corpo.detail);
    const primeiro = Object.values(corpo)[0];
    if (Array.isArray(primeiro)) return String(primeiro[0]);
  }
  if (status === 403) return "Seu papel não permite esta ação.";
  return "Algo deu errado. Tente de novo.";
}

export async function api<T>(
  caminho: string,
  opcoes: { metodo?: string; corpo?: unknown } = {},
): Promise<T> {
  const cabecalhos: Record<string, string> = { "Content-Type": "application/json" };
  const token = lerToken();
  if (token) cabecalhos.Authorization = `Token ${token}`;

  const resposta = await fetch(BASE + caminho, {
    method: opcoes.metodo ?? "GET",
    headers: cabecalhos,
    body: opcoes.corpo === undefined ? undefined : JSON.stringify(opcoes.corpo),
  });

  const corpo = resposta.status === 204 ? null : await resposta.json().catch(() => null);

  if (resposta.status === 401 && caminho !== "/login/") {
    guardarToken(null);
    window.location.assign("/login");
  }

  if (!resposta.ok) {
    const espera = Number(resposta.headers.get("Retry-After") ?? 0);
    throw new ErroApi(resposta.status, mensagemDoErro(resposta.status, corpo), espera, corpo);
  }
  return corpo as T;
}

export async function baixarArquivo(caminho: string, nome: string) {
  const token = lerToken();
  const resposta = await fetch(BASE + caminho, {
    headers: token ? { Authorization: `Token ${token}` } : {},
  });
  if (!resposta.ok) throw new ErroApi(resposta.status, "Não foi possível baixar o arquivo.");

  const arquivo = await resposta.blob();
  const link = document.createElement("a");
  link.href = URL.createObjectURL(arquivo);
  link.download = nome;
  link.click();
  URL.revokeObjectURL(link.href);
}

// Envia um arquivo (ex.: o XML da NF-e). Sem "Content-Type": o navegador monta o
// multipart/form-data sozinho, com a "fronteira" entre as partes.
export async function enviarArquivo<T>(caminho: string, arquivo: File): Promise<T> {
  const dados = new FormData();
  dados.append("arquivo", arquivo);
  const token = lerToken();
  const resposta = await fetch(BASE + caminho, {
    method: "POST",
    headers: token ? { Authorization: `Token ${token}` } : {},
    body: dados,
  });
  const corpo = await resposta.json().catch(() => null);
  if (!resposta.ok) throw new ErroApi(resposta.status, mensagemDoErro(resposta.status, corpo), 0, corpo);
  return corpo as T;
}
