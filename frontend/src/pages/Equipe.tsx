import { useEffect, useState, type FormEvent } from "react";
import { api } from "../api";
import { useAuth } from "../auth/contexto";
import { dataBR } from "../graficos";
import { NOME_PAPEL, type Membro, type Papel } from "../tipos";

export function Equipe() {
  const { usuario } = useAuth();
  const [equipe, setEquipe] = useState<Membro[]>([]);
  const [novo, setNovo] = useState(false);
  const [erro, setErro] = useState("");

  function carregar() {
    api<Membro[]>("/equipe/").then(setEquipe).catch((e: Error) => setErro(e.message));
  }
  useEffect(carregar, []);

  async function mudar(membro: Membro, campos: Partial<Membro>) {
    setErro("");
    try {
      await api(`/equipe/${membro.id}/`, { metodo: "PATCH", corpo: campos });
      carregar();
    } catch (e) {
      setErro((e as Error).message);
    }
  }

  return (
    <main className="pagina">
      <div className="pagina-topo">
        <h1>Equipe</h1>
        <button type="button" className="botao" onClick={() => setNovo(true)}>
          + Funcionário
        </button>
      </div>
      {novo && (
        <FormMembro
          aoTerminar={() => {
            setNovo(false);
            carregar();
          }}
          aoCancelar={() => setNovo(false)}
        />
      )}
      {erro && <p role="alert" className="alerta">{erro}</p>}
      <div className="rolagem">
        <table className="tabela">
          <thead>
            <tr>
              <th>Nome</th>
              <th>E-mail</th>
              <th>Papel</th>
              <th>Último acesso</th>
              <th>Ativo</th>
            </tr>
          </thead>
          <tbody>
            {equipe.map((m) => {
              const souEu = m.id === usuario?.id;
              return (
                <tr key={m.id} className={m.is_active ? undefined : "fraco"}>
                  <td className="forte">
                    {m.first_name}
                    {souEu && <span className="categoria">você</span>}
                  </td>
                  <td>{m.email}</td>
                  <td>
                    <select
                      aria-label={`Papel de ${m.first_name}`}
                      value={m.papel}
                      disabled={souEu}
                      onChange={(e) => mudar(m, { papel: e.target.value as Papel })}
                    >
                      {(Object.keys(NOME_PAPEL) as Papel[]).map((p) => (
                        <option key={p} value={p}>
                          {NOME_PAPEL[p]}
                        </option>
                      ))}
                    </select>
                  </td>
                  <td className="mono fraco">
                    {m.last_login ? dataBR(m.last_login.slice(0, 10)) : "nunca"}
                  </td>
                  <td>
                    <label className="alternar">
                      <input
                        type="checkbox"
                        checked={m.is_active}
                        disabled={souEu}
                        onChange={() => mudar(m, { is_active: !m.is_active })}
                      />
                      <span className="so-leitor">{m.first_name} ativo</span>
                    </label>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className="fraco pequeno">
        Desativar não apaga ninguém: o histórico de vendas e movimentações continua com o nome da
        pessoa. Ela só não consegue mais entrar.
      </p>
    </main>
  );
}

function FormMembro({ aoTerminar, aoCancelar }: { aoTerminar: () => void; aoCancelar: () => void }) {
  const [nome, setNome] = useState("");
  const [email, setEmail] = useState("");
  const [papel, setPapel] = useState<Papel>("caixa");
  const [senha, setSenha] = useState("");
  const [erro, setErro] = useState("");

  async function enviar(evento: FormEvent) {
    evento.preventDefault();
    try {
      await api("/equipe/", {
        metodo: "POST",
        corpo: { first_name: nome, email, papel, senha },
      });
      aoTerminar();
    } catch (e) {
      setErro((e as Error).message);
    }
  }

  return (
    <form className="painel-form" onSubmit={enviar} aria-label="Novo funcionário">
      <h2>Novo funcionário</h2>
      <label>
        Nome
        <input required value={nome} onChange={(e) => setNome(e.target.value)} />
      </label>
      <label>
        E-mail (é o login)
        <input required type="email" value={email} onChange={(e) => setEmail(e.target.value)} />
      </label>
      <label>
        Papel
        <select value={papel} onChange={(e) => setPapel(e.target.value as Papel)}>
          {(Object.keys(NOME_PAPEL) as Papel[]).map((p) => (
            <option key={p} value={p}>
              {NOME_PAPEL[p]}
            </option>
          ))}
        </select>
      </label>
      <label>
        Senha provisória
        <input required type="text" autoComplete="off" value={senha} onChange={(e) => setSenha(e.target.value)} />
      </label>
      <p className="fraco pequeno">Passe a senha para a pessoa; ela troca em “Minha conta”.</p>
      {erro && <p role="alert" className="alerta">{erro}</p>}
      <div className="acoes">
        <button type="submit" className="botao">Cadastrar</button>
        <button type="button" className="link" onClick={aoCancelar}>Cancelar</button>
      </div>
    </form>
  );
}
