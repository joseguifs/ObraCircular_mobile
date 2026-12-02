// Regras das fotos do anúncio, iguais às do backend (até 5 fotos de até 5 MB).
export const MAX_FOTOS_ANUNCIO = 5;
export const MAX_BYTES_FOTO = 5 * 1024 * 1024;
const TIPOS_ACEITOS = ["image/jpeg", "image/png", "image/webp"];

export type FotoSelecionada = {
  uri: string;
  nome: string;
  tipo: string;
  tamanho?: number;
};

/** As fotos enviadas voltam com caminho relativo (/uploads/...); links antigos já são absolutos. */
export function resolverUrlImagem(caminho: string | null | undefined, baseApi: string): string | null {
  if (!caminho) return null;
  return caminho.startsWith("/") ? `${baseApi.replace(/\/$/, "")}${caminho}` : caminho;
}

/** Junta as fotos escolhidas às atuais, descartando as inválidas e as que passam do limite. */
export function adicionarFotos(
  atuais: FotoSelecionada[],
  novas: FotoSelecionada[],
): { fotos: FotoSelecionada[]; aviso: string | null } {
  const avisos: string[] = [];
  const validas = novas.filter((foto) => {
    if (!TIPOS_ACEITOS.includes(foto.tipo.toLowerCase())) {
      avisos.push(`${foto.nome} não foi adicionada: use fotos JPG, PNG ou WebP.`);
      return false;
    }
    if (foto.tamanho !== undefined && foto.tamanho > MAX_BYTES_FOTO) {
      avisos.push(`${foto.nome} não foi adicionada: cada foto pode ter até 5 MB.`);
      return false;
    }
    return true;
  });

  const vagas = Math.max(MAX_FOTOS_ANUNCIO - atuais.length, 0);
  if (validas.length > vagas) {
    avisos.push(`O anúncio pode ter até ${MAX_FOTOS_ANUNCIO} fotos. As excedentes não foram adicionadas.`);
  }

  return { fotos: [...atuais, ...validas.slice(0, vagas)], aviso: avisos.length ? avisos.join(" ") : null };
}
