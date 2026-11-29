// CPF na nota: a mesma conta da Receita que o back-end faz (vendas/documentos.py).
// Conferir aqui é só para avisar rápido; quem decide é a API.

export function soNumeros(texto: string) {
  return texto.replace(/\D/g, "");
}

export function cpfValido(cpf: string) {
  const n = soNumeros(cpf);
  if (n.length !== 11 || n === n[0].repeat(11)) return false;
  for (const tamanho of [9, 10]) {
    let soma = 0;
    for (let i = 0; i < tamanho; i++) soma += Number(n[i]) * (tamanho + 1 - i);
    const digito = ((soma * 10) % 11) % 10;
    if (digito !== Number(n[tamanho])) return false;
  }
  return true;
}

// Enquanto a pessoa digita: 52998224725 -> 529.982.247-25
export function formatarCpf(texto: string) {
  const n = soNumeros(texto).slice(0, 11);
  return n
    .replace(/^(\d{3})(\d)/, "$1.$2")
    .replace(/^(\d{3})\.(\d{3})(\d)/, "$1.$2.$3")
    .replace(/\.(\d{3})(\d{1,2})$/, ".$1-$2");
}
