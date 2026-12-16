import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { PERM, useAuth } from "../auth/Autenticacao";
import { AvisoErro, Carregando } from "../componentes/comuns";
import { api } from "../lib/api";
import { brl, brlCompacto, mesCurto, mesLongo } from "../lib/formato";
import type { Dashboard } from "../lib/tipos";

const CORES_TIPO: Record<string, string> = {
  INDUSTRIALIZACAO: "var(--azul)",
  USO_CONSUMO: "var(--ambar)",
  ADICIONAR_ATIVO: "var(--folha)",
};

const NATUREZAS: Record<string, string> = {
  IMPOSTO: "Impostos",
  TAXA: "Taxas",
  LOGISTICA: "Frete, transporte e armazenagem",
  SERVICO: "Serviços",
};

export function Painel() {
  const { pode } = useAuth();
  const d = useQuery({ queryKey: ["dashboard"], queryFn: () => api.get<Dashboard>("/dashboard") });

  if (d.isLoading) return <Carregando />;
  if (d.error || !d.data) return <AvisoErro erro={d.error} />;

  const { kpis, serie, por_tipo, composicao, competencia_atual, importacoes_por_mes } = d.data;
  const indiceAtual = serie.findIndex((s) => s.competencia === competencia_atual);
  const proximo = indiceAtual >= 0 ? serie[indiceAtual + 1]?.competencia : undefined;
  const totalComposicao = composicao.reduce((s, c) => s + Number(c.valor), 0);
  const totalSerie = serie.reduce((s, m) => s + Number(m.total), 0);
  const maxTipo = Math.max(1, ...por_tipo.map((t) => Number(t.valor)));
  const totalTipos = por_tipo.reduce((s, t) => s + Number(t.valor), 0);
  const ipsMesAtual = importacoes_por_mes.find((m) => m.mes === competencia_atual)?.quantidade ?? 0;
  const calculadosEmDia = Math.max(0, kpis.processos_ativos - kpis.rascunhos - kpis.desatualizados);

  const temDesatualizados = kpis.desatualizados > 0;
  const temRascunhos = kpis.rascunhos > 0;

  let tituloBanner = "Nenhuma pendência de cálculo aguarda ação";
  let subtituloBanner = "Todos os processos ativos estão calculados e refletidos na provisão vigente.";
  let rotaFila = "/provisoes";
  let rotuloFila = "Abrir provisões";

  if (temDesatualizados) {
    tituloBanner =
      kpis.desatualizados === 1
        ? "1 processo aguarda recálculo de provisão"
        : `${kpis.desatualizados} processos aguardam recálculo de provisão`;
    subtituloBanner = temRascunhos
      ? `${kpis.rascunhos} ${kpis.rascunhos === 1 ? "outro processo está em rascunho" : "outros processos estão em rascunho"} sem cálculo inicial.`
      : "Dados ou parâmetros mudaram após a última versão calculada.";
    rotaFila = "/importacoes?status=DESATUALIZADO";
    rotuloFila = "Revisar recálculos";
  } else if (temRascunhos) {
    tituloBanner =
      kpis.rascunhos === 1
        ? "1 processo em rascunho aguarda o primeiro cálculo"
        : `${kpis.rascunhos} processos em rascunho aguardam o primeiro cálculo`;
    subtituloBanner = "Os demais processos ativos já estão incorporados na provisão mensal.";
    rotaFila = "/importacoes?status=RASCUNHO";
    rotuloFila = "Abrir rascunhos";
  }

  return (
    <div className="painel-inicio">
      <section className="painel painel-decisao" aria-label="Situação operacional">
        <div className="painel-decisao-texto">
          <h2>{tituloBanner}</h2>
          <p className="suave">{subtituloBanner}</p>
        </div>
        <div className="acoes">
          <Link to={rotaFila} className="botao">
            {rotuloFila}
          </Link>
          {pode(PERM.importacaoEditar) && (
            <Link to="/importacoes/nova" className="botao botao-primario">
              Nova importação
            </Link>
          )}
        </div>
      </section>

      <section className="faixa-kpis" aria-label="Indicadores principais">
        <div className="kpi-celula">
          <span className="kpi-rotulo">Provisão de {mesCurto(competencia_atual)}</span>
          <strong className="kpi-valor num">{brl(kpis.provisao_mes_atual)}</strong>
          <span className="kpi-detalhe">
            {ipsMesAtual > 0
              ? `${ipsMesAtual} ${ipsMesAtual === 1 ? "IP registrada" : "IPs registradas"} no mês`
              : "Competência atual"}
          </span>
        </div>

        <div className="kpi-celula">
          <span className="kpi-rotulo">Próxima competência</span>
          <strong className="kpi-valor num">{brl(kpis.provisao_proximo_mes)}</strong>
          <span className="kpi-detalhe">{proximo ? mesLongo(proximo) : "Mês seguinte"}</span>
        </div>

        <div className="kpi-celula">
          <span className="kpi-rotulo">Horizonte 12 meses</span>
          <strong className="kpi-valor num">{brlCompacto(totalSerie)}</strong>
          <span className="kpi-detalhe">{brl(totalSerie)} no período</span>
        </div>

        <Link to="/importacoes" className="kpi-celula kpi-link">
          <span className="kpi-rotulo">Processos ativos</span>
          <strong className="kpi-valor num">{kpis.processos_ativos}</strong>
          <span className="kpi-detalhe">{calculadosEmDia} com cálculo em dia</span>
        </Link>

        <Link to="/importacoes?status=DESATUALIZADO" className="kpi-celula kpi-link">
          <span className="kpi-rotulo">Recálculos pendentes</span>
          <strong className={`kpi-valor num${temDesatualizados ? " kpi-alerta" : ""}`}>{kpis.desatualizados}</strong>
          <span className="kpi-detalhe">{temDesatualizados ? "Exigem revisão do PCM" : "Sem pendências"}</span>
        </Link>

        <Link to="/importacoes?status=RASCUNHO" className="kpi-celula kpi-link">
          <span className="kpi-rotulo">Rascunhos abertos</span>
          <strong className="kpi-valor num">{kpis.rascunhos}</strong>
          <span className="kpi-detalhe">{temRascunhos ? "Sem cálculo registrado" : "Nenhum em aberto"}</span>
        </Link>
      </section>

      <section className="painel" aria-labelledby="t-serie">
        <div className="painel-topo">
          <div>
            <h2 id="t-serie">Provisão por competência</h2>
            <p className="painel-subtitulo">Desembolso mensal projetado por finalidade de importação nos 12 meses exibidos.</p>
          </div>
          <ul className="legenda">
            {por_tipo.map((t) => (
              <li key={t.codigo}>
                <span className="legenda-cor" style={{ background: CORES_TIPO[t.codigo] ?? "var(--azul-medio)" }} aria-hidden="true" />
                {t.nome}
              </li>
            ))}
          </ul>
        </div>
        <div className="painel-corpo">
          <GraficoMensal dados={d.data} />
        </div>
      </section>

      <div className="painel-colunas">
        <section className="painel" aria-labelledby="t-tipos">
          <div className="painel-topo">
            <div>
              <h2 id="t-tipos">Provisão por tipo de importação</h2>
              <p className="painel-subtitulo">Volume acumulado no horizonte de 12 meses conforme regime tributário.</p>
            </div>
          </div>
          <div className="painel-corpo">
            <div className="barras-horizontais">
              {por_tipo.map((t) => {
                const valor = Number(t.valor);
                const pctLargura = maxTipo > 0 ? (valor / maxTipo) * 100 : 0;
                const pctTotal = totalTipos > 0 ? ((valor / totalTipos) * 100).toFixed(1).replace(".", ",") : "0,0";
                return (
                  <div className="barra-item" key={t.codigo}>
                    <div className="barra-cabecalho">
                      <span className="barra-nome">
                        <span className="legenda-cor" style={{ background: CORES_TIPO[t.codigo] ?? "var(--azul)" }} aria-hidden="true" />
                        {t.nome}
                      </span>
                      <span className="barra-numeros num">
                        <span className="suave">{pctTotal}%</span>
                        <strong>{brl(t.valor)}</strong>
                      </span>
                    </div>
                    <div className="barra-trilha" aria-hidden="true">
                      <span
                        className="barra-preenchimento"
                        style={{
                          width: `${valor > 0 ? Math.max(pctLargura, 2) : 0}%`,
                          background: CORES_TIPO[t.codigo] ?? "var(--azul)",
                        }}
                      />
                    </div>
                  </div>
                );
              })}
            </div>
            <p className="suave nota">
              IPs registradas por competência:{" "}
              {importacoes_por_mes
                .filter((m) => m.quantidade > 0)
                .map((m) => `${mesCurto(m.mes)} (${m.quantidade})`)
                .join(", ") || "nenhuma"}
              .
            </p>
          </div>
        </section>

        <section className="painel" aria-labelledby="t-composicao">
          <div className="painel-topo">
            <div>
              <h2 id="t-composicao">Composição da despesa</h2>
              <p className="painel-subtitulo">Participação de impostos, taxas, logística e serviços no desembolso previsto.</p>
            </div>
          </div>
          <div className="painel-corpo">
            <div className="composicao-barra" aria-hidden="true">
              {composicao.map((c) => (
                <span key={c.natureza} className={`comp-${c.natureza.toLowerCase()}`} style={{ flexGrow: Number(c.valor) }} />
              ))}
            </div>
            <table className="tabela tabela-compacta">
              <caption className="sr-only">Composição da provisão por natureza</caption>
              <tbody>
                {composicao.map((c) => (
                  <tr key={c.natureza}>
                    <td>
                      <span className={`legenda-cor comp-${c.natureza.toLowerCase()}`} aria-hidden="true" />{" "}
                      {NATUREZAS[c.natureza] ?? c.natureza}
                    </td>
                    <td className="num suave">
                      {totalComposicao ? `${((Number(c.valor) / totalComposicao) * 100).toFixed(1).replace(".", ",")}%` : "–"}
                    </td>
                    <td className="num">
                      <strong>{brl(c.valor)}</strong>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      </div>
    </div>
  );
}

function GraficoMensal({ dados }: { dados: Dashboard }) {
  const { serie, competencia_atual, por_tipo, importacoes_por_mes } = dados;
  const largura = 960;
  const altura = 268;
  const margem = { topo: 18, base: 46, esquerda: 92, direita: 12 };
  const max = Math.max(1, ...serie.map((s) => Number(s.total)));
  const escala = (v: number) => ((altura - margem.topo - margem.base) * v) / max;
  const passo = (largura - margem.esquerda - margem.direita) / serie.length;
  const larguraBarra = Math.min(42, passo * 0.54);
  const tipos = por_tipo.map((t) => t.codigo);
  const marcas = [0, 0.25, 0.5, 0.75, 1].map((f) => f * max);
  const contagem = Object.fromEntries(importacoes_por_mes.map((m) => [m.mes, m.quantidade]));

  return (
    <figure className="grafico">
      <div className="grafico-area">
        <svg viewBox={`0 0 ${largura} ${altura}`} role="img" aria-labelledby="grafico-desc" preserveAspectRatio="xMidYMid meet">
          <desc id="grafico-desc">Barras empilhadas com a provisão mensal por tipo de importação. Os valores estão na tabela abaixo.</desc>
          {marcas.map((m) => {
            const y = altura - margem.base - escala(m);
            return (
              <g key={m}>
                <line x1={margem.esquerda} x2={largura - margem.direita} y1={y} y2={y} className="grade-linha" />
                <text x={margem.esquerda - 10} y={y + 4} textAnchor="end" className="eixo">
                  {m === 0 ? "0" : brlCompacto(m)}
                </text>
              </g>
            );
          })}
          {serie.map((s, i) => {
            const x = margem.esquerda + passo * i + (passo - larguraBarra) / 2;
            let y = altura - margem.base;
            const atual = s.competencia === competencia_atual;
            const futuro = s.competencia > competencia_atual;
            const segmentosPositivos = tipos.filter((t) => Number(s.por_tipo[t] ?? 0) > 0);
            const topoTipo = segmentosPositivos[segmentosPositivos.length - 1];

            return (
              <g key={s.competencia} className={futuro ? "barra-futura" : undefined}>
                {atual && (
                  <rect
                    x={margem.esquerda + passo * i + 3}
                    y={margem.topo - 8}
                    width={passo - 6}
                    height={altura - margem.topo - margem.base + 8}
                    className="mes-atual"
                  />
                )}
                {tipos.map((t) => {
                  const h = escala(Number(s.por_tipo[t] ?? 0));
                  y -= h;
                  if (h <= 0) return null;
                  const ehTopo = t === topoTipo;
                  return (
                    <rect
                      key={t}
                      x={x}
                      y={y}
                      width={larguraBarra}
                      height={h}
                      rx={ehTopo ? 3 : 0}
                      fill={CORES_TIPO[t] ?? "var(--azul-medio)"}
                    />
                  );
                })}
                <text x={x + larguraBarra / 2} y={altura - margem.base + 19} textAnchor="middle" className={atual ? "eixo eixo-atual" : "eixo"}>
                  {mesCurto(s.competencia)}
                </text>
                <text x={x + larguraBarra / 2} y={altura - margem.base + 35} textAnchor="middle" className="eixo eixo-fraco">
                  {contagem[s.competencia] ? `${contagem[s.competencia]} IP` : ""}
                </text>
              </g>
            );
          })}
        </svg>
      </div>
      <details className="grafico-dados">
        <summary>Ver valores em tabela</summary>
        <div className="tabela-rolagem">
          <table className="tabela tabela-compacta">
            <thead>
              <tr>
                <th scope="col">Competência</th>
                {por_tipo.map((t) => (
                  <th scope="col" className="num" key={t.codigo}>
                    {t.nome}
                  </th>
                ))}
                <th scope="col" className="num">
                  Total
                </th>
              </tr>
            </thead>
            <tbody>
              {serie.map((s) => (
                <tr key={s.competencia}>
                  <th scope="row">{mesCurto(s.competencia)}</th>
                  {por_tipo.map((t) => (
                    <td className="num" key={t.codigo}>
                      {brl(s.por_tipo[t.codigo] ?? 0)}
                    </td>
                  ))}
                  <td className="num">{brl(s.total)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </figure>
  );
}
