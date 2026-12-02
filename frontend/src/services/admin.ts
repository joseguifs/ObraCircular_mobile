import { Platform } from "react-native";

import { ErroApi, requisicaoApi } from "./api";
import { Anuncio, StatusAnuncio } from "./anuncios";
import { Categoria } from "./categorias";
import type { FiltroContestacaoAdmin, StatusReembolso } from "@/features/admin/contestacoes";
import type { StatusRepasse } from "@/features/admin/repasses";
import type { MotivoContestacao, StatusContestacao } from "@/features/pagamentos/contestacao";
import { PerguntaAnuncio } from "./perguntas";
import { PapelUsuario, StatusUsuario, TipoChavePix, Usuario } from "./usuarios";

const CHAVE_TOKEN = "obracircular.admin.token";

// O token fica em memória; na web também é guardado na aba para sobreviver ao recarregamento.
let tokenAtual: string | null = lerTokenSalvo();
let adminAtual: Usuario | null = null;

function lerTokenSalvo(): string | null {
  if (Platform.OS !== "web") return null;
  try {
    return globalThis.sessionStorage?.getItem(CHAVE_TOKEN) ?? null;
  } catch {
    return null;
  }
}

function definirToken(token: string | null, admin: Usuario | null = null) {
  tokenAtual = token;
  adminAtual = admin;
  if (Platform.OS !== "web") return;
  try {
    if (token) globalThis.sessionStorage?.setItem(CHAVE_TOKEN, token);
    else globalThis.sessionStorage?.removeItem(CHAVE_TOKEN);
  } catch {
    // Armazenamento indisponível: a sessão continua válida apenas em memória.
  }
}

export function possuiSessaoAdmin() {
  return tokenAtual !== null;
}

export function ehErroDeSessao(erro: unknown) {
  return erro instanceof ErroApi && (erro.status === 401 || erro.status === 403);
}

async function requisicaoAdmin<T>(caminho: string, init?: RequestInit): Promise<T> {
  try {
    return await requisicaoApi<T>(`/api/v1/admin${caminho}`, {
      ...init,
      headers: { ...init?.headers, ...(tokenAtual ? { Authorization: `Bearer ${tokenAtual}` } : {}) },
    });
  } catch (erro) {
    if (ehErroDeSessao(erro)) definirToken(null);
    throw erro;
  }
}

function montarConsulta(filtros: Record<string, string | boolean | undefined | null>) {
  const params = Object.entries(filtros)
    .filter(([, valor]) => valor !== undefined && valor !== null && valor !== "" && valor !== false)
    .map(([chave, valor]) => `${encodeURIComponent(chave)}=${encodeURIComponent(String(valor))}`);
  return params.length ? `?${params.join("&")}` : "";
}

export type { PapelUsuario, StatusUsuario } from "./usuarios";

export type ResumoAdmin = {
  usuarios: { total: number; ativos: number; inativos: number; bloqueados: number; administradores: number };
  anuncios: { total: number; ativos: number; esgotados: number; encerrados: number; excluidos: number };
  categorias: { total: number; ativas: number; inativas: number };
  perguntas: { total: number; sem_resposta: number };
  repasses: { pendentes: number; pagos: number; alertas: number; em_contestacao: number };
  contestacoes: { aguardando_analise: number; reembolsos_pendentes: number };
};

export type UsuarioAdmin = Usuario & { deletado_em: string | null; total_anuncios: number };
export type AnuncioAdmin = Anuncio & {
  deletado_em: string | null;
  vendedor_nome: string;
  categoria_nome: string;
};
export type CategoriaAdmin = Categoria & { total_anuncios: number };
export type PerguntaAdmin = PerguntaAnuncio & {
  anuncio_titulo: string;
  autor_nome: string;
  vendedor_nome: string;
};

export type { StatusRepasse } from "@/features/admin/repasses";

/** Venda paga com Pix e a situação do repasse ao vendedor. Valores monetários chegam como texto. */
export type RepasseAdmin = {
  pedido_id: string;
  repasse_id: string | null;
  titulo: string;
  anuncio_id: string;
  comprador_id: string;
  pedido_status: string;
  vendedor_id: string;
  vendedor_nome: string;
  vendedor_email: string;
  vendedor_telefone: string | null;
  chave_pix_tipo: TipoChavePix | null;
  chave_pix: string | null;
  valor_bruto: string;
  taxa_marketplace: string;
  valor_liquido: string;
  status: StatusRepasse;
  pedido_pago_em: string | null;
  pagamento_externo_id: string | null;
  pagamento_aprovado_em: string | null;
  repassado_em: string | null;
  observacao: string | null;
  admin_id: string | null;
  alerta_reembolso: boolean;
  contestacao_ativa: boolean;
};

export async function entrarComoAdmin(email: string, senha: string): Promise<Usuario> {
  const sessao = await requisicaoApi<{ token: string; expira_em: string; usuario: Usuario }>(
    "/api/v1/admin/login",
    { method: "POST", body: JSON.stringify({ email, senha }) },
  );
  definirToken(sessao.token, sessao.usuario);
  return sessao.usuario;
}

export async function sairDoAdmin() {
  try {
    await requisicaoAdmin<null>("/logout", { method: "POST" });
  } finally {
    definirToken(null);
  }
}

export async function obterAdminAtual(): Promise<Usuario> {
  adminAtual = await requisicaoAdmin<Usuario>("/me");
  return adminAtual;
}

/** Identificador do admin logado, sem nova requisição quando já é conhecido. */
export async function obterIdAdminAtual(): Promise<string> {
  return (adminAtual ?? (await obterAdminAtual())).id;
}

export function obterResumo() {
  return requisicaoAdmin<ResumoAdmin>("/resumo");
}

export function listarUsuariosAdmin(filtros: {
  busca?: string;
  status?: StatusUsuario | null;
  incluir_excluidos?: boolean;
}) {
  return requisicaoAdmin<UsuarioAdmin[]>(`/usuarios${montarConsulta(filtros)}`);
}

export function atualizarUsuarioAdmin(
  usuarioId: string,
  dados: { status?: StatusUsuario; papel?: PapelUsuario },
) {
  return requisicaoAdmin<UsuarioAdmin>(`/usuarios/${encodeURIComponent(usuarioId)}`, {
    method: "PATCH",
    body: JSON.stringify(dados),
  });
}

export function excluirUsuarioAdmin(usuarioId: string) {
  return requisicaoAdmin<null>(`/usuarios/${encodeURIComponent(usuarioId)}`, { method: "DELETE" });
}

export function restaurarUsuarioAdmin(usuarioId: string) {
  return requisicaoAdmin<UsuarioAdmin>(`/usuarios/${encodeURIComponent(usuarioId)}/restaurar`, {
    method: "POST",
  });
}

export function listarAnunciosAdmin(filtros: {
  busca?: string;
  status?: StatusAnuncio | null;
  incluir_excluidos?: boolean;
}) {
  return requisicaoAdmin<AnuncioAdmin[]>(`/anuncios${montarConsulta(filtros)}`);
}

export function moderarAnuncio(anuncioId: string, status: StatusAnuncio) {
  return requisicaoAdmin<AnuncioAdmin>(`/anuncios/${encodeURIComponent(anuncioId)}`, {
    method: "PATCH",
    body: JSON.stringify({ status }),
  });
}

export function excluirAnuncioAdmin(anuncioId: string) {
  return requisicaoAdmin<null>(`/anuncios/${encodeURIComponent(anuncioId)}`, { method: "DELETE" });
}

export function restaurarAnuncioAdmin(anuncioId: string) {
  return requisicaoAdmin<AnuncioAdmin>(`/anuncios/${encodeURIComponent(anuncioId)}/restaurar`, {
    method: "POST",
  });
}

export function listarCategoriasAdmin() {
  return requisicaoAdmin<CategoriaAdmin[]>("/categorias");
}

export function criarCategoriaAdmin(dados: { nome: string; descricao: string | null }) {
  return requisicaoAdmin<CategoriaAdmin>("/categorias", { method: "POST", body: JSON.stringify(dados) });
}

export function editarCategoriaAdmin(
  categoriaId: string,
  dados: Partial<Pick<Categoria, "nome" | "descricao" | "status">>,
) {
  return requisicaoAdmin<CategoriaAdmin>(`/categorias/${encodeURIComponent(categoriaId)}`, {
    method: "PATCH",
    body: JSON.stringify(dados),
  });
}

export function excluirCategoriaAdmin(categoriaId: string) {
  return requisicaoAdmin<null>(`/categorias/${encodeURIComponent(categoriaId)}`, { method: "DELETE" });
}

export function listarPerguntasAdmin(filtros: { busca?: string; respondidas?: boolean | null }) {
  // montarConsulta descarta `false`, então o filtro booleano vai como texto.
  const { busca, respondidas } = filtros;
  return requisicaoAdmin<PerguntaAdmin[]>(
    `/perguntas${montarConsulta({ busca, respondidas: respondidas == null ? null : String(respondidas) })}`,
  );
}

export function excluirPerguntaAdmin(perguntaId: string) {
  return requisicaoAdmin<null>(`/perguntas/${encodeURIComponent(perguntaId)}`, { method: "DELETE" });
}

export function removerRespostaAdmin(perguntaId: string) {
  return requisicaoAdmin<PerguntaAdmin>(`/perguntas/${encodeURIComponent(perguntaId)}/resposta`, {
    method: "DELETE",
  });
}

export function listarRepassesAdmin(filtros: { status?: StatusRepasse | null }) {
  return requisicaoAdmin<RepasseAdmin[]>(`/repasses${montarConsulta(filtros)}`);
}

export function marcarRepasseComoPago(pedidoId: string, observacao: string | null) {
  return requisicaoAdmin<RepasseAdmin>(`/repasses/${encodeURIComponent(pedidoId)}/pagar`, {
    method: "POST",
    body: JSON.stringify({ observacao }),
  });
}

/** Contestação vista pelo admin, com o pedido e as duas partes. Valores monetários chegam como texto. */
export type ContestacaoAdmin = {
  id: string;
  pedido_id: string;
  anuncio_id: string;
  titulo: string;
  valor_total: string;
  pedido_status: string;
  pedido_pago_em: string | null;
  pedido_entregue_em: string | null;
  comprador_id: string;
  comprador_nome: string;
  comprador_email: string;
  comprador_telefone: string | null;
  vendedor_id: string;
  vendedor_nome: string;
  motivo: MotivoContestacao;
  descricao: string;
  status: StatusContestacao;
  criado_em: string;
  resolucao: string | null;
  resolvida_por: string | null;
  resolvida_em: string | null;
  pagamento_externo_id: string | null;
  reembolsado_em: string | null;
  reembolsado_por: string | null;
  reembolso_observacao: string | null;
};

export function listarContestacoesAdmin(filtros: { status?: FiltroContestacaoAdmin | null }) {
  return requisicaoAdmin<ContestacaoAdmin[]>(`/contestacoes${montarConsulta(filtros)}`);
}

// Aceita (vai para a fila de reembolsos) ou recusa (libera o repasse); a resolução aparece para o comprador.
export function decidirContestacao(contestacaoId: string, status: "ACEITA" | "RECUSADA", resolucao: string) {
  return requisicaoAdmin<ContestacaoAdmin>(`/contestacoes/${encodeURIComponent(contestacaoId)}/decisao`, {
    method: "POST",
    body: JSON.stringify({ status, resolucao }),
  });
}

export function listarReembolsosAdmin(filtros: { status?: StatusReembolso | null }) {
  return requisicaoAdmin<ContestacaoAdmin[]>(`/reembolsos${montarConsulta(filtros)}`);
}

export function registrarReembolso(contestacaoId: string, observacao: string | null) {
  return requisicaoAdmin<ContestacaoAdmin>(`/reembolsos/${encodeURIComponent(contestacaoId)}/registrar`, {
    method: "POST",
    body: JSON.stringify({ observacao }),
  });
}
