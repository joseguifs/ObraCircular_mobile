export type StatusDestaque = "AGUARDANDO_PAGAMENTO" | "ATIVO" | "CANCELADO" | "REEMBOLSADO";

export type TomDestaque = "pendente" | "sucesso" | "erro" | "neutro";

/** Quantos anúncios pagos cabem na vitrine do topo da home (o mesmo limite da web). */
export const MAXIMO_VITRINE = 5;

type AnuncioComDestaque = { id: string; destaque_ate?: string | null; em_destaque?: boolean };

/** O backend já informa `em_destaque`; a data é conferida para não exibir um destaque que venceu com a tela aberta. */
export function estaEmDestaque(anuncio: AnuncioComDestaque, agora: number = Date.now()): boolean {
  if (!anuncio.destaque_ate) return false;
  const fim = Date.parse(anuncio.destaque_ate);
  return Number.isFinite(fim) && fim > agora;
}

/**
 * Separa os anúncios pagos que vão para a vitrine do topo. Eles saem da lista
 * principal para não aparecerem duas vezes. Com filtros ativos não há vitrine.
 */
export function separarVitrine<T extends AnuncioComDestaque>(
  anuncios: T[],
  filtrando: boolean,
  agora: number = Date.now(),
): { vitrine: T[]; demais: T[] } {
  const vitrine = filtrando ? [] : anuncios.filter((anuncio) => estaEmDestaque(anuncio, agora)).slice(0, MAXIMO_VITRINE);
  const naVitrine = new Set(vitrine.map((anuncio) => anuncio.id));
  return { vitrine, demais: anuncios.filter((anuncio) => !naVitrine.has(anuncio.id)) };
}

/** Só anúncios disponíveis podem ser destacados (mesma regra do backend). */
export function podeDestacar(anuncio: { status: string }): boolean {
  return anuncio.status === "ATIVO";
}

export function rotuloAcaoDestaque(anuncio: AnuncioComDestaque, agora: number = Date.now()): string {
  return estaEmDestaque(anuncio, agora) ? "Estender destaque" : "Destacar anúncio";
}

type CompraDestaqueResumo = {
  status: string;
  status_pagamento: string;
  expira_em: string | null;
  anuncio_destaque_ate: string | null;
  simulado?: boolean;
};

export function compraEmAndamento(compra: { status: string }): boolean {
  return compra.status === "AGUARDANDO_PAGAMENTO";
}

function formatarDataHora(valor: string | null) {
  if (!valor) return null;
  const data = new Date(valor);
  if (Number.isNaN(data.getTime())) return null;
  return new Intl.DateTimeFormat("pt-BR", { dateStyle: "short", timeStyle: "short" }).format(data);
}

/** Textos da tela de pagamento do destaque, como no retorno do pagamento da web. */
export function descreverCompraDestaque(compra: CompraDestaqueResumo): { rotulo: string; descricao: string; tom: TomDestaque } {
  if (compra.status === "ATIVO") {
    const ate = formatarDataHora(compra.anuncio_destaque_ate ?? compra.expira_em);
    return {
      rotulo: "Destaque ativado",
      descricao: ate ? `Seu anúncio aparece em destaque até ${ate}.` : "Seu anúncio já aparece em destaque.",
      tom: "sucesso",
    };
  }
  if (compra.status === "REEMBOLSADO") {
    return { rotulo: "Destaque estornado", descricao: "O pagamento foi devolvido e o destaque removido.", tom: "neutro" };
  }
  if (compra.status === "CANCELADO") {
    return {
      rotulo: "Pagamento do destaque cancelado",
      descricao: "Nenhuma cobrança foi confirmada. Você pode gerar um novo Pix quando quiser.",
      tom: "erro",
    };
  }
  if (compra.status_pagamento === "RECUSADO") {
    return {
      rotulo: "Pagamento recusado",
      descricao: "O Mercado Pago recusou o pagamento. Gere um novo Pix para tentar de novo.",
      tom: "erro",
    };
  }
  if (compra.simulado) {
    return {
      rotulo: "Aguardando Pix",
      descricao: "Pix de demonstração gerado. Simule a confirmação para ativar o destaque.",
      tom: "pendente",
    };
  }
  return {
    rotulo: "Aguardando Pix",
    descricao: "Pague o Pix pelo app do seu banco. O destaque é ativado assim que o Mercado Pago confirmar.",
    tom: "pendente",
  };
}

/** Texto do benefício: a compra começa já ou soma dias ao destaque vigente. */
export function descreverInicioDestaque(destaqueAte: string | null | undefined, agora: number = Date.now()): string {
  if (destaqueAte && estaEmDestaque({ id: "", destaque_ate: destaqueAte }, agora)) {
    const ate = formatarDataHora(destaqueAte);
    return ate ? `Os dias são somados ao destaque atual, que vai até ${ate}.` : "Os dias são somados ao destaque atual.";
  }
  return "Começa assim que o Mercado Pago confirmar o pagamento.";
}
