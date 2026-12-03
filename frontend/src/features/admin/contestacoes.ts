import type { TomStatus } from "@/features/usuarios/perfil";

export type FiltroContestacaoAdmin = "AGUARDANDO_ANALISE" | "ACEITA" | "RECUSADA" | "RESOLVIDA" | "CANCELADA";
export type StatusReembolso = "PENDENTE" | "FEITO";

// Mesmos limites do backend, contados sem espaços nas pontas.
export const RESOLUCAO_MIN = 3;
export const RESOLUCAO_MAX = 2000;

const AGUARDANDO_ANALISE: readonly string[] = ["ABERTA", "EM_ANALISE", "AGUARDANDO_VENDEDOR"];

export function aguardaAnalise(status: string) {
  return AGUARDANDO_ANALISE.includes(status);
}

/** Aceita contestação aguarda o admin devolver o valor ao comprador. */
export function aguardaReembolso(status: string) {
  return status === "ACEITA";
}

export function validarResolucao(texto: string): string | null {
  const resolucao = texto.trim();
  if (resolucao.length < RESOLUCAO_MIN) {
    return "Explique a decisão ao comprador (pelo menos 3 caracteres).";
  }
  if (resolucao.length > RESOLUCAO_MAX) {
    return `A justificativa deve ter no máximo ${RESOLUCAO_MAX} caracteres.`;
  }
  return null;
}

export function obterEtiquetaContestacao(status: string): { rotulo: string; tom: TomStatus } {
  if (aguardaAnalise(status)) return { rotulo: "Aguardando análise", tom: "alerta" };
  switch (status) {
    case "ACEITA":
      return { rotulo: "Aceita · reembolsar", tom: "alerta" };
    case "RESOLVIDA":
      return { rotulo: "Reembolsada", tom: "sucesso" };
    case "RECUSADA":
      return { rotulo: "Recusada", tom: "erro" };
    case "CANCELADA":
      return { rotulo: "Cancelada", tom: "neutro" };
    default:
      return { rotulo: "Status desconhecido", tom: "neutro" };
  }
}

/** Soma em centavos para evitar erros de arredondamento com valores decimais. */
export function somarReembolsosPendentes(contestacoes: { status: string; valor_total: string }[]) {
  const centavos = contestacoes
    .filter((contestacao) => aguardaReembolso(contestacao.status))
    .reduce((total, contestacao) => total + Math.round(Number(contestacao.valor_total) * 100), 0);
  return centavos / 100;
}
