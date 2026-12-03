import { Ionicons } from "@expo/vector-icons";
import { Link, useFocusEffect, useLocalSearchParams } from "expo-router";
import { useCallback, useRef, useState } from "react";
import {
  ActivityIndicator,
  FlatList,
  Pressable,
  RefreshControl,
  StyleSheet,
  Text,
  TextInput,
  View,
} from "react-native";

import { formatarTempoRelativo, mesclarPerguntas, RESPOSTA_MAX, validarResposta } from "@/features/anuncios/perguntas";
import { lerParametro } from "@/features/pagamentos/pagamento";
import {
  ABAS_PERGUNTAS,
  aguardaSuaResposta,
  descreverSituacaoPergunta,
  descreverVazio,
  TAMANHO_PAGINA,
  temMaisPerguntas,
} from "@/features/perguntas/minhas";
import type { TipoPerguntaUsuario } from "@/features/perguntas/minhas";
import { listarPerguntasDoUsuario, PerguntaUsuario, responderPergunta } from "@/services/perguntas";
import { cores, raios } from "@/theme/tokens";

type Estado =
  | { situacao: "carregando" }
  | { situacao: "falha"; mensagem: string }
  | { situacao: "pronto"; perguntas: PerguntaUsuario[]; total: number };

export default function MinhasPerguntasScreen() {
  const params = useLocalSearchParams<{ usuarioId?: string; nome?: string }>();
  const usuarioId = lerParametro(params.usuarioId) ?? "";
  const nome = lerParametro(params.nome) ?? "";
  // O vendedor costuma abrir a tela para responder, então "Recebidas" vem primeiro.
  const [tipo, setTipo] = useState<TipoPerguntaUsuario>("RECEBIDAS");
  const [estado, setEstado] = useState<Estado>({ situacao: "carregando" });
  const [atualizando, setAtualizando] = useState(false);
  const [carregandoMais, setCarregandoMais] = useState(false);
  const [erroMais, setErroMais] = useState<string | null>(null);
  // Descarta respostas antigas quando o usuário troca de aba antes de a lista chegar.
  const requisicaoAtual = useRef(0);

  const carregar = useCallback(
    async (tipoAtual: TipoPerguntaUsuario) => {
      const id = ++requisicaoAtual.current;
      if (!usuarioId) {
        setEstado({ situacao: "falha", mensagem: "Entre na sua conta para ver suas perguntas." });
        return;
      }
      try {
        const lista = await listarPerguntasDoUsuario(usuarioId, tipoAtual, { limit: TAMANHO_PAGINA });
        if (id === requisicaoAtual.current) {
          setEstado({ situacao: "pronto", perguntas: lista.items, total: lista.total });
        }
      } catch (error) {
        if (id !== requisicaoAtual.current) return;
        setEstado({
          situacao: "falha",
          mensagem: error instanceof Error ? error.message : "Não foi possível carregar suas perguntas.",
        });
      }
    },
    [usuarioId],
  );

  useFocusEffect(
    useCallback(() => {
      carregar(tipo);
    }, [carregar, tipo]),
  );

  function trocarAba(novo: TipoPerguntaUsuario) {
    if (novo === tipo) return;
    setTipo(novo);
    setErroMais(null);
    setEstado({ situacao: "carregando" });
  }

  async function puxarParaAtualizar() {
    setAtualizando(true);
    setErroMais(null);
    await carregar(tipo);
    setAtualizando(false);
  }

  async function carregarMais() {
    if (estado.situacao !== "pronto" || carregandoMais) return;
    if (!temMaisPerguntas(estado.perguntas.length, estado.total)) return;
    const id = requisicaoAtual.current;
    setCarregandoMais(true);
    setErroMais(null);
    try {
      const pagina = await listarPerguntasDoUsuario(usuarioId, tipo, {
        offset: estado.perguntas.length,
        limit: TAMANHO_PAGINA,
      });
      if (id !== requisicaoAtual.current) return;
      setEstado((atual) =>
        atual.situacao === "pronto"
          ? { situacao: "pronto", perguntas: mesclarPerguntas(atual.perguntas, pagina.items), total: pagina.total }
          : atual,
      );
    } catch (error) {
      setErroMais(error instanceof Error ? error.message : "Não foi possível carregar mais perguntas.");
    } finally {
      setCarregandoMais(false);
    }
  }

  function substituir(pergunta: PerguntaUsuario) {
    setEstado((atual) =>
      atual.situacao === "pronto"
        ? { ...atual, perguntas: atual.perguntas.map((item) => (item.id === pergunta.id ? pergunta : item)) }
        : atual,
    );
  }

  const abas = (
    <View accessibilityRole="tablist" style={styles.abas}>
      {ABAS_PERGUNTAS.map((aba) => {
        const ativa = aba.valor === tipo;
        return (
          <Pressable
            accessibilityRole="tab"
            accessibilityState={{ selected: ativa }}
            key={aba.valor}
            onPress={() => trocarAba(aba.valor)}
            style={[styles.aba, ativa ? styles.abaAtiva : null]}
          >
            <Text style={[styles.abaTexto, ativa ? styles.abaTextoAtiva : null]}>{aba.rotulo}</Text>
          </Pressable>
        );
      })}
    </View>
  );

  if (estado.situacao !== "pronto") {
    return (
      <View style={styles.tela}>
        <View style={styles.cabecalho}>{abas}</View>
        <View style={styles.centro}>
          {estado.situacao === "carregando" ? (
            <>
              <ActivityIndicator color={cores.acao} size="large" />
              <Text style={styles.avisoTexto}>Carregando perguntas…</Text>
            </>
          ) : (
            <>
              <Ionicons color={cores.erro} name="cloud-offline-outline" size={34} />
              <Text accessibilityLiveRegion="polite" style={styles.avisoTexto}>
                {estado.mensagem}
              </Text>
              {usuarioId ? (
                <Pressable accessibilityRole="button" onPress={() => carregar(tipo)} style={styles.botao}>
                  <Text style={styles.botaoTexto}>Tentar novamente</Text>
                </Pressable>
              ) : null}
            </>
          )}
        </View>
      </View>
    );
  }

  const vazio = descreverVazio(tipo);
  const haMais = temMaisPerguntas(estado.perguntas.length, estado.total);

  return (
    <FlatList
      contentContainerStyle={styles.lista}
      data={estado.perguntas}
      keyboardShouldPersistTaps="handled"
      keyExtractor={(pergunta) => pergunta.id}
      ListEmptyComponent={
        <View style={styles.centro}>
          <Ionicons color={cores.textoSuave} name="chatbubbles-outline" size={40} />
          <Text accessibilityRole="header" style={styles.vazioTitulo}>
            {vazio.titulo}
          </Text>
          <Text style={styles.avisoTexto}>{vazio.texto}</Text>
        </View>
      }
      ListFooterComponent={
        haMais || erroMais ? (
          <View style={styles.rodape}>
            {erroMais ? (
              <Text accessibilityRole="alert" style={styles.erro}>
                {erroMais}
              </Text>
            ) : null}
            {haMais ? (
              <Pressable
                accessibilityRole="button"
                accessibilityState={{ busy: carregandoMais }}
                disabled={carregandoMais}
                onPress={carregarMais}
                style={({ pressed }) => [styles.botaoMais, pressed ? styles.pressionado : null]}
              >
                {carregandoMais ? (
                  <ActivityIndicator color={cores.acao} />
                ) : (
                  <Text style={styles.botaoMaisTexto}>Carregar mais</Text>
                )}
              </Pressable>
            ) : null}
          </View>
        ) : null
      }
      ListHeaderComponent={
        <View style={styles.cabecalhoLista}>
          {abas}
          {estado.total ? (
            <Text style={styles.contagem}>
              {estado.total} {estado.total === 1 ? "pergunta" : "perguntas"}
            </Text>
          ) : null}
        </View>
      }
      refreshControl={<RefreshControl onRefresh={puxarParaAtualizar} refreshing={atualizando} />}
      renderItem={({ item }) => (
        <ItemPergunta aoResponder={substituir} nome={nome} pergunta={item} tipo={tipo} usuarioId={usuarioId} />
      )}
      style={styles.tela}
    />
  );
}

function ItemPergunta({
  pergunta,
  tipo,
  usuarioId,
  nome,
  aoResponder,
}: {
  pergunta: PerguntaUsuario;
  tipo: TipoPerguntaUsuario;
  usuarioId: string;
  nome: string;
  aoResponder: (pergunta: PerguntaUsuario) => void;
}) {
  const [resposta, setResposta] = useState("");
  const [enviando, setEnviando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const pendente = aguardaSuaResposta(tipo, pergunta);
  const situacao = descreverSituacaoPergunta(tipo, pergunta);

  async function enviar() {
    const mensagem = validarResposta(resposta);
    if (mensagem) {
      setErro(mensagem);
      return;
    }
    setEnviando(true);
    setErro(null);
    try {
      const atualizada = await responderPergunta(pergunta.anuncio_id, pergunta.id, usuarioId, resposta.trim());
      aoResponder({ ...pergunta, ...atualizada });
      setResposta("");
    } catch (error) {
      setErro(error instanceof Error ? error.message : "Não foi possível enviar a resposta.");
    } finally {
      setEnviando(false);
    }
  }

  return (
    <View style={styles.cartao}>
      <Link
        asChild
        href={{ pathname: "/anuncios/[id]", params: { id: pergunta.anuncio.id, usuarioId, nome } }}
      >
        <Pressable accessibilityRole="link" style={styles.anuncio}>
          <Ionicons color={cores.acao} name="pricetag-outline" size={16} />
          <Text numberOfLines={1} style={styles.anuncioTitulo}>
            {pergunta.anuncio.titulo}
          </Text>
          <Ionicons color={cores.textoSuave} name="chevron-forward" size={16} />
        </Pressable>
      </Link>

      <View style={styles.linhaTopo}>
        <View style={[styles.etiqueta, pendente ? styles.etiquetaPendente : pergunta.resposta ? styles.etiquetaOk : null]}>
          <Text
            style={[
              styles.etiquetaTexto,
              pendente ? styles.etiquetaTextoPendente : pergunta.resposta ? styles.etiquetaTextoOk : null,
            ]}
          >
            {situacao}
          </Text>
        </View>
        <Text style={styles.tempo}>{formatarTempoRelativo(pergunta.criado_em)}</Text>
      </View>

      <Text selectable style={styles.pergunta}>
        {pergunta.pergunta}
      </Text>

      {pergunta.resposta ? (
        <View style={styles.resposta}>
          <Text style={styles.respostaRotulo}>{tipo === "RECEBIDAS" ? "Sua resposta" : "Resposta do vendedor"}</Text>
          <Text selectable style={styles.respostaTexto}>
            {pergunta.resposta}
          </Text>
        </View>
      ) : null}

      {pendente ? (
        <View style={styles.formulario}>
          <TextInput
            accessibilityLabel="Sua resposta"
            editable={!enviando}
            maxLength={RESPOSTA_MAX}
            multiline
            onChangeText={(texto) => {
              setResposta(texto);
              if (erro) setErro(null);
            }}
            placeholder="Escreva sua resposta"
            placeholderTextColor={cores.textoSuave}
            style={[styles.campo, erro ? styles.campoErro : null]}
            textAlignVertical="top"
            value={resposta}
          />
          {erro ? (
            <Text accessibilityRole="alert" style={styles.erro}>
              {erro}
            </Text>
          ) : null}
          <Pressable
            accessibilityRole="button"
            accessibilityState={{ busy: enviando, disabled: enviando }}
            disabled={enviando}
            onPress={enviar}
            style={({ pressed }) => [styles.botao, pressed ? styles.pressionado : null, enviando ? styles.desabilitado : null]}
          >
            {enviando ? <ActivityIndicator color={cores.superficie} /> : <Text style={styles.botaoTexto}>Responder</Text>}
          </Pressable>
        </View>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  tela: { flex: 1, backgroundColor: cores.fundo },
  cabecalho: { padding: 16, paddingBottom: 0 },
  cabecalhoLista: { gap: 12 },
  lista: { gap: 12, padding: 16, paddingBottom: 32 },
  centro: { flex: 1, alignItems: "center", justifyContent: "center", gap: 12, padding: 24, minHeight: 280 },
  abas: {
    flexDirection: "row",
    padding: 4,
    borderRadius: raios.pill,
    backgroundColor: cores.superficie,
    borderWidth: 1,
    borderColor: cores.borda,
  },
  aba: { flex: 1, alignItems: "center", paddingVertical: 10, borderRadius: raios.pill },
  abaAtiva: { backgroundColor: cores.acao },
  abaTexto: { color: cores.textoSecundario, fontSize: 14, fontWeight: "700" },
  abaTextoAtiva: { color: cores.superficie },
  contagem: { color: cores.textoSecundario, fontSize: 13, fontWeight: "700" },
  cartao: {
    gap: 10,
    padding: 16,
    borderRadius: raios.grande,
    borderWidth: 1,
    borderColor: cores.borda,
    backgroundColor: cores.superficie,
  },
  anuncio: { flexDirection: "row", alignItems: "center", gap: 6 },
  anuncioTitulo: { flex: 1, color: cores.acao, fontSize: 14, fontWeight: "700" },
  linhaTopo: { flexDirection: "row", alignItems: "center", justifyContent: "space-between", gap: 8 },
  etiqueta: {
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderRadius: raios.pill,
    backgroundColor: cores.superficieSuave,
  },
  etiquetaPendente: { backgroundColor: "#FFF7E6" },
  etiquetaOk: { backgroundColor: cores.sucessoFundo },
  etiquetaTexto: { color: cores.textoSecundario, fontSize: 12, fontWeight: "700" },
  etiquetaTextoPendente: { color: "#8A5A00" },
  etiquetaTextoOk: { color: cores.sucesso },
  tempo: { color: cores.textoSuave, fontSize: 12 },
  pergunta: { color: cores.texto, fontSize: 15, lineHeight: 21, fontWeight: "600" },
  resposta: { gap: 4, padding: 12, borderRadius: raios.medio, backgroundColor: cores.superficieSuave },
  respostaRotulo: { color: cores.textoSecundario, fontSize: 12, fontWeight: "700" },
  respostaTexto: { color: cores.texto, fontSize: 14, lineHeight: 20 },
  formulario: { gap: 8 },
  campo: {
    minHeight: 80,
    padding: 12,
    borderWidth: 1,
    borderColor: cores.borda,
    borderRadius: raios.medio,
    color: cores.texto,
    fontSize: 14,
    lineHeight: 20,
    backgroundColor: cores.superficie,
  },
  campoErro: { borderColor: cores.erro, backgroundColor: cores.erroFundo },
  erro: { color: cores.erro, fontSize: 13 },
  botao: {
    minHeight: 46,
    alignItems: "center",
    justifyContent: "center",
    paddingHorizontal: 20,
    borderRadius: raios.pill,
    backgroundColor: cores.acao,
  },
  botaoTexto: { color: cores.superficie, fontSize: 15, fontWeight: "800" },
  rodape: { gap: 8, alignItems: "center" },
  botaoMais: {
    minHeight: 44,
    minWidth: 160,
    alignItems: "center",
    justifyContent: "center",
    paddingHorizontal: 20,
    borderRadius: raios.pill,
    borderWidth: 1,
    borderColor: cores.borda,
    backgroundColor: cores.superficie,
  },
  botaoMaisTexto: { color: cores.acao, fontSize: 14, fontWeight: "800" },
  pressionado: { opacity: 0.8 },
  desabilitado: { opacity: 0.6 },
  avisoTexto: { color: cores.textoSecundario, fontSize: 14, lineHeight: 20, textAlign: "center" },
  vazioTitulo: { color: cores.texto, fontSize: 17, fontWeight: "800" },
});
