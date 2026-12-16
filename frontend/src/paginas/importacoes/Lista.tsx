import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { PERM, useAuth } from "../../auth/Autenticacao";
import { AvisoErro, Cabecalho, Carregando, Dialogo, Notificacao, Paginacao, Status } from "../../componentes/comuns";
import { api, baixar, query } from "../../lib/api";
import { MARGEM_PROVISAO_PCT } from "../../lib/margem";
import { useTipos } from "../../lib/consultas";
import { brl, data } from "../../lib/formato";
import type { ImportacaoResumo, Pagina } from "../../lib/tipos";

const TAMANHO = 25;

export function ListaImportacoes() {
  const { pode } = useAuth();
  const [params, setParams] = useSearchParams();
  const tipos = useTipos();
  const filtros = {
    q: params.get("q") ?? "",
    tipo: params.get("tipo") ?? "",
    status: params.get("status") ?? "",
    de: params.get("de") ?? "",
    ate: params.get("ate") ?? "",
  };
  const pagina = Number(params.get("pagina") ?? 1);
  const [rascunho, setRascunho] = useState(filtros);
  const [exportando, setExportando] = useState(false);
  const [erroExport, setErroExport] = useState<unknown>(null);
  const [aviso, setAviso] = useState<string | null>(null);
  const [escolhendoBase, setEscolhendoBase] = useState(false);

  const consulta = useQuery({
    queryKey: ["importacoes", filtros, pagina],
    queryFn: () => api.get<Pagina<ImportacaoResumo>>(`/importacoes${query({ ...filtros, pagina, tamanho: TAMANHO })}`),
    placeholderData: (anterior) => anterior,
  });

  // Exporta os processos dos filtros aplicados (todas as páginas, não só a atual)
  async function exportar() {
    setExportando(true);
    setErroExport(null);
    try {
      await baixar(`/importacoes/excel${query(filtros)}`, "provisao-importacoes.xlsx");
      setAviso("Planilha exportada.");
    } catch (e) {
      setErroExport(e);
    } finally {
      setExportando(false);
    }
  }

  function aplicar(novos: typeof filtros, novaPagina = 1) {
    const p = new URLSearchParams();
    Object.entries(novos).forEach(([k, v]) => v && p.set(k, v));
    if (novaPagina > 1) p.set("pagina", String(novaPagina));
    setParams(p);
  }

  return (
    <>
      <Cabecalho
        titulo="Importações"
        descricao="Processos cadastrados pelo PCM, com o total provisionado do cálculo vigente."
        acoes={
          <>
            <button
              type="button"
              className="botao"
              onClick={exportar}
              disabled={exportando || !consulta.data?.total}
              title={`Resumo e uma aba por processo com os itens da despesa, o provisionado e o provisionado + ${MARGEM_PROVISAO_PCT}%`}
            >
              {exportando
                ? "Exportando…"
                : consulta.data?.total
                  ? `Exportar Excel (${consulta.data.total} ${consulta.data.total === 1 ? "processo" : "processos"})`
                  : "Exportar Excel"}
            </button>
            {pode(PERM.importacaoEditar) && (
              <>
                <button
                  type="button"
                  className="botao"
                  onClick={() => setEscolhendoBase(true)}
                  title="Cria uma provisão com os dados e o câmbio de um processo existente"
                >
                  Provisão sem invoice
                </button>
                <Link to="/importacoes/nova" className="botao botao-primario">
                  Nova importação
                </Link>
              </>
            )}
          </>
        }
      />
      {escolhendoBase && <DialogoBaseProvisao aoFechar={() => setEscolhendoBase(false)} />}
      <AvisoErro erro={erroExport} titulo="Não foi possível exportar a planilha" />
      <section className="painel">
        <form
          className="filtros"
          onSubmit={(e) => {
            e.preventDefault();
            aplicar(rascunho);
          }}
        >
          <div className="campo" style={{ flex: "1 1 220px" }}>
            <label htmlFor="f-q">Buscar</label>
            <input
              id="f-q"
              className="entrada"
              placeholder="IP, invoice, IMP-00012 ou observação"
              value={rascunho.q}
              onChange={(e) => setRascunho({ ...rascunho, q: e.target.value })}
            />
          </div>
          <div className="campo">
            <label htmlFor="f-tipo">Tipo</label>
            <select id="f-tipo" className="entrada" value={rascunho.tipo} onChange={(e) => setRascunho({ ...rascunho, tipo: e.target.value })}>
              <option value="">Todos</option>
              {tipos.data?.map((t) => (
                <option key={t.id} value={t.codigo}>
                  {t.nome}
                </option>
              ))}
            </select>
          </div>
          <div className="campo">
            <label htmlFor="f-status">Situação</label>
            <select id="f-status" className="entrada" value={rascunho.status} onChange={(e) => setRascunho({ ...rascunho, status: e.target.value })}>
              <option value="">Todas</option>
              <option value="RASCUNHO">Rascunho</option>
              <option value="CALCULADO">Calculado</option>
              <option value="DESATUALIZADO">Precisa recalcular</option>
              <option value="FECHADO">Fechado</option>
              <option value="CANCELADO">Cancelado</option>
            </select>
          </div>
          <div className="campo">
            <label htmlFor="f-de">Data de</label>
            <input id="f-de" type="date" className="entrada" value={rascunho.de} onChange={(e) => setRascunho({ ...rascunho, de: e.target.value })} />
          </div>
          <div className="campo">
            <label htmlFor="f-ate">até</label>
            <input id="f-ate" type="date" className="entrada" value={rascunho.ate} onChange={(e) => setRascunho({ ...rascunho, ate: e.target.value })} />
          </div>
          <div className="acoes">
            <button type="submit" className="botao">
              Filtrar
            </button>
            <button
              type="button"
              className="botao botao-texto"
              onClick={() => {
                const vazio = { q: "", tipo: "", status: "", de: "", ate: "" };
                setRascunho(vazio);
                aplicar(vazio);
              }}
            >
              Limpar
            </button>
          </div>
        </form>

        {consulta.isLoading && <Carregando />}
        {consulta.error && (
          <div className="painel-corpo">
            <AvisoErro erro={consulta.error} />
          </div>
        )}
        {consulta.data && consulta.data.itens.length === 0 && (
          <div className="vazio">
            <p>Nenhum processo encontrado com esses filtros.</p>
            {pode(PERM.importacaoEditar) && (
              <Link to="/importacoes/nova" className="botao">
                Cadastrar importação
              </Link>
            )}
          </div>
        )}
        {consulta.data && consulta.data.itens.length > 0 && (
          <>
            <div className="tabela-rolagem">
              <table className="tabela">
                <caption className="sr-only">Lista de importações</caption>
                <thead>
                  <tr>
                    <th scope="col">Processo</th>
                    <th scope="col">IP</th>
                    <th scope="col">Invoice</th>
                    <th scope="col">Data</th>
                    <th scope="col">Tipo</th>
                    <th scope="col">Modal</th>
                    <th scope="col">Situação</th>
                    <th scope="col" className="num">
                      Provisionado
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {consulta.data.itens.map((i) => (
                    <tr key={i.id}>
                      <td>
                        <Link to={`/importacoes/${i.id}`} className="linha-link processo">
                          {i.numero_processo}
                        </Link>
                      </td>
                      <td>{i.numero_ip ?? <span className="suave">IP não gerada</span>}</td>
                      <td>
                        {i.numero_invoice ??
                          (i.origem_id ? (
                            <span className="suave" title="Criada com os dados de outro processo">
                              Provisão sem invoice
                            </span>
                          ) : (
                            <span className="suave">–</span>
                          ))}
                      </td>
                      <td>
                        {data(i.data_referencia)}
                        {!i.data_ip && <span className="suave"> (prevista)</span>}
                      </td>
                      <td>{i.tipo_importacao.nome}</td>
                      <td>{i.modal === "MARITIMO" ? "Marítimo" : "Aéreo"}</td>
                      <td>
                        <Status status={i.status} desatualizado={i.calculo_desatualizado} />
                      </td>
                      <td className="num">
                        {i.status === "CANCELADO" ? <s className="suave">{brl(i.total_provisionado)}</s> : brl(i.total_provisionado)}
                      </td>
                    </tr>
                  ))}
                </tbody>
                <tfoot>
                  <tr>
                    <td colSpan={7}>Total desta página (sem cancelados)</td>
                    <td className="num valor-provisionado">
                      {brl(
                        consulta.data.itens
                          .filter((i) => i.status !== "CANCELADO")
                          .reduce((s, i) => s + Number(i.total_provisionado ?? 0), 0),
                      )}
                    </td>
                  </tr>
                </tfoot>
              </table>
            </div>
            <Paginacao
              pagina={pagina}
              tamanho={TAMANHO}
              total={consulta.data.total}
              aoMudar={(p) => aplicar(filtros, p)}
            />
          </>
        )}
      </section>
      <Notificacao texto={aviso} aoSumir={() => setAviso(null)} />
    </>
  );
}

const TAMANHO_BASES = 10;

/** Escolhe qualquer processo (de qualquer tipo e situação) para copiar como provisão sem invoice. */
function DialogoBaseProvisao({ aoFechar }: { aoFechar: () => void }) {
  const navegar = useNavigate();
  const tipos = useTipos();
  const [tipo, setTipo] = useState("");
  const [texto, setTexto] = useState("");
  const [busca, setBusca] = useState("");
  const [pagina, setPagina] = useState(1);

  const bases = useQuery({
    queryKey: ["importacoes", "bases", tipo, busca, pagina],
    queryFn: () =>
      api.get<Pagina<ImportacaoResumo>>(`/importacoes${query({ tipo, q: busca, pagina, tamanho: TAMANHO_BASES })}`),
    placeholderData: (anterior) => anterior,
  });

  return (
    <Dialogo
      aberto
      titulo="Provisão sem invoice"
      aoFechar={aoFechar}
      rodape={
        <button type="button" className="botao botao-texto" onClick={aoFechar}>
          Cancelar
        </button>
      }
    >
      <p>
        Escolha o processo que servirá de base. Os dados e o câmbio dele são copiados para uma nova importação, que
        você revisa antes de salvar.
      </p>
      <form
        className="form-dialogo"
        onSubmit={(e) => {
          e.preventDefault();
          setBusca(texto.trim());
          setPagina(1);
        }}
      >
        <div className="campo">
          <label htmlFor="base-tipo">Tipo</label>
          <select
            id="base-tipo"
            className="entrada"
            value={tipo}
            onChange={(e) => {
              setTipo(e.target.value);
              setPagina(1);
            }}
          >
            <option value="">Todos</option>
            {tipos.data?.map((t) => (
              <option key={t.id} value={t.codigo}>
                {t.nome}
              </option>
            ))}
          </select>
        </div>
        <div className="campo">
          <label htmlFor="base-q">Buscar</label>
          <input
            id="base-q"
            className="entrada"
            placeholder="IP, invoice, IMP-00012 ou observação"
            value={texto}
            onChange={(e) => setTexto(e.target.value)}
          />
        </div>
        <div>
          <button type="submit" className="botao">
            Buscar
          </button>
        </div>
      </form>

      {bases.isLoading && <Carregando />}
      <AvisoErro erro={bases.error} />
      {bases.data && bases.data.itens.length === 0 && <p className="suave">Nenhum processo encontrado.</p>}
      {bases.data && bases.data.itens.length > 0 && (
        <>
          <div className="tabela-rolagem">
            <table className="tabela tabela-compacta">
              <caption className="sr-only">Processos que podem servir de base</caption>
              <thead>
                <tr>
                  <th scope="col">Processo</th>
                  <th scope="col">IP</th>
                  <th scope="col">Data</th>
                  {!tipo && <th scope="col">Tipo</th>}
                  <th scope="col">Situação</th>
                  <th scope="col">
                    <span className="sr-only">Ação</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {bases.data.itens.map((i) => (
                  <tr key={i.id}>
                    <td className="processo">{i.numero_processo}</td>
                    <td>{i.numero_ip ?? <span className="suave">–</span>}</td>
                    <td>{data(i.data_referencia)}</td>
                    {!tipo && <td>{i.tipo_importacao.nome}</td>}
                    <td>
                      <Status status={i.status} desatualizado={i.calculo_desatualizado} />
                    </td>
                    <td>
                      <button
                        type="button"
                        className="botao botao-pequeno"
                        onClick={() => navegar(`/importacoes/nova?base=${i.id}`)}
                        aria-label={`Usar ${i.numero_processo} como base`}
                      >
                        Usar
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Paginacao pagina={pagina} tamanho={TAMANHO_BASES} total={bases.data.total} aoMudar={setPagina} />
        </>
      )}
    </Dialogo>
  );
}
