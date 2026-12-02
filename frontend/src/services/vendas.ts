import { requisicaoApi } from "./api";

// Venda paga vista pelo vendedor. O PIN de entrega nunca é enviado ao vendedor.
export type Venda = {
  id: string;
  anuncio_id: string;
  comprador_id: string;
  comprador_nome: string;
  titulo: string;
  quantidade: string;
  unidade: string;
  valor_total: string;
  status: string;
  pago_em: string | null;
  entregue_em: string | null;
  tentativas_restantes: number;
  // O comprador contestou a venda: o repasse fica bloqueado até a análise do admin.
  contestacao_ativa: boolean;
};

// "Minhas vendas": vendas pagas do usuário, com as entregas pendentes primeiro.
export function listarVendas(vendedorId: string): Promise<Venda[]> {
  return requisicaoApi<Venda[]>(`/api/v1/vendas?vendedor_id=${encodeURIComponent(vendedorId)}`);
}

// Valida o PIN informado pelo comprador e registra a entrega.
export function confirmarEntrega(pedidoId: string, dados: { vendedor_id: string; pin: string }): Promise<Venda> {
  return requisicaoApi<Venda>(`/api/v1/vendas/${encodeURIComponent(pedidoId)}/confirmar-entrega`, {
    method: "POST",
    body: JSON.stringify(dados),
  });
}
