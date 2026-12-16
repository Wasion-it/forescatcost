import { useEffect, useState, type ReactNode } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router-dom";
import { PERM, useAuth } from "../auth/Autenticacao";
import { MarcaWasion } from "./Marca";

type IconeId =
  | "painel"
  | "importacoes"
  | "provisoes"
  | "parametros"
  | "aliquotas"
  | "formulas"
  | "cadastros"
  | "usuarios"
  | "auditoria";

interface Item {
  para: string;
  rotulo: string;
  permissao: string;
  icone: IconeId;
}

const GRUPOS: { titulo: string; itens: Item[] }[] = [
  {
    titulo: "Operação",
    itens: [
      { para: "/", rotulo: "Início", permissao: PERM.provisaoLer, icone: "painel" },
      { para: "/importacoes", rotulo: "Importações", permissao: PERM.importacaoLer, icone: "importacoes" },
      { para: "/provisoes", rotulo: "Provisões", permissao: PERM.provisaoLer, icone: "provisoes" },
    ],
  },
  {
    titulo: "Regras de cálculo",
    itens: [
      { para: "/parametros", rotulo: "Parâmetros", permissao: PERM.parametroLer, icone: "parametros" },
      { para: "/aliquotas", rotulo: "Alíquotas", permissao: PERM.parametroLer, icone: "aliquotas" },
      { para: "/formulas", rotulo: "Fórmulas", permissao: PERM.parametroLer, icone: "formulas" },
      { para: "/cadastros", rotulo: "Parceiros e terminais", permissao: PERM.parametroLer, icone: "cadastros" },
    ],
  },
  {
    titulo: "Administração",
    itens: [
      { para: "/usuarios", rotulo: "Usuários", permissao: PERM.usuarioGerir, icone: "usuarios" },
      { para: "/auditoria", rotulo: "Auditoria", permissao: PERM.auditoriaLer, icone: "auditoria" },
    ],
  },
];

const ROTULOS_ROTA: Record<string, string> = {
  importacoes: "Importações",
  provisoes: "Provisões",
  parametros: "Parâmetros",
  aliquotas: "Alíquotas",
  formulas: "Fórmulas",
  cadastros: "Parceiros e terminais",
  usuarios: "Usuários",
  auditoria: "Auditoria",
};

function IconeMenu({ nome }: { nome: IconeId }): ReactNode {
  const props = {
    width: 17,
    height: 17,
    viewBox: "0 0 24 24",
    fill: "none",
    stroke: "currentColor",
    strokeWidth: 1.85,
    strokeLinecap: "round" as const,
    strokeLinejoin: "round" as const,
    "aria-hidden": true,
    className: "trilho-icone",
  };
  switch (nome) {
    case "painel":
      return (
        <svg {...props}>
          <rect x="3" y="3" width="7.5" height="7.5" rx="1.5" />
          <rect x="13.5" y="3" width="7.5" height="7.5" rx="1.5" />
          <rect x="3" y="13.5" width="7.5" height="7.5" rx="1.5" />
          <rect x="13.5" y="13.5" width="7.5" height="7.5" rx="1.5" />
        </svg>
      );
    case "importacoes":
      return (
        <svg {...props}>
          <path d="M21 8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16Z" />
          <path d="m3.3 7 8.7 5 8.7-5" />
          <path d="M12 22V12" />
        </svg>
      );
    case "provisoes":
      return (
        <svg {...props}>
          <rect x="3" y="4" width="18" height="17" rx="2" />
          <path d="M16 2v4M8 2v4M3 10h18" />
          <path d="M8 14h3M13 14h3M8 17.5h3M13 17.5h3" />
        </svg>
      );
    case "parametros":
      return (
        <svg {...props}>
          <line x1="4" x2="10" y1="6" y2="6" />
          <line x1="14" x2="20" y1="6" y2="6" />
          <circle cx="12" cy="6" r="2" />
          <line x1="4" x2="14" y1="12" y2="12" />
          <line x1="18" x2="20" y1="12" y2="12" />
          <circle cx="16" cy="12" r="2" />
          <line x1="4" x2="6" y1="18" y2="18" />
          <line x1="10" x2="20" y1="18" y2="18" />
          <circle cx="8" cy="18" r="2" />
        </svg>
      );
    case "aliquotas":
      return (
        <svg {...props}>
          <line x1="19" x2="5" y1="5" y2="19" />
          <circle cx="6.5" cy="6.5" r="2.5" />
          <circle cx="17.5" cy="17.5" r="2.5" />
        </svg>
      );
    case "formulas":
      return (
        <svg {...props}>
          <path d="M15 4h-2a3 3 0 0 0-3 3v10a3 3 0 0 1-3 3H5" />
          <path d="M6 11h7" />
          <path d="m15 13 5 6M20 13l-5 6" />
        </svg>
      );
    case "cadastros":
      return (
        <svg {...props}>
          <path d="M3 21h18" />
          <path d="M5 21V7l8-4v18" />
          <path d="M19 21V11l-6-4" />
          <path d="M9 9v.01M9 13v.01M9 17v.01" />
        </svg>
      );
    case "usuarios":
      return (
        <svg {...props}>
          <path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2" />
          <circle cx="9" cy="7" r="4" />
          <path d="M22 21v-2a4 4 0 0 0-3-3.87" />
          <path d="M16 3.13a4 4 0 0 1 0 7.75" />
        </svg>
      );
    case "auditoria":
      return (
        <svg {...props}>
          <path d="M12 8v4l2.5 2.5" />
          <path d="M3.05 11a9 9 0 1 1 .5 4m-.5 5v-5h5" />
        </svg>
      );
  }
}

function saudacaoAtual(agora: Date): string {
  const h = agora.getHours();
  if (h < 12) return "Bom dia";
  if (h < 18) return "Boa tarde";
  return "Boa noite";
}

function dataExtenso(agora: Date): string {
  const texto = agora.toLocaleDateString("pt-BR", {
    weekday: "long",
    day: "numeric",
    month: "long",
  });
  return texto.charAt(0).toUpperCase() + texto.slice(1);
}

function iniciaisUsuario(nome?: string): string {
  if (!nome) return "WA";
  const partes = nome.trim().split(/\s+/).filter(Boolean);
  if (partes.length === 1) return partes[0].slice(0, 2).toUpperCase();
  return `${partes[0][0]}${partes[partes.length - 1][0]}`.toUpperCase();
}

function primeiroNome(nome?: string): string {
  if (!nome) return "Wasion";
  return nome.trim().split(/\s+/)[0];
}

export function Layout() {
  const { usuario, pode, sair } = useAuth();
  const [aberto, setAberto] = useState(false);
  const local = useLocation();
  const segmento = local.pathname.split("/")[1] || "";
  const noInicio = local.pathname === "/";
  const agora = new Date();

  useEffect(() => {
    setAberto(false);
  }, [local.pathname]);

  return (
    <div className="app">
      {aberto && <div className="trilho-fundo" aria-hidden="true" onClick={() => setAberto(false)} />}

      <aside className="trilho" data-aberto={aberto} aria-label="Navegação principal">
        <div className="trilho-topo">
          <NavLink to="/" className="marca" onClick={() => setAberto(false)}>
            <MarcaWasion tamanho="padrao" />
          </NavLink>
        </div>

        <nav>
          {GRUPOS.map((g, idx) => {
            const visiveis = g.itens.filter((i) => pode(i.permissao));
            if (visiveis.length === 0) return null;
            return (
              <div className="trilho-grupo" key={g.titulo}>
                {idx > 0 && <p id={`grupo-${g.titulo}`}>{g.titulo}</p>}
                <ul aria-labelledby={idx > 0 ? `grupo-${g.titulo}` : undefined}>
                  {visiveis.map((i) => (
                    <li key={i.para}>
                      <NavLink to={i.para} end={i.para === "/"} onClick={() => setAberto(false)}>
                        <IconeMenu nome={i.icone} />
                        <span>{i.rotulo}</span>
                      </NavLink>
                    </li>
                  ))}
                </ul>
              </div>
            );
          })}
        </nav>

        <div className="trilho-rodape">
          <div className="trilho-usuario">
            <span className="usuario-avatar" aria-hidden="true">
              {iniciaisUsuario(usuario?.nome)}
            </span>
            <div className="usuario-dados">
              <strong title={usuario?.nome}>{usuario?.nome}</strong>
              <span title={usuario?.email || usuario?.perfis.map((p) => p.nome).join(", ")}>
                {usuario?.email || usuario?.perfis.map((p) => p.nome).join(", ")}
              </span>
            </div>
            <button type="button" className="usuario-sair" onClick={sair} aria-label="Sair do sistema" title="Sair">
              <svg
                width="17"
                height="17"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.9"
                strokeLinecap="round"
                strokeLinejoin="round"
                aria-hidden="true"
              >
                <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" />
                <polyline points="16 17 21 12 16 7" />
                <line x1="21" x2="9" y1="12" y2="12" />
              </svg>
            </button>
          </div>
        </div>
      </aside>

      <div className="area-principal">
        <header className={`barra-topo${noInicio ? " barra-topo-inicio" : ""}`}>
          <div className="barra-topo-esquerda">
            <button
              type="button"
              className="botao menu-movel"
              aria-expanded={aberto}
              aria-label="Abrir navegação"
              onClick={() => setAberto((a) => !a)}
            >
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
                <line x1="3" x2="21" y1="6" y2="6" />
                <line x1="3" x2="21" y1="12" y2="12" />
                <line x1="3" x2="21" y1="18" y2="18" />
              </svg>
              <span>Menu</span>
            </button>

            {noInicio ? (
              <h1 className="saudacao-titulo">
                {saudacaoAtual(agora)}, {primeiroNome(usuario?.nome)}
              </h1>
            ) : (
              <nav className="migalhas" aria-label="Localização">
                <Link to="/">Início</Link>
                <span aria-hidden="true">/</span>
                <span>{ROTULOS_ROTA[segmento] ?? "Forecast"}</span>
              </nav>
            )}
          </div>

          <time className="barra-topo-data" dateTime={agora.toISOString().slice(0, 10)}>
            {dataExtenso(agora)}
          </time>
          <Link to="/" className="marca-movel" aria-label="Wasion América — Início">
            <MarcaWasion tamanho="compacta" />
          </Link>
        </header>

        <main className="conteudo" id="conteudo" key={segmento}>
          <Outlet />
        </main>
      </div>
    </div>
  );
}
