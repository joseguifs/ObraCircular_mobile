import { requisicaoApi } from "./api";
import type { CobrancaPix } from "./pedidos";
import type { StatusDestaque } from "@/features/anuncios/destaque";

export type PrecoDestaque = {
  valor: string;
  duracao_dias: number;
  moeda: string;
  // Modo de demonstração: nenhuma cobrança real é feita.
  simulado: boolean;
};

export type CompraDestaque = {
  id: string;
  anuncio_id: string;
  vendedor_id: string;
  titulo_anuncio: string;
  valor: string;
  duracao_dias: number;
  status: StatusDestaque;
  status_pagamento: string;
  metodo: string | null;
  criado_em: string;
  pagamento_expira_em: string;
  aprovado_em: string | null;
  inicia_em: string | null;
  expira_em: string | null;
  cancelado_em: string | null;
  // Fim do destaque vigente do anúncio, somando todas as compras aprovadas.
  anuncio_destaque_ate: string | null;
  // Presente enquanto a compra aguarda o Pix.
  pix: CobrancaPix | null;
  // Compra de demonstração: o Pix não vale e a confirmação é feita pelo app.
  simulado: boolean;
};

export function consultarPrecoDestaque(): Promise<PrecoDestaque> {
  return requisicaoApi<PrecoDestaque>("/api/v1/destaques/preco");
}

// Gera o Pix do destaque (ou devolve o Pix ainda válido do mesmo anúncio).
export function iniciarCheckoutDestaque(dados: { anuncio_id: string; vendedor_id: string }): Promise<CompraDestaque> {
  return requisicaoApi<CompraDestaque>("/api/v1/destaques/checkout-pix", {
    method: "POST",
    body: JSON.stringify(dados),
  });
}

function caminhoDestaque(destaqueId: string, vendedorId: string, sufixo = "") {
  return `/api/v1/destaques/${encodeURIComponent(destaqueId)}${sufixo}?vendedor_id=${encodeURIComponent(vendedorId)}`;
}

export function obterCompraDestaque(destaqueId: string, vendedorId: string): Promise<CompraDestaque> {
  return requisicaoApi<CompraDestaque>(caminhoDestaque(destaqueId, vendedorId));
}

// Consulta o Mercado Pago pelo backend; útil quando o webhook ainda não chegou.
export function sincronizarCompraDestaque(destaqueId: string, vendedorId: string): Promise<CompraDestaque> {
  return requisicaoApi<CompraDestaque>(caminhoDestaque(destaqueId, vendedorId, "/sincronizar"), { method: "POST" });
}

export function listarComprasDestaque(vendedorId: string, anuncioId?: string): Promise<CompraDestaque[]> {
  const filtro = anuncioId ? `&anuncio_id=${encodeURIComponent(anuncioId)}` : "";
  return requisicaoApi<CompraDestaque[]>(`/api/v1/destaques?vendedor_id=${encodeURIComponent(vendedorId)}${filtro}`);
}

// Modo de demonstração: confirma o Pix simulado e ativa o destaque, sem cobrança real.
export function simularPagamentoDestaque(destaqueId: string, vendedorId: string): Promise<CompraDestaque> {
  return requisicaoApi<CompraDestaque>(caminhoDestaque(destaqueId, vendedorId, "/simular-pagamento"), { method: "POST" });
}
