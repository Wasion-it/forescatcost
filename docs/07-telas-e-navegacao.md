# 07. Telas e Fluxo de Navegação

## 1. Mapa de telas

| ID | Tela | Perfis | Release |
|----|------|--------|---------|
| T01 | Login (redirect SSO) | Todos | MVP |
| T02 | Dashboard | Todos | MVP (básico) |
| T03 | Lista de importações | PCM, Fin, Admin | MVP |
| T04 | Cadastro / edição de importação | PCM | MVP |
| T05 | Detalhe da importação (resumo, memória, versões, auditoria) | Todos | MVP |
| T06 | Prévia de cálculo / confirmação de recálculo | PCM | MVP |
| T07 | Simulação de cenários | PCM, Fin | R1 |
| T08 | Provisão mensal | PCM, Fin | MVP |
| T09 | Provisão por IP | PCM, Fin | MVP |
| T10 | Provisão por tipo de importação | PCM, Fin | MVP |
| T11 | Fechamento de competência | Fin, Admin | R1 |
| T12 | Parâmetros gerais (com vigência) | PCM, Admin | MVP |
| T13 | Alíquotas de impostos | PCM, Admin | MVP |
| T14 | Transportadoras / despachantes / terminais | PCM, Admin | MVP |
| T15 | Componentes e fórmulas (editor, teste, aprovação) | Admin | R1 |
| T16 | Usuários e perfis | Admin | MVP |
| T17 | Auditoria | Fin, Admin | MVP |
| T18 | Configurações do sistema | Admin | MVP |

## 2. Navegação

Menu lateral fixo, agrupado por domínio. Os itens são exibidos conforme as permissões do usuário.

```mermaid
flowchart LR
    LOGIN[T01 Login SSO] --> DASH[T02 Dashboard]

    DASH --> IMP[Importações]
    DASH --> FIN[Financeiro]
    DASH --> PAR[Parâmetros]
    DASH --> ADM[Administração]

    IMP --> T03[T03 Lista]
    T03 -->|Nova / Editar| T04[T04 Formulário]
    T03 -->|Abrir| T05[T05 Detalhe]
    T04 -->|Salvar e calcular| T06[T06 Prévia do cálculo]
    T06 -->|Confirmar| T05
    T05 -->|Recalcular| T06
    T05 -->|Simular| T07[T07 Simulação]
    T05 -->|Editar| T04
    T05 -->|Cancelar processo| T05
    T05 -->|Fechar item da despesa| T05

    FIN --> T08[T08 Provisão mensal]
    FIN --> T09[T09 Provisão por IP]
    FIN --> T10[T10 Provisão por tipo]
    FIN --> T11[T11 Fechamento]
    T08 -->|drill-down| T09
    T09 -->|abrir processo| T05
    T08 & T09 & T10 -->|Exportar| XLS[(Excel)]

    PAR --> T12[T12 Parâmetros]
    PAR --> T13[T13 Alíquotas]
    PAR --> T14[T14 Cadastros de apoio]
    PAR --> T15[T15 Fórmulas]
    T12 -->|Avaliar impacto| LOTE[Recálculo em lote]

    ADM --> T16[T16 Usuários e perfis]
    ADM --> T17[T17 Auditoria]
    ADM --> T18[T18 Configurações]
```

## 3. Wireframes das telas principais

### T03: Lista de importações
```
┌───────────────────────────────────────────────────────────────────────────┐
│ Importações                                          [+ Nova importação]  │
├───────────────────────────────────────────────────────────────────────────┤
│ Período [01/10/26–31/10/26]  Tipo [Todos ▾]  Status [Todos ▾]  IP [_____] │
│ Transportadora [Todas ▾]                         [Limpar] [Filtrar]       │
├──────────┬──────────────┬──────────┬──────────┬───────────┬───────────────┤
│ Processo │ IP           │ Data IP  │ Tipo     │ Status    │ Total prov.   │
├──────────┼──────────────┼──────────┼──────────┼───────────┼───────────────┤
│ IMP-0142 │ IP-26-0001   │ 16/10/26 │ Industr. │ Calculado │ R$ 98.430,12  │
│ IMP-0143 │ (prevista)   │ 25/10/26 │ Uso/Cons │ Rascunho  │ –             │
│ IMP-0144 │ 26/1234590-1 │ 03/10/26 │ Industr. │ ⚠ Desatual│ R$ 41.220,00  │
└──────────┴──────────────┴──────────┴──────────┴───────────┴───────────────┘
  ◀ 1 2 3 ▶                                    Total filtrado: R$ 139.650,12
```
O status "Desatualizado" indica dados ou parâmetros alterados depois do último cálculo. O ícone sempre vem acompanhado de texto, nunca só cor.

"Exportar Excel (n processos)", no cabeçalho, baixa uma planilha com todos os processos dos filtros aplicados, de todas as páginas (`GET /api/v1/importacoes/excel`, mesmos filtros da lista, até 500 processos). A aba "Resumo" traz uma linha por processo (IP, invoice, data, tipo, modal, situação, provisionado, provisionado + 20%, realizado, diferença e itens pendentes), com o total sem cancelados; o número do processo leva à aba dele. Cada processo calculado tem uma aba igual à exportação individual do detalhe, com os itens da despesa separados; processos sem cálculo aparecem só no resumo.

"Provisão sem invoice", no cabeçalho (quem pode editar importações), abre um diálogo para escolher o processo base: qualquer processo, de qualquer tipo e situação, com filtro por tipo e a mesma busca da lista (IP, invoice, IMP-00012 ou observação). "Usar" abre o formulário T04 em `/importacoes/nova?base=<id>`. Na lista, a coluna Invoice dessas provisões mostra "Provisão sem invoice" até o número da invoice ser informado.

### T04: Formulário de importação (seções em abas ou acordeão)
```
┌─ Nova importação ─────────────────────────────────────────────────────────┐
│ [1 Dados gerais] [2 Valores e câmbio] [3 Logística] [4 Impostos] [5 Obs.] │
├───────────────────────────────────────────────────────────────────────────┤
│ 2 Valores e câmbio                                                        │
│  Invoice   [  250.000,00 ] Moeda [CNY ▾]   Taxa CNY [ 0,7512 ] (PTAX ↻)   │
│  Frete     [    4.800,00 ] Moeda [USD ▾]   Taxa USD [ 5,4210 ]            │
│  Seguro    [        0,00 ] Moeda [USD ▾]                                  │
│  Siscomex  [      154,23 ]                                                │
│  ┌ Prévia em BRL ───────────────────────────────────────────────┐         │
│  │ Invoice R$ 187.800,00 · Frete R$ 26.020,80 · CIF R$ 213.975,03│         │
│  └──────────────────────────────────────────────────────────────┘         │
├───────────────────────────────────────────────────────────────────────────┤
│                         [Cancelar] [Salvar rascunho] [Salvar e calcular]  │
└───────────────────────────────────────────────────────────────────────────┘
```

Provisão sem invoice (`/importacoes/nova?base=<id>`): o título vira "Nova provisão sem invoice" e o formulário vem preenchido com os dados do processo base, inclusive o câmbio (taxas USD e CNY): tipo, modal, valores e moedas da invoice e do frete, taxa de liberação, itens, containers, pesos, transportadora, despachante e terminal. Ficam em branco o número da IP, o número da invoice, a data prevista, a Taxa Siscomex e a armazenagem aérea (o sistema estima as duas) e as observações; a data da IP vem com a data de hoje. Vínculos do processo base que hoje estejam inativos ficam em branco, com aviso. Um aviso no topo indica o processo base. Ao salvar, o processo novo nasce em rascunho com `origem_id` apontando o base, e o cálculo usa os parâmetros vigentes, não os do processo base.

### T05: Detalhe da importação
```
┌─ IMP-0142 · IP-26-0001      · Industrialização · Marítimo ── [Calculado] ─┐
│ [Editar] [Recalcular] [Simular] [Fechar despesas] [Cancelar] [Exportar]   │
├───────────────────────────────────────────────────────────────────────────┤
│ [Resumo] [Memória de cálculo] [Versões (3)] [Auditoria]                   │
├───────────────────────────────────────────────────────────────────────────┤
│ Componente              │ Base         │ Alíq./Regra │ Valor      │ Comp. │
│ CIF (base)              │              │             │ 213.975,03 │  –    │
│ II                      │ 213.975,03   │ 0,00%       │       0,00 │ 10/26 │
│ PIS                     │ 213.975,03   │ x,xx%       │   x.xxx,xx │ 10/26 │
│ ...                     │              │             │            │       │
│ TCIF                    │ 12 itens     │ 45 + 250    │     790,00 │ 11/26 │
│ Transporte local        │ 2 cont.      │ 1.500+0,06% │   3.128,39 │ 10/26 │
│ Despachante             │ 1 IP         │ Industr.    │     715,00 │ 10/26 │
├─────────────────────────┴──────────────┴─────────────┴────────────┴───────┤
│ Total provisionado: R$ 98.430,12   Versão 3 · 17/10/26 14:02 · j.silva    │
└───────────────────────────────────────────────────────────────────────────┘
```
Ao clicar em um componente, abre o painel lateral com a fórmula, as variáveis, a origem dos parâmetros e a vigência.

Na lateral, o painel "Fechamento da despesa" lista cada item da despesa: pendente (com o provisionado e o botão "Fechar") ou fechado (número da fatura, valor, diferença para o provisionado + 20%, data e quem fechou), com a contagem "n de N fechados". "Fechar" abre um diálogo para aquele item com "Número da fatura" e "Valor da fatura (R$)" e o resumo Provisionado + 20% / Fatura / Diferença, com um aviso quando a fatura passa do provisionado + 20%. Em toda a tela e na planilha, a diferença é o realizado menos o provisionado + 20% (a margem é o valor aprovado): positiva significa que a fatura passou da margem. Os botões só aparecem para processo calculado e sem recálculo pendente; o botão "Fechar despesas" do cabeçalho leva ao painel. Com o primeiro item fechado, os botões Editar, Recalcular e Cancelar processo somem. Com o último, o status vira "Fechado" e o painel mostra o total realizado, o provisionado + 20%, a diferença para ele, a data e quem fechou. Na lateral, versões do cálculo e alterações ficam em um único painel de histórico com abas (cada lista rola dentro do painel, com altura máxima). Ao lado do provisionado, cada item da fita mostra a coluna "Com margem (20%)": o provisionado do item mais 20% de margem de segurança, para a fatura não exigir nova aprovação se vier um pouco acima. A margem é aplicada item a item (arredondada a centavos); os subtotais dos grupos e o total "Com margem de 20%" no rodapé são a soma desses valores. É só exibição: a provisão e os relatórios mensais continuam com o valor calculado. No cabeçalho (para qualquer processo com cálculo vigente, fechado ou não), há duas exportações: "Exportar impostos" (`GET /api/v1/importacoes/{id}/impostos/excel`), que baixa uma planilha de conferência fiscal somente com o grupo Impostos (`II`, `IPI`, `PIS`, `COFINS`, `Taxa Siscomex` e `ICMS`), trazendo dados do processo, base de cálculo, alíquota/regra, competência, provisionado, provisionado + 20%, situação, nº da fatura, realizado, diferença e total dos impostos; e "Exportar Excel" (`GET /api/v1/importacoes/{id}/excel`), que baixa a planilha completa do processo com todos os grupos da fita. Com despesa fechada, a fita ganha também, ao lado de cada item, as colunas Realizado e Diferença (realizado menos provisionado + 20%; "Pendente" nos itens ainda sem fatura), com subtotais por grupo e, no rodapé, o total realizado ("Realizado até agora" enquanto houver item pendente). Isso é o fechamento da despesa do processo, diferente do fechamento de competência (T11).

"Usar como base", no cabeçalho (quem pode editar importações, em qualquer situação do processo), abre o formulário T04 de provisão sem invoice com os dados deste processo. Num processo criado assim, a descrição do cabeçalho e "Dados do processo" mostram "Provisão baseada em IMP-xxxxx", com link para o processo base, e a planilha do processo traz a linha "Provisão baseada em".

### T07: Simulação
```
┌─ Simulação · base IMP-0142 v3 ────────────────────────────────────────────┐
│ Variáveis                  │ Componente        │ Vigente  │ Cenário │ Δ   │
│ Taxa USD [5,4210] → [5,90] │ CIF               │ 213.975  │ 216.274 │ +1% │
│ Taxa CNY [0,7512] → [0,75] │ ICMS              │  …       │  …      │ …   │
│ Containers [2] → [3]       │ Transp. local     │ 3.128    │ 4.628   │ +48%│
│ Alíq. ICMS [..] → [..]     │ TOTAL             │ 98.430   │ 101.9xx │+3,5%│
│ [Restaurar] [Salvar cenário] [Exportar] [Promover ao processo]            │
└───────────────────────────────────────────────────────────────────────────┘
```

### T08: Provisão mensal
```
┌─ Provisão mensal ── Competência [10/2026] a [12/2026]  Tipo [Todos ▾] ────┐
│ Componente            │   10/2026   │   11/2026   │   12/2026   │ Total   │
│ Impostos (II..ICMS)   │  412.300,00 │  198.110,00 │   50.000,00 │ …       │
│ TCIF                  │    2.340,00 │    3.115,00 │      980,00 │ …       │
│ Transportes           │   18.200,00 │    9.430,00 │    4.100,00 │ …       │
│ Armazenagem           │   11.050,00 │    6.700,00 │    2.010,00 │ …       │
│ Despachante           │    7.330,00 │    4.330,00 │    1.615,00 │ …       │
│ Frete internacional   │   …         │   …         │   …         │ …       │
│ TOTAL                 │ …           │ …           │ …           │ …       │
│ 10/2026: 🔒 Fechada em 03/11/26 por m.souza       [Exportar Excel]        │
└───────────────────────────────────────────────────────────────────────────┘
```
Os grupos se expandem por componente. Clicar em uma célula leva à T09 filtrada.

Cada mês tem duas colunas, Provisionado e Realizado, e o total também. O realizado soma as faturas dos itens da despesa já fechados (fechamento por item), na competência em que cada item foi provisionado; itens pendentes não somam. Vale nas três visões (por componente, por processo e por tipo). "Exportar planilha" (`GET /api/v1/provisoes/excel`, respeitando os filtros de competência e tipo, independentemente da visão ativa) baixa uma planilha em aba única com a lista analítica completa de todas as provisões de cada processo (impostos, taxas, frete/logística e serviços juntos por processo, com competência, provisionado, provisionado + 20%, situação, nº da fatura, realizado e diferença).

### T12: Parâmetros com vigência
```
┌─ Parâmetros ── [Buscar parâmetro ____]  Escopo [Todos ▾] ─────────────────┐
│ Chave                  │ Escopo         │ Valor vigente │ Desde    │ Ações │
│ tcif.valor_item        │ Global         │ R$ 45,00      │ 01/01/26 │ [Nova vigência] [Histórico] │
│ despachante.honorario  │ Industrializ.  │ R$ 715,00     │ 01/01/26 │ ...   │
│ despachante.honorario  │ Uso e Consumo  │ R$ 900,00     │ 01/01/26 │ ...   │
│ competencia.dia_corte  │ Global         │ 15            │ 01/01/26 │ ...   │
└───────────────────────────────────────────────────────────────────────────┘
```
"Nova vigência" pede valor, data de início e justificativa. Depois de salvar, a tela oferece "Avaliar impacto nos processos abertos".

## 4. Diretrizes de UX

- Valores monetários alinhados à direita, com fonte tabular e formato pt-BR.
- Os campos de moeda aceitam colagem do Excel (`1.234,56` e `1234.56`).
- Sempre indicar a origem de um valor (parâmetro, override, manual) com ícone + tooltip + texto acessível.
- Confirmação explícita em ações irreversíveis (cancelar processo, fechar competência), com campo de motivo.
- Estados vazios, de carregamento e de erro definidos em todas as telas.
- Acessibilidade: navegação completa por teclado, foco visível, rótulos associados, contraste AA e status não comunicado só por cor.
