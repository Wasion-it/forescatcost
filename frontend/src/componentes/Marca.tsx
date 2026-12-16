import logoWasion from "../assets/wasion-america.png";

interface MarcaProps {
  /** Exibe o subtítulo do sistema abaixo da logo institucional. */
  subtitulo?: string;
  tamanho?: "compacta" | "padrao" | "grande";
  className?: string;
}

/** Identidade institucional da Wasion América reutilizável no cabeçalho lateral, login e barra móvel. */
export function MarcaWasion({ subtitulo, tamanho = "padrao", className = "" }: MarcaProps) {
  return (
    <span className={`marca-wasion marca-${tamanho}${className ? ` ${className}` : ""}`}>
      <img
        src={logoWasion}
        alt="Wasion América"
        className="marca-logo"
        width={2016}
        height={408}
        decoding="async"
      />
      {subtitulo && <span className="marca-sistema">{subtitulo}</span>}
    </span>
  );
}
