// PIN de entrega: gerado pelo backend quando o Pix é aprovado. O comprador mostra
// o código ao vendedor, que o digita no app para confirmar a entrega.
export const DIGITOS_PIN = 6;

// Mantém apenas dígitos e limita ao tamanho do PIN (aceita colar "123 456").
export function normalizarPin(texto: string): string {
  return texto.replace(/\D/g, "").slice(0, DIGITOS_PIN);
}

export function pinCompleto(pin: string): boolean {
  return new RegExp(`^[0-9]{${DIGITOS_PIN}}$`).test(pin);
}

// Exibe o PIN em dois blocos ("123 456") para facilitar a leitura em voz alta.
export function formatarPin(pin: string): string {
  const digitos = normalizarPin(pin);
  return digitos.length > 3 ? `${digitos.slice(0, 3)} ${digitos.slice(3)}` : digitos;
}

export type SituacaoEntrega = "pendente" | "entregue" | "bloqueada";

export function situacaoEntrega(venda: { entregue_em: string | null; tentativas_restantes: number }): SituacaoEntrega {
  if (venda.entregue_em) return "entregue";
  if (venda.tentativas_restantes <= 0) return "bloqueada";
  return "pendente";
}

export function descreverSituacaoEntrega(situacao: SituacaoEntrega): { rotulo: string; descricao: string } {
  switch (situacao) {
    case "entregue":
      return { rotulo: "Entregue", descricao: "Entrega confirmada com o PIN do comprador." };
    case "bloqueada":
      return {
        rotulo: "Validação bloqueada",
        descricao: "O limite de tentativas foi atingido. Entre em contato com o suporte da Obra Circular.",
      };
    default:
      return {
        rotulo: "Aguardando entrega",
        descricao: "Na entrega, peça o PIN de 6 dígitos ao comprador e digite abaixo.",
      };
  }
}
