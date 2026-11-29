import { useEffect, useState, type FormEvent } from "react";
import { api, enviarArquivo } from "../api";
import { paraCentavos, reais } from "../dinheiro";
import { dataBR } from "../graficos";
import type { Fornecedor, NotaFiscal, PreviaNota } from "../tipos";

const cnpjBonito = (cnpj: string) =>
  cnpj.replace(/^(\d{2})(\d{3})(\d{3})(\d{4})(\d{2})$/, "$1.$2.$3/$4-$5");

export function Compras() {
  const [arquivo, setArquivo] = useState<File | null>(null);
  const [previa, setPrevia] = useState<PreviaNota | null>(null);
  const [notas, setNotas] = useState<NotaFiscal[]>([]);
  const [fornecedores, setFornecedores] = useState<Fornecedor[]>([]);
  const [aviso, setAviso] = useState("");
  const [erro, setErro] = useState("");
  const [enviando, setEnviando] = useState(false);
  const [rodada, setRodada] = useState(0); // trocar a key limpa o campo de arquivo

  function carregar() {
    api<NotaFiscal[]>("/compras/notas/").then(setNotas).catch(() => {});
    api<Fornecedor[]>("/compras/fornecedores/").then(setFornecedores).catch(() => {});
  }
  useEffect(carregar, []);

  async function verPrevia(evento: FormEvent) {
    evento.preventDefault();
    if (!arquivo) return;
    setErro("");
    setAviso("");
    try {
      setPrevia(await enviarArquivo<PreviaNota>("/compras/notas/previa/", arquivo));
    } catch (e) {
      setErro((e as Error).message);
    }
  }

  async function importar() {
    if (!arquivo) return;
    setEnviando(true);
    setErro("");
    try {
      const nota = await enviarArquivo<NotaFiscal & { produtos_novos: number }>(
        "/compras/notas/importar/",
        arquivo,
      );
      setAviso(
        `NF ${nota.numero} importada: entrada feita no estoque` +
          (nota.produtos_novos ? ` e ${nota.produtos_novos} produto(s) novo(s) cadastrado(s).` : "."),
      );
      setPrevia(null);
      setArquivo(null);
      setRodada((r) => r + 1);
      carregar();
    } catch (e) {
      setErro((e as Error).message);
    } finally {
      setEnviando(false);
    }
  }

  return (
    <main className="pagina">
      <div className="pagina-topo">
        <h1>Compras</h1>
      </div>

      <form className="painel-form" onSubmit={verPrevia} aria-label="Importar NF-e">
        <h2>Importar a NF-e do fornecedor</h2>
        <p className="fraco pequeno">
          Suba o XML da nota. Primeiro você vê a prévia; nada entra no estoque até confirmar.
        </p>
        <label>
          Arquivo XML
          <input
            key={rodada}
            type="file"
            accept=".xml,text/xml"
            onChange={(e) => {
              setArquivo(e.target.files?.[0] ?? null);
              setPrevia(null);
            }}
          />
        </label>
        <div className="acoes">
          <button type="submit" className="botao" disabled={!arquivo}>
            Ver a prévia
          </button>
          <a className="link pequeno" href="https://github.com/Dot010/mini-erp-mercadinho/blob/main/docs/exemplo-nfe.xml">
            baixar uma nota de exemplo
          </a>
        </div>
      </form>

      {aviso && <p role="status" className="ok">{aviso}</p>}
      {erro && <p role="alert" className="alerta">{erro}</p>}

      {previa && (
        <section className="detalhe-produto" aria-label="Prévia da nota">
          <div className="pagina-topo">
            <h2>
              NF {previa.numero} · {previa.fornecedor.nome}
            </h2>
            <span className="mono">R$ {reais(paraCentavos(previa.total))}</span>
          </div>
          <p className="fraco pequeno">
            CNPJ {cnpjBonito(previa.fornecedor.cnpj)} ·{" "}
            {previa.fornecedor.cadastrado ? "fornecedor já cadastrado" : "fornecedor novo: será cadastrado"}
          </p>
          {previa.ja_importada && (
            <p role="alert" className="alerta">Esta nota já foi importada antes.</p>
          )}
          <div className="rolagem">
            <table className="tabela">
              <thead>
                <tr>
                  <th>Item da nota</th>
                  <th>No estoque</th>
                  <th className="num">Qtd.</th>
                  <th className="num">Custo novo</th>
                </tr>
              </thead>
              <tbody>
                {previa.itens.map((item) => (
                  <tr key={item.codigo}>
                    <td>
                      {item.nome}
                      <span className="categoria mono">{item.codigo}</span>
                    </td>
                    <td>
                      {item.produto ? (
                        <>
                          {item.produto.nome}
                          <span className="categoria">
                            custo de R$ {reais(paraCentavos(item.produto.custo_atual))} vai para o novo
                          </span>
                        </>
                      ) : (
                        <span className="selo selo-novo">
                          produto novo · preço sugerido R$ {reais(paraCentavos(item.preco_sugerido ?? "0"))}
                        </span>
                      )}
                    </td>
                    <td className="num mono">+{item.quantidade}</td>
                    <td className="num mono">{reais(paraCentavos(item.custo_unitario))}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="acoes">
            <button
              type="button"
              className="botao"
              disabled={enviando || previa.ja_importada}
              onClick={importar}
            >
              {enviando ? "Importando…" : "Confirmar a entrada no estoque"}
            </button>
            <button type="button" className="link" onClick={() => setPrevia(null)}>
              Cancelar
            </button>
          </div>
        </section>
      )}

      <div className="graficos">
        <section>
          <h2>Notas importadas</h2>
          {notas.length === 0 ? (
            <p className="fraco vazio">Nenhuma ainda.</p>
          ) : (
            <ul className="painel-lista">
              {notas.map((nota) => (
                <li key={nota.id}>
                  <span>
                    NF {nota.numero} · {nota.fornecedor}
                    <span className="fraco pequeno">
                      {" "}· {nota.importada_por}, {dataBR(nota.importada_em.slice(0, 10))}
                    </span>
                  </span>
                  <span className="mono">R$ {reais(paraCentavos(nota.total))}</span>
                </li>
              ))}
            </ul>
          )}
        </section>
        <section>
          <h2>Fornecedores</h2>
          {fornecedores.length === 0 ? (
            <p className="fraco vazio">Eles aparecem aqui ao importar a primeira nota.</p>
          ) : (
            <ul className="painel-lista">
              {fornecedores.map((f) => (
                <li key={f.id}>
                  <span>{f.nome}</span>
                  <span className="mono fraco">{cnpjBonito(f.cnpj)}</span>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>
    </main>
  );
}
