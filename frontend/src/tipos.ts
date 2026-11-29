export type Papel = "dono" | "caixa" | "estoquista" | "totem";

export type Usuario = {
  id: number;
  email: string;
  first_name: string;
  papel: Papel;
};

export type Categoria =
  | "mercearia"
  | "bebidas"
  | "laticinios"
  | "hortifruti"
  | "higiene"
  | "limpeza"
  | "outros";

export const NOME_CATEGORIA: Record<Categoria, string> = {
  mercearia: "Mercearia",
  bebidas: "Bebidas",
  laticinios: "Laticínios",
  hortifruti: "Hortifrúti",
  higiene: "Higiene",
  limpeza: "Limpeza",
  outros: "Outros",
};

export type Unidade = "un" | "kg" | "l" | "cx";

export type Produto = {
  id: number;
  nome: string;
  codigo_barras: string;
  preco: string;
  custo?: string; // só o dono e o estoquista recebem
  estoque: number;
  estoque_minimo: number;
  ativo: boolean;
  restrito: boolean;
  categoria: Categoria;
  unidade: Unidade;
  descricao: string;
  validade: string | null;
  codigo_balanca: string; // só nos produtos por kg: o código que vem na etiqueta da balança
};

export type Movimentacao = {
  id: number;
  produto_nome: string;
  tipo: "entrada" | "saida";
  quantidade: number;
  motivo: string;
  usuario_nome: string;
  criado_em: string;
};

export type Pagamento = "dinheiro" | "cartao" | "pix" | "fiado";

export type ItemVenda = {
  produto: string;
  unidade: Unidade;
  quantidade: number;
  preco_unitario: string;
  subtotal: string;
};

export type Venda = {
  id: number;
  operador: string;
  pagamento: Pagamento;
  status: "finalizada" | "cancelada";
  total: string;
  desconto: string;
  recebido: string | null;
  troco: string | null;
  criada_em: string;
  cpf: string; // já vem mascarado: ***.982.247-**
  cliente: string | null; // só no fiado
  itens: ItemVenda[];
};

// Uma cobrança de Pix ou cartão. A venda só existe depois que ela é aprovada.
export type Cobranca = {
  id: number;
  forma: "pix" | "cartao";
  status: "pendente" | "aprovado" | "recusado" | "cancelado" | "expirado";
  valor: string;
  qr_code: string;
  expira_em: string;
  motivo: string;
  venda: Venda | null;
  simulado: boolean;
};

export type Turno = {
  id: number;
  fundo: string;
  aberto_em: string;
  fechado_em: string | null;
  vendas: number;
  sangrias: { id: number; valor: string; motivo: string; criada_em: string }[];
  na_gaveta: string | null;
  esperado: string | null;
  contado: string | null;
  diferenca: string | null;
};

export type Chamado = {
  id: number;
  totem: string;
  motivo: string;
  status: "aberto" | "liberado" | "usado" | "cancelado";
  liberado_por: string | null;
  criado_em: string;
};

export type Resumo = {
  inicio: string;
  fim: string;
  total: string;
  vendas: number;
  ticket_medio: string;
  por_pagamento: { pagamento: Pagamento; vendas: number; total: string }[];
  mais_vendidos: { nome: string; quantidade: number; unidade?: Unidade }[];
  // Os campos abaixo vieram depois: relatórios antigos não têm, por isso o "?".
  lucro?: string;
  margem?: number;
  por_dia?: { dia: string; vendas: number; total: string }[];
  movimento?: { entradas: number; saidas: number };
};

export type Painel = Resumo & {
  ontem: string;
  situacao: { ok: number; acabando: number; sem: number };
  repor: { nome: string; estoque: number; estoque_minimo: number; unidade?: Unidade }[];
  vencendo: { nome: string; validade: string; vencido: boolean }[];
  fiado_a_receber?: string;
};

// A caderneta do fiado
export type Cliente = {
  id: number;
  nome: string;
  telefone: string;
  limite: string;
  ativo: boolean;
  deve: string;
  disponivel: string;
  criado_em: string;
};

export type LinhaExtrato = {
  tipo: "compra" | "pagamento";
  id: number;
  valor: string;
  quando: string;
  descricao: string;
};

export const NOME_PAGAMENTO: Record<Pagamento, string> = {
  dinheiro: "Dinheiro",
  cartao: "Cartão",
  pix: "Pix",
  fiado: "Fiado",
};


export type Relatorio = {
  id: number;
  inicio: string;
  fim: string;
  status: "pendente" | "pronto" | "erro";
  dados: Resumo | null;
  criado_em: string;
  terminado_em: string | null;
};

export type Fornecedor = { id: number; nome: string; cnpj: string; telefone: string; email: string };

export type NotaFiscal = {
  id: number;
  chave: string;
  numero: string;
  fornecedor: string;
  total: string;
  importada_por: string;
  importada_em: string;
};

export type PreviaNota = {
  chave: string;
  numero: string;
  total: string;
  ja_importada: boolean;
  fornecedor: { cnpj: string; nome: string; cadastrado: boolean };
  itens: {
    codigo: string;
    nome: string;
    quantidade: number;
    custo_unitario: string;
    produto: { id: number; nome: string; custo_atual: string } | null;
    preco_sugerido: string | null;
  }[];
};

export type Membro = {
  id: number;
  email: string;
  first_name: string;
  papel: Papel;
  is_active: boolean;
  last_login: string | null;
};

export const NOME_PAPEL: Record<Papel, string> = {
  dono: "Dono",
  caixa: "Caixa",
  estoquista: "Estoquista",
  totem: "Totem",
};
