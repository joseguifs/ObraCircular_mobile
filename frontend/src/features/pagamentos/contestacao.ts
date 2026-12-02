import type { TomStatus } from "./pagamento";

export type MotivoContestacao =
  | "PEDIDO_NAO_RECEBIDO"
  | "PRODUTO_DANIFICADO"
  | "QUANTIDADE_INCORRETA"
  | "PRODUTO_DIFERENTE"
  | "ENTREGA_PARCIAL"
  | "OUTRO";

export type StatusContestacao =
  | "ABERTA"
  | "EM_ANALISE"
  | "AGUARDANDO_VENDEDOR"
  | "ACEITA"
  | "RECUSADA"
  | "CANCELADA"
  | "RESOLVIDA";

// Mesmo limite do backend, contado sem os espaços nas pontas.
export const DESCRICAO_CONTESTACAO_MAX = 5000;

export const MOTIVOS_CONTESTACAO: readonly { valor: MotivoContestacao; rotulo: string }[] = [
  { valor: "PEDIDO_NAO_RECEBIDO", rotulo: "Não recebi o pedido" },
  { valor: "PRODUTO_DANIFICADO", rotulo: "Material danificado" },
  { valor: "QUANTIDADE_INCORRETA", rotulo: "Quantidade incorreta" },
  { valor: "PRODUTO_DIFERENTE", rotulo: "Diferente do anúncio" },
  { valor: "ENTREGA_PARCIAL", rotulo: "Entrega parcial" },
  { valor: "OUTRO", rotulo: "Outro motivo" },
];

export function rotuloMotivoContestacao(motivo: string) {
  return MOTIVOS_CONTESTACAO.find((opcao) => opcao.valor === motivo)?.rotulo ?? "Motivo não informado";
}

export type ErrosContestacao = { motivo?: string; descricao?: string };

export function validarContestacao(motivo: string, descricao: string): ErrosContestacao {
  const erros: ErrosContestacao = {};
  if (!MOTIVOS_CONTESTACAO.some((opcao) => opcao.valor === motivo)) {
    erros.motivo = "Escolha o motivo da contestação.";
  }
  const texto = descricao.trim();
  if (!texto) {
    erros.descricao = "Descreva o problema para a equipe analisar.";
  } else if (texto.length > DESCRICAO_CONTESTACAO_MAX) {
    erros.descricao = `A descrição deve ter no máximo ${DESCRICAO_CONTESTACAO_MAX} caracteres.`;
  }
  return erros;
}

const ATIVAS: readonly string[] = ["ABERTA", "EM_ANALISE", "AGUARDANDO_VENDEDOR", "ACEITA"];

export function contestacaoAtiva(status: string) {
  return ATIVAS.includes(status);
}

export function descreverStatusContestacao(status: string): { rotulo: string; descricao: string; tom: TomStatus } {
  switch (status) {
    case "ABERTA":
      return {
        rotulo: "Aberta",
        descricao: "Recebemos sua contestação. O valor fica retido até a análise da equipe.",
        tom: "pendente",
      };
    case "EM_ANALISE":
      return { rotulo: "Em análise", descricao: "A equipe da Obra Circular está analisando o caso.", tom: "pendente" };
    case "AGUARDANDO_VENDEDOR":
      return { rotulo: "Aguardando vendedor", descricao: "Pedimos a versão do vendedor sobre o problema.", tom: "pendente" };
    case "ACEITA":
      return { rotulo: "Aceita", descricao: "A contestação foi aceita e o reembolso está em andamento.", tom: "sucesso" };
    case "RESOLVIDA":
      return { rotulo: "Resolvida", descricao: "O reembolso foi concluído.", tom: "sucesso" };
    case "RECUSADA":
      return { rotulo: "Recusada", descricao: "A contestação foi analisada e não foi aceita.", tom: "erro" };
    case "CANCELADA":
      return { rotulo: "Cancelada", descricao: "A contestação foi encerrada sem análise.", tom: "neutro" };
    default:
      return { rotulo: "Status desconhecido", descricao: "Atualize para consultar novamente.", tom: "neutro" };
  }
}

type PedidoContestavel = {
  status: string;
  contestacao_ativa?: boolean;
  pode_contestar?: boolean;
  prazo_contestacao_em?: string | null;
};

/**
 * Texto do atalho no detalhe do pedido. Pedidos pagos sempre mostram o atalho,
 * para o comprador abrir ou acompanhar; o backend decide se a abertura é aceita.
 */
export function obterAtalhoContestacao(pedido: PedidoContestavel): { rotulo: string; dica: string } | null {
  if (pedido.contestacao_ativa) {
    return { rotulo: "Acompanhar contestação", dica: "Sua contestação está em andamento." };
  }
  if (pedido.pode_contestar) {
    const prazo = formatarPrazo(pedido.prazo_contestacao_em);
    return {
      rotulo: "Abrir contestação",
      dica: prazo ? `Teve algum problema com o material? Conteste até ${prazo}.` : "Teve algum problema com o material?",
    };
  }
  if (pedido.status === "PAGO" || pedido.status === "REEMBOLSADO") {
    return { rotulo: "Ver contestações", dica: "Consulte o histórico de contestações deste pedido." };
  }
  return null;
}

export function formatarPrazo(valor: string | null | undefined) {
  if (!valor) return null;
  const data = new Date(valor);
  if (Number.isNaN(data.getTime())) return null;
  return new Intl.DateTimeFormat("pt-BR", { dateStyle: "short", timeStyle: "short" }).format(data);
}
