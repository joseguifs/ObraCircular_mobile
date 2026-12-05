import { Platform } from "react-native";

import { requisicaoApi } from "./api";
import type { FotoSelecionada } from "@/features/anuncios/fotos";
import type { EstadoConservacao, ModalidadeEntrega, UnidadeMaterial } from "@/features/anuncios/materiais";

export type StatusAnuncio = "ATIVO" | "ESGOTADO" | "ENCERRADO";

export type Anuncio = {
  id: string;
  titulo: string;
  descricao: string;
  categoria_id: string;
  vendedor_id: string;
  endereco_id: string;
  preco: string;
  imagem_url: string | null;
  quantidade: string | number;
  unidade: UnidadeMaterial;
  estado_conservacao: EstadoConservacao;
  dimensoes: string | null;
  modalidade_entrega: ModalidadeEntrega;
  cidade: string;
  estado: string;
  status: StatusAnuncio;
  postado_em: string;
  atualizado_em: string;
  encerrado_em: string | null;
  // Fim do destaque pago vigente; em_destaque já vem calculado pelo backend.
  destaque_ate?: string | null;
  em_destaque?: boolean;
};

export type CriarAnuncio = {
  titulo: string;
  descricao: string;
  categoria_id: string;
  vendedor_id: string;
  endereco_id: string;
  preco: number;
  quantidade: number;
  unidade: UnidadeMaterial;
  estado_conservacao: EstadoConservacao;
  dimensoes: string | null;
  modalidade_entrega: ModalidadeEntrega;
};

export type AtualizarAnuncio = Partial<
  Omit<CriarAnuncio, "vendedor_id"> & { status: StatusAnuncio }
>;

export function cadastrarAnuncio(dados: CriarAnuncio): Promise<Anuncio> {
  return requisicaoApi<Anuncio>("/api/v1/anuncios", {
    method: "POST",
    body: JSON.stringify(dados),
  });
}

export function listarAnuncios(): Promise<Anuncio[]> {
  return requisicaoApi<Anuncio[]>("/api/v1/anuncios");
}

export function listarAnunciosDoVendedor(vendedorId: string): Promise<Anuncio[]> {
  return requisicaoApi<Anuncio[]>(`/api/v1/anuncios?vendedor_id=${encodeURIComponent(vendedorId)}`);
}

export function obterAnuncio(anuncioId: string): Promise<Anuncio> {
  return requisicaoApi<Anuncio>(`/api/v1/anuncios/${encodeURIComponent(anuncioId)}`);
}

export function editarAnuncio(anuncioId: string, dados: AtualizarAnuncio): Promise<Anuncio> {
  return requisicaoApi<Anuncio>(`/api/v1/anuncios/${encodeURIComponent(anuncioId)}`, {
    method: "PATCH",
    body: JSON.stringify(dados),
  });
}

export function excluirAnuncio(anuncioId: string): Promise<null> {
  return requisicaoApi<null>(`/api/v1/anuncios/${encodeURIComponent(anuncioId)}`, {
    method: "DELETE",
  });
}

export type FotoAnuncio = {
  id: string;
  anuncio_id: string;
  /** Caminho relativo à API (/uploads/...); use urlDaImagem para exibir. */
  url: string;
  nome_original: string;
  mime_type: string;
  tamanho_bytes: number;
  ordem: number;
  criado_em: string;
};

export async function listarFotosAnuncio(anuncioId: string): Promise<FotoAnuncio[]> {
  const resposta = await requisicaoApi<{ items: FotoAnuncio[] }>(
    `/api/v1/anuncios/${encodeURIComponent(anuncioId)}/imagens`,
  );
  return resposta.items;
}

/** Envia as fotos na ordem escolhida; a primeira foto do anúncio vira a capa. */
export async function enviarFotosAnuncio(
  anuncioId: string,
  vendedorId: string,
  fotos: FotoSelecionada[],
): Promise<FotoAnuncio[]> {
  const formulario = new FormData();
  formulario.append("vendedor_id", vendedorId);
  for (const foto of fotos) {
    if (Platform.OS === "web") {
      // No navegador o seletor devolve uma URL blob: lê o arquivo para anexá-lo.
      const arquivo = await fetch(foto.uri).then((resposta) => resposta.blob());
      formulario.append("files", arquivo, foto.nome);
    } else {
      // No app nativo o FormData aceita o arquivo local pelo uri.
      formulario.append("files", { uri: foto.uri, name: foto.nome, type: foto.tipo } as unknown as Blob);
    }
  }

  const resposta = await requisicaoApi<{ items: FotoAnuncio[] }>(
    `/api/v1/anuncios/${encodeURIComponent(anuncioId)}/imagens`,
    { method: "POST", body: formulario },
  );
  return resposta.items;
}
