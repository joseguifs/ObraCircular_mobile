import { Ionicons } from "@expo/vector-icons";
import { Image } from "expo-image";
import { useState } from "react";
import { Pressable, ScrollView, StyleSheet, Text, View } from "react-native";

import { COR_DESTAQUE, COR_DESTAQUE_TEXTO, SeloDestaque } from "@/components/SeloDestaque";
import { obterCorFundoAnuncio, obterIconeCategoria } from "@/features/anuncios/categorias";
import { formatarPreco } from "@/features/usuarios/perfil";
import { urlDaImagem } from "@/services/api";
import type { Anuncio } from "@/services/anuncios";
import type { Categoria } from "@/services/categorias";
import { cores, raios } from "@/theme/tokens";

type VitrineDestaqueProps = {
  anuncios: Anuncio[];
  categoriaPorId: Map<string, Categoria>;
  aoAbrir: (anuncio: Anuncio) => void;
  /** Sem ele (usuário sem conta), o convite para destacar não aparece. */
  aoDestacar?: () => void;
};

/** Vitrine paga do topo da home, como na versão web: os anúncios em destaque aparecem antes dos demais. */
export function VitrineDestaque({ anuncios, categoriaPorId, aoAbrir, aoDestacar }: VitrineDestaqueProps) {
  return (
    <View style={styles.secao}>
      <View style={styles.cabecalho}>
        <View style={styles.cabecalhoTextos}>
          <Text accessibilityRole="header" style={styles.titulo}>Vitrine em destaque</Text>
          <Text style={styles.subtitulo}>Anúncios pagos pelos vendedores para aparecer aqui primeiro.</Text>
        </View>
        {aoDestacar ? (
          <Pressable accessibilityRole="button" hitSlop={8} onPress={aoDestacar}>
            <Text style={styles.convite}>Quero meu anúncio aqui</Text>
          </Pressable>
        ) : null}
      </View>
      <ScrollView contentContainerStyle={styles.lista} horizontal showsHorizontalScrollIndicator={false}>
        {anuncios.map((anuncio) => (
          <ItemVitrine
            anuncio={anuncio}
            categoria={categoriaPorId.get(anuncio.categoria_id)}
            key={anuncio.id}
            onPress={() => aoAbrir(anuncio)}
          />
        ))}
      </ScrollView>
    </View>
  );
}

function ItemVitrine({ anuncio, categoria, onPress }: { anuncio: Anuncio; categoria?: Categoria; onPress: () => void }) {
  const [imagemFalhou, setImagemFalhou] = useState(false);
  const mostrarImagem = Boolean(anuncio.imagem_url) && !imagemFalhou;

  return (
    <Pressable
      accessibilityLabel={`Ver anúncio ${anuncio.titulo} (em destaque)`}
      accessibilityRole="button"
      onPress={onPress}
      style={({ pressed }) => [styles.item, pressed ? styles.itemPressionado : null]}
    >
      <View style={[styles.foto, mostrarImagem ? null : { backgroundColor: obterCorFundoAnuncio(anuncio.id) }]}>
        {mostrarImagem ? (
          <Image
            contentFit="cover"
            onError={() => setImagemFalhou(true)}
            source={{ uri: urlDaImagem(anuncio.imagem_url) ?? undefined }}
            style={styles.imagem}
            transition={150}
          />
        ) : (
          <Ionicons color="rgba(255,255,255,0.6)" name={categoria ? obterIconeCategoria(categoria.nome) : "cube-outline"} size={34} />
        )}
        <SeloDestaque style={styles.selo} />
      </View>
      <View style={styles.info}>
        {categoria ? <Text numberOfLines={1} style={styles.categoria}>{categoria.nome}</Text> : null}
        <Text numberOfLines={2} style={styles.itemTitulo}>{anuncio.titulo}</Text>
        <Text style={styles.preco}>{formatarPreco(anuncio.preco)}</Text>
        {anuncio.cidade && anuncio.estado ? (
          <Text numberOfLines={1} style={styles.cidade}>{anuncio.cidade}/{anuncio.estado}</Text>
        ) : null}
      </View>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  secao: { marginTop: 18, gap: 10 },
  cabecalho: { paddingHorizontal: 18, flexDirection: "row", alignItems: "flex-end", justifyContent: "space-between", gap: 12 },
  cabecalhoTextos: { flex: 1, gap: 2 },
  titulo: { color: cores.texto, fontSize: 21, fontWeight: "600", letterSpacing: -0.5 },
  subtitulo: { color: cores.textoSecundario, fontSize: 12.5, fontWeight: "600" },
  convite: { color: cores.acao, fontSize: 13, fontWeight: "800" },
  lista: { gap: 12, paddingHorizontal: 18 },
  item: {
    width: 220,
    overflow: "hidden",
    borderWidth: 1.5,
    borderColor: COR_DESTAQUE,
    borderRadius: raios.grande,
    backgroundColor: cores.superficie,
  },
  itemPressionado: { backgroundColor: cores.superficieSuave },
  foto: { height: 130, alignItems: "center", justifyContent: "center" },
  imagem: { width: "100%", height: "100%" },
  selo: { position: "absolute", top: 8, left: 8 },
  info: { padding: 12, gap: 3, borderTopWidth: 3, borderTopColor: COR_DESTAQUE_TEXTO },
  categoria: { color: cores.acao, fontSize: 10.5, fontWeight: "800", letterSpacing: 0.6, textTransform: "uppercase" },
  itemTitulo: { color: cores.texto, fontSize: 14.5, lineHeight: 19, fontWeight: "800" },
  preco: { marginTop: 2, color: cores.texto, fontSize: 16, fontWeight: "800", letterSpacing: -0.3 },
  cidade: { color: cores.textoSuave, fontSize: 11.5, fontWeight: "600" },
});
