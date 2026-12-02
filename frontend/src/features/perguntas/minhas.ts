export type TipoPerguntaUsuario = "FEITAS" | "RECEBIDAS";

export const TAMANHO_PAGINA = 20;

export const ABAS_PERGUNTAS: { valor: TipoPerguntaUsuario; rotulo: string }[] = [
  { valor: "RECEBIDAS", rotulo: "Recebidas" },
  { valor: "FEITAS", rotulo: "Feitas" },
];

/** Só quem recebeu a pergunta (o vendedor) responde, e uma única vez. */
export function aguardaSuaResposta(tipo: TipoPerguntaUsuario, pergunta: { resposta: string | null }) {
  return tipo === "RECEBIDAS" && pergunta.resposta === null;
}

export function temMaisPerguntas(carregadas: number, total: number) {
  return carregadas < total;
}

export function descreverVazio(tipo: TipoPerguntaUsuario) {
  return tipo === "RECEBIDAS"
    ? {
        titulo: "Nenhuma pergunta recebida",
        texto: "Quando alguém perguntar sobre um anúncio seu, a pergunta aparece aqui.",
      }
    : {
        titulo: "Nenhuma pergunta feita",
        texto: "As perguntas que você fizer nos anúncios aparecem aqui com a resposta do vendedor.",
      };
}

export function descreverSituacaoPergunta(tipo: TipoPerguntaUsuario, pergunta: { resposta: string | null }) {
  if (pergunta.resposta !== null) return "Respondida";
  return tipo === "RECEBIDAS" ? "Aguardando sua resposta" : "Aguardando o vendedor";
}
