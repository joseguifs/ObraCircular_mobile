import { Ionicons } from "@expo/vector-icons";
import { useLocalSearchParams, useRouter } from "expo-router";
import { useCallback, useEffect, useRef, useState } from "react";
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";

import { PainelPix } from "@/components/PainelPix";
import { COR_DESTAQUE, COR_DESTAQUE_TEXTO, SeloDestaque } from "@/components/SeloDestaque";
import {
  compraEmAndamento,
  descreverCompraDestaque,
  descreverInicioDestaque,
  estaEmDestaque,
  podeDestacar,
} from "@/features/anuncios/destaque";
import { coresStatusPedido } from "@/features/pagamentos/coresStatus";
import { lerParametro } from "@/features/pagamentos/pagamento";
import { ehIdentificadorValido, formatarPreco } from "@/features/usuarios/perfil";
import { Anuncio, obterAnuncio } from "@/services/anuncios";
import {
  CompraDestaque,
  consultarPrecoDestaque,
  iniciarCheckoutDestaque,
  listarComprasDestaque,
  obterCompraDestaque,
  PrecoDestaque,
  simularPagamentoDestaque,
  sincronizarCompraDestaque,
} from "@/services/destaques";
import { cores, raios } from "@/theme/tokens";

// Enquanto o Pix não é confirmado, consulta o backend periodicamente (como na tela do pedido).
const INTERVALO_CONSULTA_MS = 5000;
// A cada N consultas, pergunta direto ao Mercado Pago (caso o webhook atrase ou não esteja configurado).
const CONSULTAS_POR_SINCRONIZACAO = 4;

type Estado =
  | { situacao: "carregando" }
  | { situacao: "falha"; mensagem: string }
  | { situacao: "pronto"; anuncio: Anuncio; preco: PrecoDestaque };

/** Compra do destaque de um anúncio do vendedor: mostra o preço, gera o Pix e acompanha a confirmação. */
export default function DestacarAnuncioScreen() {
  const params = useLocalSearchParams<{ id: string; usuarioId?: string; nome?: string }>();
  const router = useRouter();
  const anuncioId = lerParametro(params.id) ?? "";
  const usuarioId = lerParametro(params.usuarioId) ?? "";
  const nome = lerParametro(params.nome) ?? "";
  const [estado, setEstado] = useState<Estado>({ situacao: "carregando" });
  const [compra, setCompra] = useState<CompraDestaque | null>(null);
  const [gerando, setGerando] = useState(false);
  const [simulando, setSimulando] = useState(false);
  const [atualizando, setAtualizando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const consultas = useRef(0);

  const carregar = useCallback(async () => {
    if (!ehIdentificadorValido(usuarioId)) {
      setEstado({ situacao: "falha", mensagem: "Entre na sua conta para destacar seus anúncios." });
      return;
    }
    if (!ehIdentificadorValido(anuncioId)) {
      setEstado({ situacao: "falha", mensagem: "Anúncio inválido. Volte para Meus anúncios e tente novamente." });
      return;
    }
    try {
      const [anuncio, preco, compras] = await Promise.all([
        obterAnuncio(anuncioId),
        consultarPrecoDestaque(),
        listarComprasDestaque(usuarioId, anuncioId),
      ]);
      if (anuncio.vendedor_id.toLowerCase() !== usuarioId.toLowerCase()) {
        setEstado({ situacao: "falha", mensagem: "Somente o vendedor pode destacar este anúncio." });
        return;
      }
      setEstado({ situacao: "pronto", anuncio, preco });
      // Retoma um Pix ainda em aberto (ex.: o vendedor saiu da tela antes de pagar).
      setCompra(compras.find((item) => compraEmAndamento(item) && item.pix) ?? null);
    } catch (error) {
      setEstado({
        situacao: "falha",
        mensagem: error instanceof Error ? error.message : "Não foi possível carregar o destaque.",
      });
    }
  }, [anuncioId, usuarioId]);

  useEffect(() => {
    void carregar();
  }, [carregar]);

  const atualizarCompra = useCallback(
    async (consultarMercadoPago: boolean) => {
      if (!compra) return;
      setAtualizando(true);
      try {
        const resposta = consultarMercadoPago
          ? await sincronizarCompraDestaque(compra.id, usuarioId)
          : await obterCompraDestaque(compra.id, usuarioId);
        setCompra(resposta);
        setErro(null);
        if (resposta.status === "ATIVO" && estado.situacao === "pronto") {
          // Reflete o novo prazo no resumo do anúncio.
          setEstado({ ...estado, anuncio: { ...estado.anuncio, destaque_ate: resposta.anuncio_destaque_ate } });
        }
      } catch (error) {
        setErro(error instanceof Error ? error.message : "Não foi possível consultar o pagamento do destaque.");
      } finally {
        setAtualizando(false);
      }
    },
    [compra, estado, usuarioId],
  );

  const emAndamento = compra ? compraEmAndamento(compra) : false;
  const atualizarRef = useRef(atualizarCompra);
  atualizarRef.current = atualizarCompra;
  useEffect(() => {
    if (!emAndamento) return;
    consultas.current = 0;
    const intervalo = setInterval(() => {
      consultas.current += 1;
      void atualizarRef.current(consultas.current % CONSULTAS_POR_SINCRONIZACAO === 0);
    }, INTERVALO_CONSULTA_MS);
    return () => clearInterval(intervalo);
  }, [emAndamento]);

  async function gerarPix() {
    setGerando(true);
    setErro(null);
    try {
      setCompra(await iniciarCheckoutDestaque({ anuncio_id: anuncioId, vendedor_id: usuarioId }));
    } catch (error) {
      setErro(error instanceof Error ? error.message : "Não foi possível gerar o Pix. Tente novamente.");
    } finally {
      setGerando(false);
    }
  }

  async function simularPagamento() {
    if (!compra) return;
    setSimulando(true);
    setErro(null);
    try {
      const resposta = await simularPagamentoDestaque(compra.id, usuarioId);
      setCompra(resposta);
      if (estado.situacao === "pronto") {
        setEstado({ ...estado, anuncio: { ...estado.anuncio, destaque_ate: resposta.anuncio_destaque_ate } });
      }
    } catch (error) {
      setErro(error instanceof Error ? error.message : "Não foi possível simular o pagamento.");
    } finally {
      setSimulando(false);
    }
  }

  function voltarParaMeusAnuncios() {
    router.replace({ pathname: "/anuncios/meus", params: { usuarioId, nome } });
  }

  if (estado.situacao === "carregando") {
    return (
      <View accessibilityLiveRegion="polite" style={styles.centro}>
        <ActivityIndicator color={cores.acao} size="large" />
        <Text style={styles.avisoTexto}>Carregando o destaque…</Text>
      </View>
    );
  }

  if (estado.situacao === "falha") {
    return (
      <View style={styles.centro}>
        <Ionicons color={cores.erro} name="alert-circle-outline" size={34} />
        <Text accessibilityLiveRegion="polite" style={styles.avisoTexto}>{estado.mensagem}</Text>
        <Pressable
          accessibilityRole="button"
          onPress={() => {
            setEstado({ situacao: "carregando" });
            void carregar();
          }}
          style={styles.botaoPrimario}
        >
          <Text style={styles.botaoPrimarioTexto}>Tentar novamente</Text>
        </Pressable>
      </View>
    );
  }

  const { anuncio, preco } = estado;
  const destacado = estaEmDestaque(anuncio);
  const status = compra ? descreverCompraDestaque(compra) : null;
  const tom = status ? coresStatusPedido[status.tom] : null;
  const mostrarOferta = !compra || (!emAndamento && compra.status !== "ATIVO");

  return (
    <ScrollView contentContainerStyle={styles.conteudo}>
      <View style={styles.anuncio}>
        <Text style={styles.rotulo}>Anúncio</Text>
        <Text numberOfLines={2} style={styles.anuncioTitulo}>{anuncio.titulo}</Text>
        {destacado ? <SeloDestaque /> : null}
      </View>

      {status && tom ? (
        <View accessibilityLiveRegion="polite" style={[styles.status, { backgroundColor: tom.fundo }]}>
          <Ionicons color={tom.texto} name={compra?.status === "ATIVO" ? "star" : tom.icone} size={36} />
          <Text accessibilityRole="header" style={[styles.statusTitulo, { color: tom.texto }]}>{status.rotulo}</Text>
          <Text style={styles.statusDescricao}>{status.descricao}</Text>
        </View>
      ) : null}

      {emAndamento && compra?.pix ? (
        <PainelPix
          aoVencer={() => void atualizarCompra(true)}
          instrucao={
            compra.simulado
              ? "Pix de demonstração: este código não pode ser pago em nenhum banco. Use o botão abaixo para simular a confirmação."
              : "Escaneie o QR code ou copie o código e cole na área Pix do app do seu banco. O destaque é ativado logo após a confirmação."
          }
          pix={compra.pix}
          valor={compra.valor}
        />
      ) : null}

      {emAndamento && compra?.simulado ? (
        <View style={styles.simulacao}>
          <Pressable
            accessibilityHint="Confirma o Pix de demonstração e ativa o destaque, sem cobrança real"
            accessibilityRole="button"
            accessibilityState={{ busy: simulando, disabled: simulando }}
            disabled={simulando}
            onPress={simularPagamento}
            style={({ pressed }) => [styles.botaoSimular, pressed || simulando ? styles.botaoSimularPressionado : null]}
          >
            {simulando ? (
              <ActivityIndicator color={cores.superficie} />
            ) : (
              <Ionicons color={cores.superficie} name="checkmark-done" size={19} />
            )}
            <Text style={styles.botaoSimularTexto}>{simulando ? "Confirmando…" : "Simular pagamento aprovado"}</Text>
          </Pressable>
          <AvisoSimulacao />
        </View>
      ) : null}

      {mostrarOferta && podeDestacar(anuncio) ? (
        <View style={styles.oferta}>
          <View style={styles.fita} />
          <View style={styles.ofertaCorpo}>
            <Text style={styles.preco}>{formatarPreco(preco.valor)}</Text>
            <Text style={styles.duracao}>{preco.duracao_dias} dias no topo das buscas</Text>
            <View style={styles.beneficios}>
              <Beneficio texto="Seu anúncio aparece antes dos outros na página inicial e nas buscas." />
              <Beneficio texto="Ganha o selo Em destaque nos resultados." />
              <Beneficio texto={descreverInicioDestaque(anuncio.destaque_ate)} />
            </View>
            <Pressable
              accessibilityRole="button"
              accessibilityState={{ busy: gerando, disabled: gerando }}
              disabled={gerando}
              onPress={gerarPix}
              style={({ pressed }) => [styles.botaoDestaque, pressed || gerando ? styles.botaoDestaquePressionado : null]}
            >
              {gerando ? (
                <ActivityIndicator color={COR_DESTAQUE_TEXTO} />
              ) : (
                <Ionicons color={COR_DESTAQUE_TEXTO} name="qr-code-outline" size={19} />
              )}
              <Text style={styles.botaoDestaqueTexto}>
                {gerando ? "Gerando Pix…" : `${destacado ? "Estender" : "Destacar"} por ${formatarPreco(preco.valor)} com Pix`}
              </Text>
            </Pressable>
            {preco.simulado ? <AvisoSimulacao /> : null}
          </View>
        </View>
      ) : null}

      {!podeDestacar(anuncio) && !compra ? (
        <Text style={styles.avisoTexto}>Apenas anúncios disponíveis podem ser destacados.</Text>
      ) : null}

      {erro ? <Text accessibilityRole="alert" style={styles.erro}>{erro}</Text> : null}

      {emAndamento && !compra?.simulado ? (
        <Pressable
          accessibilityRole="button"
          accessibilityState={{ busy: atualizando }}
          disabled={atualizando}
          onPress={() => void atualizarCompra(true)}
          style={({ pressed }) => [styles.botaoSecundario, pressed ? styles.botaoSecundarioPressionado : null]}
        >
          {atualizando ? <ActivityIndicator color={cores.acao} /> : <Ionicons color={cores.acao} name="refresh" size={18} />}
          <Text style={styles.botaoSecundarioTexto}>Já paguei, atualizar</Text>
        </Pressable>
      ) : null}

      {compra?.status === "ATIVO" ? (
        <Pressable
          accessibilityRole="button"
          onPress={() => setCompra(null)}
          style={({ pressed }) => [styles.botaoSecundario, pressed ? styles.botaoSecundarioPressionado : null]}
        >
          <Ionicons color={cores.acao} name="add-circle-outline" size={18} />
          <Text style={styles.botaoSecundarioTexto}>Estender por mais {preco.duracao_dias} dias</Text>
        </Pressable>
      ) : null}

      <Pressable accessibilityRole="link" onPress={voltarParaMeusAnuncios} style={styles.link}>
        <Text style={styles.linkTexto}>Voltar para Meus anúncios</Text>
      </Pressable>
    </ScrollView>
  );
}

function AvisoSimulacao() {
  return (
    <View style={styles.aviso}>
      <Ionicons color={cores.textoSecundario} name="information-circle-outline" size={15} />
      <Text style={styles.avisoSimulacao}>Modo demonstração: nenhuma cobrança real é feita.</Text>
    </View>
  );
}

function Beneficio({ texto }: { texto: string }) {
  return (
    <View style={styles.beneficio}>
      <Ionicons color={cores.destaque} name="checkmark-circle" size={17} />
      <Text style={styles.beneficioTexto}>{texto}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  centro: { flex: 1, alignItems: "center", justifyContent: "center", gap: 12, padding: 32 },
  avisoTexto: { color: cores.textoSecundario, fontSize: 14, lineHeight: 20, textAlign: "center" },
  conteudo: { padding: 18, gap: 14, width: "100%", maxWidth: 560, alignSelf: "center" },
  anuncio: {
    gap: 6,
    padding: 16,
    borderWidth: 1,
    borderColor: cores.borda,
    borderRadius: raios.grande,
    backgroundColor: cores.superficie,
  },
  rotulo: { color: cores.textoSuave, fontSize: 11, fontWeight: "800", letterSpacing: 0.8, textTransform: "uppercase" },
  anuncioTitulo: { color: cores.texto, fontSize: 17, lineHeight: 23, fontWeight: "800" },
  status: { alignItems: "center", gap: 8, padding: 20, borderRadius: raios.grande },
  statusTitulo: { fontSize: 19, fontWeight: "800", textAlign: "center" },
  statusDescricao: { color: "#3F4E5F", fontSize: 14, lineHeight: 21, textAlign: "center" },
  oferta: {
    overflow: "hidden",
    borderWidth: 1.5,
    borderColor: COR_DESTAQUE,
    borderRadius: raios.grande,
    backgroundColor: cores.superficie,
  },
  // Faixa de sinalização (amarelo e preto), a mesma ideia da fita da versão web.
  fita: { height: 8, backgroundColor: COR_DESTAQUE, borderBottomWidth: 2, borderBottomColor: COR_DESTAQUE_TEXTO },
  ofertaCorpo: { padding: 18, gap: 4 },
  preco: { color: cores.texto, fontSize: 32, fontWeight: "800", letterSpacing: -0.8 },
  duracao: { color: cores.textoSecundario, fontSize: 14, fontWeight: "700" },
  beneficios: { gap: 10, marginTop: 14, marginBottom: 18 },
  beneficio: { flexDirection: "row", alignItems: "flex-start", gap: 8 },
  beneficioTexto: { flex: 1, color: cores.texto, fontSize: 14, lineHeight: 20 },
  botaoDestaque: {
    minHeight: 52,
    paddingHorizontal: 16,
    borderRadius: raios.grande,
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 8,
    backgroundColor: COR_DESTAQUE,
  },
  botaoDestaquePressionado: { opacity: 0.85 },
  botaoDestaqueTexto: { color: COR_DESTAQUE_TEXTO, fontSize: 15, fontWeight: "800" },
  erro: { color: cores.erro, fontSize: 13, lineHeight: 19 },
  simulacao: { gap: 8 },
  botaoSimular: {
    minHeight: 52,
    paddingHorizontal: 16,
    borderRadius: raios.grande,
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 8,
    backgroundColor: cores.acao,
  },
  botaoSimularPressionado: { backgroundColor: cores.acaoPressionada },
  botaoSimularTexto: { color: cores.superficie, fontSize: 15, fontWeight: "800" },
  aviso: { flexDirection: "row", alignItems: "center", justifyContent: "center", gap: 5, marginTop: 8 },
  avisoSimulacao: { color: cores.textoSecundario, fontSize: 12, fontWeight: "600", textAlign: "center" },
  botaoPrimario: { paddingHorizontal: 20, paddingVertical: 12, borderRadius: raios.medio, backgroundColor: cores.acao },
  botaoPrimarioTexto: { color: cores.superficie, fontSize: 14, fontWeight: "800" },
  botaoSecundario: {
    minHeight: 48,
    borderRadius: raios.grande,
    borderWidth: 1,
    borderColor: cores.acao,
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 8,
  },
  botaoSecundarioPressionado: { backgroundColor: cores.superficieSuave },
  botaoSecundarioTexto: { color: cores.acao, fontSize: 14, fontWeight: "800" },
  link: { alignItems: "center", padding: 8 },
  linkTexto: { color: cores.acao, fontSize: 14, fontWeight: "700" },
});
