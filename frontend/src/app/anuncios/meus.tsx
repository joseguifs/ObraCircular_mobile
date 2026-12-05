import { Ionicons } from "@expo/vector-icons";
import { Link, useFocusEffect, useLocalSearchParams, useRouter } from "expo-router";
import { useCallback, useState } from "react";
import { ActivityIndicator, FlatList, Pressable, RefreshControl, StyleSheet, Text, View } from "react-native";

import { ItemAnuncioPerfil } from "@/components/ItemAnuncioPerfil";
import { COR_DESTAQUE, COR_DESTAQUE_TEXTO } from "@/components/SeloDestaque";
import { podeDestacar, rotuloAcaoDestaque } from "@/features/anuncios/destaque";
import { lerParametro } from "@/features/pagamentos/pagamento";
import { ehIdentificadorValido, filtrarAnuncios, FiltroAnuncios } from "@/features/usuarios/perfil";
import { Anuncio, listarAnunciosDoVendedor } from "@/services/anuncios";
import { cores, raios } from "@/theme/tokens";

type Estado =
  | { situacao: "carregando" }
  | { situacao: "falha"; mensagem: string }
  | { situacao: "pronto"; anuncios: Anuncio[] };

const FILTROS: { valor: FiltroAnuncios; rotulo: string }[] = [
  { valor: "todos", rotulo: "Todos" },
  { valor: "ativos", rotulo: "Ativos" },
  { valor: "finalizados", rotulo: "Finalizados" },
];

export default function MeusAnunciosScreen() {
  const params = useLocalSearchParams<{ usuarioId?: string; nome?: string }>();
  const usuarioId = lerParametro(params.usuarioId) ?? "";
  const nome = lerParametro(params.nome) ?? "";
  const router = useRouter();
  const [estado, setEstado] = useState<Estado>({ situacao: "carregando" });
  const [filtro, setFiltro] = useState<FiltroAnuncios>("todos");
  const [atualizando, setAtualizando] = useState(false);

  const carregar = useCallback(async () => {
    if (!ehIdentificadorValido(usuarioId)) {
      setEstado({ situacao: "falha", mensagem: "Entre na sua conta para ver seus anúncios." });
      return;
    }
    try {
      setEstado({ situacao: "pronto", anuncios: await listarAnunciosDoVendedor(usuarioId) });
    } catch (error) {
      setEstado({
        situacao: "falha",
        mensagem: error instanceof Error ? error.message : "Não foi possível carregar seus anúncios.",
      });
    }
  }, [usuarioId]);

  useFocusEffect(
    useCallback(() => {
      void carregar();
    }, [carregar]),
  );

  async function puxarParaAtualizar() {
    setAtualizando(true);
    await carregar();
    setAtualizando(false);
  }

  function tentarNovamente() {
    setEstado({ situacao: "carregando" });
    void carregar();
  }

  function abrirAnuncio(anuncio: Anuncio) {
    router.push({ pathname: "/anuncios/[id]", params: { id: anuncio.id, nome, usuarioId } });
  }

  function destacarAnuncio(anuncio: Anuncio) {
    router.push({ pathname: "/destaques/[id]", params: { id: anuncio.id, nome, usuarioId } });
  }

  if (estado.situacao === "carregando") {
    return (
      <View accessibilityLiveRegion="polite" style={styles.centro}>
        <ActivityIndicator color={cores.acao} size="large" />
        <Text style={styles.avisoTexto}>Carregando seus anúncios...</Text>
      </View>
    );
  }

  if (estado.situacao === "falha") {
    return (
      <View style={styles.centro}>
        <Ionicons color={cores.erro} name="cloud-offline-outline" size={30} />
        <Text accessibilityLiveRegion="polite" style={styles.avisoTexto}>{estado.mensagem}</Text>
        {ehIdentificadorValido(usuarioId) ? (
          <Pressable
            accessibilityRole="button"
            onPress={tentarNovamente}
            style={({ pressed }) => [styles.botao, pressed ? styles.botaoPressionado : null]}
          >
            <Text style={styles.botaoTexto}>Tentar novamente</Text>
          </Pressable>
        ) : null}
      </View>
    );
  }

  const { anuncios } = estado;
  const anunciosFiltrados = filtrarAnuncios(anuncios, filtro);

  return (
    <FlatList
      contentContainerStyle={styles.conteudo}
      data={anunciosFiltrados}
      keyExtractor={(anuncio) => anuncio.id}
      ListEmptyComponent={
        <View style={styles.vazio}>
          <Ionicons color={cores.textoSuave} name="pricetags-outline" size={30} />
          <Text style={styles.vazioTitulo}>
            {anuncios.length === 0
              ? "Nenhum anúncio publicado"
              : filtro === "ativos"
                ? "Nenhum anúncio ativo"
                : "Nenhum anúncio finalizado"}
          </Text>
          <Text style={styles.vazioTexto}>
            {anuncios.length === 0
              ? "Publique seu primeiro anúncio para vê-lo listado aqui."
              : "Selecione Todos para ver os anúncios publicados."}
          </Text>
        </View>
      }
      ListHeaderComponent={
        <View style={styles.cabecalho}>
          <Text accessibilityLiveRegion="polite" style={styles.resumo}>
            {anuncios.length} {anuncios.length === 1 ? "anúncio publicado" : "anúncios publicados"} por você
          </Text>
          <Link asChild href="/anuncios/novo">
            <Pressable accessibilityRole="link">
              {({ pressed }) => (
                <View style={[styles.botao, pressed ? styles.botaoPressionado : null]}>
                  <Ionicons color={cores.superficie} name="add" size={19} />
                  <Text style={styles.botaoTexto}>Novo anúncio</Text>
                </View>
              )}
            </Pressable>
          </Link>
          {anuncios.length > 0 ? (
            <View style={styles.filtros}>
              {FILTROS.map(({ valor, rotulo }) => (
                <Pressable
                  accessibilityLabel={`Filtrar anúncios: ${rotulo}`}
                  accessibilityRole="button"
                  accessibilityState={{ selected: filtro === valor }}
                  key={valor}
                  onPress={() => setFiltro(valor)}
                  style={[styles.filtro, filtro === valor ? styles.filtroSelecionado : null]}
                >
                  <Text style={[styles.filtroTexto, filtro === valor ? styles.filtroTextoSelecionado : null]}>
                    {rotulo}
                  </Text>
                </Pressable>
              ))}
            </View>
          ) : null}
        </View>
      }
      refreshControl={
        <RefreshControl colors={[cores.acao]} onRefresh={puxarParaAtualizar} refreshing={atualizando} tintColor={cores.acao} />
      }
      renderItem={({ item }) => (
        <View style={styles.itemComAcoes}>
          <Pressable
            accessibilityHint="Abre o anúncio"
            accessibilityRole="button"
            onPress={() => abrirAnuncio(item)}
            style={({ pressed }) => (pressed ? styles.pressionado : null)}
          >
            <ItemAnuncioPerfil anuncio={item} />
          </Pressable>
          {podeDestacar(item) ? (
            <Pressable
              accessibilityHint="Mostra o preço e gera o Pix para colocar o anúncio no topo das buscas"
              accessibilityLabel={`${rotuloAcaoDestaque(item)}: ${item.titulo}`}
              accessibilityRole="button"
              onPress={() => destacarAnuncio(item)}
              style={({ pressed }) => [styles.botaoDestaque, pressed ? styles.botaoDestaquePressionado : null]}
            >
              <Ionicons color={COR_DESTAQUE_TEXTO} name="star" size={16} />
              <Text style={styles.botaoDestaqueTexto}>{rotuloAcaoDestaque(item)}</Text>
            </Pressable>
          ) : null}
        </View>
      )}
      ItemSeparatorComponent={() => <View style={styles.separador} />}
    />
  );
}

const styles = StyleSheet.create({
  centro: { flex: 1, alignItems: "center", justifyContent: "center", gap: 12, padding: 24 },
  avisoTexto: { color: cores.textoSecundario, fontSize: 14, lineHeight: 20, textAlign: "center" },
  conteudo: { width: "100%", maxWidth: 720, alignSelf: "center", padding: 20 },
  cabecalho: { gap: 14, marginBottom: 16 },
  resumo: { color: cores.textoSecundario, fontSize: 13, fontWeight: "600" },
  botao: {
    minHeight: 48,
    paddingHorizontal: 20,
    borderRadius: raios.grande,
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 8,
    backgroundColor: cores.acao,
  },
  botaoPressionado: { backgroundColor: cores.acaoPressionada },
  botaoTexto: { color: cores.superficie, fontSize: 15, fontWeight: "800" },
  filtros: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  filtro: {
    minHeight: 44,
    paddingHorizontal: 14,
    paddingVertical: 10,
    borderWidth: 1,
    borderColor: cores.borda,
    borderRadius: raios.pill,
    justifyContent: "center",
    backgroundColor: cores.superficie,
  },
  filtroSelecionado: { borderColor: cores.acao, backgroundColor: cores.acao },
  filtroTexto: { color: cores.textoSecundario, fontSize: 13, fontWeight: "700" },
  filtroTextoSelecionado: { color: cores.superficie },
  separador: { height: 10 },
  itemComAcoes: { gap: 8 },
  botaoDestaque: {
    minHeight: 44,
    paddingHorizontal: 16,
    borderRadius: raios.grande,
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 6,
    backgroundColor: COR_DESTAQUE,
  },
  botaoDestaquePressionado: { opacity: 0.85 },
  botaoDestaqueTexto: { color: COR_DESTAQUE_TEXTO, fontSize: 14, fontWeight: "800" },
  pressionado: { opacity: 0.7 },
  vazio: {
    paddingHorizontal: 16,
    paddingVertical: 26,
    borderWidth: 1,
    borderStyle: "dashed",
    borderColor: cores.borda,
    borderRadius: raios.grande,
    alignItems: "center",
    gap: 6,
    backgroundColor: cores.superficie,
  },
  vazioTitulo: { color: cores.texto, fontSize: 15, fontWeight: "800", textAlign: "center" },
  vazioTexto: { color: cores.textoSecundario, fontSize: 13, lineHeight: 19, textAlign: "center" },
});
