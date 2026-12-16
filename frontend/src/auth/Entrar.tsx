import { useState, type FormEvent } from "react";
import { Navigate } from "react-router-dom";
import { AvisoErro } from "../componentes/comuns";
import { MarcaWasion } from "../componentes/Marca";
import { useAuth } from "./Autenticacao";

export function Entrar() {
  const { usuario, entrar } = useAuth();
  const [login, setLogin] = useState("");
  const [senha, setSenha] = useState("");
  const [mostrarSenha, setMostrarSenha] = useState(false);
  const [erro, setErro] = useState<unknown>(null);
  const [enviando, setEnviando] = useState(false);

  if (usuario) return <Navigate to="/" replace />;

  async function enviar(e: FormEvent) {
    e.preventDefault();
    setErro(null);
    setEnviando(true);
    try {
      await entrar(login.trim(), senha);
    } catch (err) {
      setErro(err);
    } finally {
      setEnviando(false);
    }
  }

  return (
    <div className="entrada-tela">
      <div className="entrada-palco">
        <section className="entrada-cartao">
          <div className="entrada-marca">
            <MarcaWasion tamanho="padrao" />
          </div>

          <h1 className="entrada-titulo">Login</h1>

          <form onSubmit={enviar} noValidate>
            <div className="campo">
              <label htmlFor="login">Usuário</label>
              <div className="entrada-icone-caixa">
                <input
                  id="login"
                  className="entrada entrada-login"
                  type="text"
                  autoComplete="username"
                  autoCapitalize="none"
                  spellCheck={false}
                  value={login}
                  onChange={(e) => setLogin(e.target.value)}
                  required
                />
                <span className="entrada-icone-fixo" aria-hidden="true">
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round">
                    <circle cx="12" cy="8" r="4" />
                    <path d="M5 20a7 7 0 0 1 14 0" />
                  </svg>
                </span>
              </div>
            </div>

            <div className="campo">
              <label htmlFor="senha">Senha</label>
              <div className="entrada-icone-caixa">
                <input
                  id="senha"
                  className="entrada entrada-login"
                  type={mostrarSenha ? "text" : "password"}
                  autoComplete="current-password"
                  value={senha}
                  onChange={(e) => setSenha(e.target.value)}
                  required
                />
                <button
                  type="button"
                  className="entrada-icone-botao"
                  onClick={() => setMostrarSenha((v) => !v)}
                  aria-label={mostrarSenha ? "Ocultar senha" : "Mostrar senha"}
                  title={mostrarSenha ? "Ocultar senha" : "Mostrar senha"}
                >
                  {mostrarSenha ? (
                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                      <path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94" />
                      <path d="M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19" />
                      <line x1="1" x2="23" y1="1" y2="23" />
                    </svg>
                  ) : (
                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                      <path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7-10-7-10-7Z" />
                      <circle cx="12" cy="12" r="3" />
                    </svg>
                  )}
                </button>
              </div>
            </div>

            <AvisoErro erro={erro} />

            <button className="botao botao-primario entrada-submit" type="submit" disabled={enviando || !login.trim() || !senha}>
              {enviando ? "Entrando…" : "Entrar"}
            </button>
          </form>
        </section>

        <section className="entrada-ilustracao" aria-hidden="true">
          <IlustracaoProvisionamento />
        </section>
      </div>
    </div>
  );
}

function IlustracaoProvisionamento() {
  return (
    <svg viewBox="0 0 440 360" fill="none" xmlns="http://www.w3.org/2000/svg">
      <defs>
        <linearGradient id="painel-base" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="#ffffff" />
          <stop offset="100%" stopColor="#eef4fd" />
        </linearGradient>
        <linearGradient id="barra-ambar" x1="0" y1="0" x2="0.6" y2="1">
          <stop offset="0%" stopColor="#f7b348" />
          <stop offset="100%" stopColor="#e28b17" />
        </linearGradient>
        <linearGradient id="barra-azul-clara" x1="0" y1="0" x2="0.6" y2="1">
          <stop offset="0%" stopColor="#6589d6" />
          <stop offset="100%" stopColor="#3c63b8" />
        </linearGradient>
        <linearGradient id="barra-azul" x1="0" y1="0" x2="0.6" y2="1">
          <stop offset="0%" stopColor="#355db3" />
          <stop offset="100%" stopColor="#1b397e" />
        </linearGradient>
        <linearGradient id="barra-marinho" x1="0" y1="0" x2="0.6" y2="1">
          <stop offset="0%" stopColor="#2c467d" />
          <stop offset="100%" stopColor="#172a54" />
        </linearGradient>
        <linearGradient id="selo-dourado" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="#fad089" />
          <stop offset="100%" stopColor="#eb9b28" />
        </linearGradient>
        <linearGradient id="selo-azul" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="#dce8fc" />
          <stop offset="100%" stopColor="#bdd1f6" />
        </linearGradient>
        <filter id="sombra-suave" x="-20%" y="-20%" width="140%" height="150%">
          <feDropShadow dx="0" dy="10" stdDeviation="12" floodColor="#1c356e" floodOpacity="0.1" />
        </filter>
        <filter id="sombra-vidro" x="-20%" y="-20%" width="140%" height="150%">
          <feDropShadow dx="0" dy="12" stdDeviation="14" floodColor="#182f63" floodOpacity="0.14" />
        </filter>
      </defs>

      {/* Órbitas sutis de rota global e ciclo de competência */}
      <circle cx="226" cy="184" r="136" stroke="#dce6f6" strokeWidth="1" />
      <circle cx="226" cy="184" r="104" stroke="#d3e0f4" strokeWidth="1" strokeDasharray="3 4" />

      {/* Painel central de projeção e barras mensais de provisão */}
      <g filter="url(#sombra-suave)">
        <rect x="116" y="106" width="220" height="162" rx="18" fill="url(#painel-base)" stroke="#ffffff" strokeWidth="1.5" />

        {/* Linhas de grade financeiras */}
        <line x1="138" x2="314" y1="142" y2="142" stroke="#e4ecf9" strokeWidth="1" />
        <line x1="138" x2="314" y1="178" y2="178" stroke="#e4ecf9" strokeWidth="1" />
        <line x1="138" x2="314" y1="214" y2="214" stroke="#e4ecf9" strokeWidth="1" />

        {/* Barras de provisão por competência */}
        <rect x="146" y="192" width="28" height="52" rx="7" fill="url(#barra-ambar)" />
        <rect x="188" y="170" width="28" height="74" rx="7" fill="url(#barra-azul-clara)" />
        <rect x="230" y="144" width="28" height="100" rx="7" fill="url(#barra-azul)" />
        <rect x="272" y="128" width="28" height="116" rx="7" fill="url(#barra-marinho)" />

        {/* Curva de tendência do forecast */}
        <path
          d="M160 180 C 180 168, 192 162, 202 156 C 218 147, 232 136, 244 130 C 258 123, 272 118, 286 114"
          stroke="#ea9318"
          strokeWidth="2.5"
          strokeLinecap="round"
        />
        <circle cx="160" cy="180" r="4" fill="#ffffff" stroke="#ea9318" strokeWidth="2.2" />
        <circle cx="202" cy="156" r="4" fill="#ffffff" stroke="#ea9318" strokeWidth="2.2" />
        <circle cx="244" cy="130" r="4" fill="#ffffff" stroke="#ea9318" strokeWidth="2.2" />
        <circle cx="286" cy="114" r="4.5" fill="#ea9318" stroke="#ffffff" strokeWidth="2" />
      </g>

      {/* Cartão flutuante esquerdo: Importação / Carga internacional */}
      <g transform="translate(64 68) rotate(-5)" filter="url(#sombra-suave)">
        <rect width="104" height="66" rx="12" fill="#ffffff" />
        <circle cx="26" cy="25" r="13" fill="url(#selo-dourado)" />
        {/* Ícone de container / remessa de importação */}
        <path
          d="M26 17.5 32.5 21.2V28.8L26 32.5 19.5 28.8V21.2L26 17.5Z"
          stroke="#ffffff"
          strokeWidth="1.7"
          strokeLinejoin="round"
        />
        <path d="M19.8 21.4 26 25l6.2-3.6M26 32.2V25" stroke="#ffffff" strokeWidth="1.5" strokeLinecap="round" />
        <rect x="46" y="19" width="44" height="5" rx="2.5" fill="#c7d6ef" />
        <rect x="46" y="28" width="30" height="4.5" rx="2.25" fill="#e2ebf9" />
        <rect x="15" y="47" width="74" height="5" rx="2.5" fill="#dce6f6" />
      </g>

      {/* Cartão flutuante direito: Alíquotas, impostos e câmbio */}
      <g transform="translate(278 72) rotate(5)" filter="url(#sombra-suave)">
        <rect width="102" height="64" rx="12" fill="#ffffff" />
        <circle cx="25" cy="25" r="12.5" fill="url(#selo-azul)" />
        {/* Ícone de percentual fiscal / alíquota */}
        <line x1="21" y1="29" x2="29" y2="21" stroke="#1e4296" strokeWidth="1.8" strokeLinecap="round" />
        <circle cx="21.5" cy="21.5" r="1.8" fill="#1e4296" />
        <circle cx="28.5" cy="28.5" r="1.8" fill="#1e4296" />
        <rect x="44" y="19" width="44" height="5" rx="2.5" fill="#c7d6ef" />
        <rect x="44" y="28" width="32" height="4.5" rx="2.25" fill="#f3b659" fillOpacity="0.85" />
        <rect x="14" y="46" width="72" height="5" rx="2.5" fill="#dce6f6" />
      </g>
      <circle cx="294" cy="68" r="7" fill="#fce4b8" />
      <circle cx="294" cy="68" r="3.8" fill="#ea9318" />

      {/* Cartão frontal translúcido: Fita de cálculo e conciliação da provisão */}
      <g filter="url(#sombra-vidro)">
        <rect
          x="136"
          y="238"
          width="180"
          height="62"
          rx="13"
          fill="#ffffff"
          fillOpacity="0.88"
          stroke="#ffffff"
          strokeWidth="1.5"
        />
        {/* Selo de dólar / provisão validada */}
        <rect x="150" y="252" width="34" height="34" rx="9" fill="#1e4296" />
        <path
          d="M167 259v20M171.2 263.2c0-1.9-1.9-3.2-4.2-3.2s-4.2 1.2-4.2 3c0 3.8 8.4 2.4 8.4 6.4 0 1.9-1.9 3.3-4.2 3.3s-4.2-1.3-4.2-3.2"
          stroke="#ffffff"
          strokeWidth="1.75"
          strokeLinecap="round"
        />
        {/* Barras cascata provisionado x margem */}
        <rect x="196" y="254" width="104" height="5.5" rx="2.75" fill="#c3d3ee" />
        <rect x="196" y="266" width="82" height="5" rx="2.5" fill="#dce6f6" />
        <rect x="196" y="278" width="58" height="5" rx="2.5" fill="url(#barra-ambar)" />
        <rect x="260" y="278" width="32" height="5" rx="2.5" fill="#355db3" fillOpacity="0.75" />
      </g>
    </svg>
  );
}
