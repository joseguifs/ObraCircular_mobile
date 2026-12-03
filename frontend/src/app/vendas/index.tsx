import { Ionicons } from "@expo/vector-icons";
import { useFocusEffect, useLocalSearchParams } from "expo-router";
import { useCallback, useState } from "react";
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

import { formatarQuantidade } from "@/features/anuncios/materiais";
import type { UnidadeMaterial } from "@/features/anuncios/materiais";
import { lerParametro } from "@/features/pagamentos/pagamento";
import { formatarPreco } from "@/features/usuarios/perfil";
import {
  DIGITOS_PIN,
  descreverSituacaoEntrega,
  normalizarPin,
  pinCompleto,
  situacaoEntrega,
} from "@/features/vendas/entrega";
import type { SituacaoEntrega } from "@/features/vendas/entrega";
import { ErroApi } from "@/services/api";
import { confirmarEntrega, listarVendas, Venda } from "@/services/vendas";
import { cores, raios } from "@/theme/tokens";

type Estado =
  | { situacao: "carregando" }
  | { situacao: "falha"; mensagem: string }
  | { situacao: "pronto"; vendas: Venda[] };

const CORES_SITUACAO: Record<SituacaoEntrega, { fundo: string; texto: string; icone: keyof typeof Ionicons.glyphMap }> = {
  pendente: { fundo: "#FFF7E6", texto: "#8A5A00", icone: "time-outline" },
  entregue: { fundo: cores.sucessoFundo, texto: cores.sucesso, icone: "checkmark-circle" },
  bloqueada: { fundo: cores.erroFundo, texto: cores.erro, icone: "lock-closed-outline" },
};

function formatarDataHora(valor: string | null) {
  if (!valor) return "";
  const data = new Date(valor);
  if (Number.isNaN(data.getTime())) return "";
  return new Intl.DateTimeFormat("pt-BR", { dateStyle: "short", timeStyle: "short" }).format(data);
}

export default function MinhasVendasScreen() {
  const params = useLocalSearchParams<{ usuarioId?: string }>();
  const usuarioId = lerParametro(params.usuarioId) ?? "";
  const [estado, setEstado] = useState<Estado>({ situacao: "carregando" });
  const [atualizando, setAtualizando] = useState(false);

  const carregar = useCallback(async () => {
    if (!usuarioId) {
      setEstado({ situacao: "falha", mensagem: "Entre na sua conta para ver suas vendas." });
      return;
    }
    try {
      setEstado({ situacao: "pronto", vendas: await listarVendas(usuarioId) });
    } catch (error) {
      setEstado({
        situacao: "falha",
        mensagem: error instanceof Error ? error.message : "Não foi possível carregar suas vendas.",
      });
    }
  }, [usuarioId]);

  useFocusEffect(
    useCallback(() => {
      carregar();
    }, [carregar]),
  );

  async function puxarParaAtualizar() {
    setAtualizando(true);
    await carregar();
    setAtualizando(false);
  }

  function substituir(venda: Venda) {
    setEstado((atual) =>
      atual.situacao === "pronto"
        ? { situacao: "pronto", vendas: atual.vendas.map((item) => (item.id === venda.id ? venda : item)) }
        : atual,
    );
  }

  if (estado.situacao === "carregando") {
    return (
      <View style={styles.centro}>
        <ActivityIndicator color={cores.acao} size="large" />
        <Text style={styles.avisoTexto}>Carregando vendas…</Text>
      </View>
    );
  }

  if (estado.situacao === "falha") {
    return (
      <View style={styles.centro}>
        <Ionicons color={cores.erro} name="cloud-offline-outline" size={34} />
        <Text accessibilityLiveRegion="polite" style={styles.avisoTexto}>{estado.mensagem}</Text>
        {usuarioId ? (
          <Pressable accessibilityRole="button" onPress={carregar} style={styles.botao}>
            <Text style={styles.botaoTexto}>Tentar novamente</Text>
          </Pressable>
        ) : null}
      </View>
    );
  }

  return (
    <FlatList
      contentContainerStyle={estado.vendas.length ? styles.lista : styles.listaVazia}
      data={estado.vendas}
      keyboardShouldPersistTaps="handled"
      keyExtractor={(venda) => venda.id}
      refreshControl={<RefreshControl onRefresh={puxarParaAtualizar} refreshing={atualizando} />}
      ListEmptyComponent={
        <View style={styles.centro}>
          <Ionicons color={cores.textoSuave} name="storefront-outline" size={40} />
          <Text accessibilityRole="header" style={styles.vazioTitulo}>Nenhuma venda ainda</Text>
          <Text style={styles.avisoTexto}>Quando um comprador pagar com Pix, a venda aparece aqui.</Text>
        </View>
      }
      renderItem={({ item }) => (
        <ItemVenda aoAtualizar={carregar} aoConfirmar={substituir} vendedorId={usuarioId} venda={item} />
      )}
    />
  );
}

function ItemVenda({
  venda,
  vendedorId,
  aoConfirmar,
  aoAtualizar,
}: {
  venda: Venda;
  vendedorId: string;
  aoConfirmar: (venda: Venda) => void;
  aoAtualizar: () => void;
}) {
  const [pin, setPin] = useState("");
  const [enviando, setEnviando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const situacao = situacaoEntrega(venda);
  const descricao = descreverSituacaoEntrega(situacao);
  const tom = CORES_SITUACAO[situacao];
  const podeEnviar = pinCompleto(pin) && !enviando;

  async function confirmar() {
    if (!podeEnviar) return;
    setEnviando(true);
    setErro(null);
    try {
      aoConfirmar(await confirmarEntrega(venda.id, { vendedor_id: vendedorId, pin }));
      setPin("");
    } catch (error) {
      setErro(error instanceof Error ? error.message : "Não foi possível validar o PIN.");
      setPin("");
      // Atualiza as tentativas restantes ou o bloqueio informados pelo backend.
      if (error instanceof ErroApi && (error.status === 400 || error.status === 409 || error.status === 423)) {
        aoAtualizar();
      }
    } finally {
      setEnviando(false);
    }
  }

  return (
    <View style={styles.cartao}>
      <Text numberOfLines={2} style={styles.titulo}>{venda.titulo}</Text>
      <Text style={styles.valor}>{formatarPreco(venda.valor_total)}</Text>
      <Text style={styles.detalhe}>
        {formatarQuantidade(venda.quantidade, venda.unidade as UnidadeMaterial)} · Comprador: {venda.comprador_nome}
      </Text>
      <Text style={styles.detalhe}>
        {situacao === "entregue"
          ? `Entregue em ${formatarDataHora(venda.entregue_em)}`
          : `Pago em ${formatarDataHora(venda.pago_em)}`}
      </Text>

      <View style={[styles.etiqueta, { backgroundColor: tom.fundo }]}>
        <Ionicons color={tom.texto} name={tom.icone} size={14} />
        <Text style={[styles.etiquetaTexto, { color: tom.texto }]}>{descricao.rotulo}</Text>
      </View>

      {situacao !== "entregue" ? <Text style={styles.instrucao}>{descricao.descricao}</Text> : null}

      {venda.contestacao_ativa ? (
        <View accessibilityRole="alert" style={styles.contestacao}>
          <Ionicons color={cores.erro} name="flag" size={16} />
          <Text style={styles.contestacaoTexto}>
            O comprador contestou esta venda. O repasse fica bloqueado até a equipe da Obra Circular analisar o caso.
          </Text>
        </View>
      ) : null}

      {situacao === "pendente" ? (
        <View style={styles.validacao}>
          <TextInput
            accessibilityHint="Digite o PIN de 6 dígitos informado pelo comprador."
            accessibilityLabel="PIN de entrega"
            autoComplete="off"
            editable={!enviando}
            inputMode="numeric"
            keyboardType="number-pad"
            maxLength={DIGITOS_PIN}
            onChangeText={(texto) => {
              setPin(normalizarPin(texto));
              setErro(null);
            }}
            onSubmitEditing={confirmar}
            placeholder="000000"
            placeholderTextColor={cores.textoSuave}
            returnKeyType="done"
            style={[styles.campoPin, erro ? styles.campoPinErro : null]}
            textContentType="oneTimeCode"
            value={pin}
          />
          <Pressable
            accessibilityRole="button"
            accessibilityState={{ busy: enviando, disabled: !podeEnviar }}
            disabled={!podeEnviar}
            onPress={confirmar}
            style={({ pressed }) => [
              styles.botaoConfirmar,
              pressed ? styles.botaoConfirmarPressionado : null,
              !podeEnviar ? styles.desabilitado : null,
            ]}
          >
            {enviando ? (
              <ActivityIndicator color={cores.superficie} />
            ) : (
              <Ionicons color={cores.superficie} name="checkmark-done" size={18} />
            )}
            <Text style={styles.botaoTexto}>Confirmar entrega</Text>
          </Pressable>
          <Text style={styles.tentativas}>
            {venda.tentativas_restantes === 1
              ? "1 tentativa restante"
              : `${venda.tentativas_restantes} tentativas restantes`}
          </Text>
        </View>
      ) : null}

      {erro ? <Text accessibilityRole="alert" style={styles.erro}>{erro}</Text> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  centro: { flex: 1, alignItems: "center", justifyContent: "center", gap: 10, padding: 32 },
  avisoTexto: { color: cores.textoSecundario, fontSize: 14, lineHeight: 20, textAlign: "center" },
  vazioTitulo: { color: cores.texto, fontSize: 18, fontWeight: "800" },
  botao: { paddingHorizontal: 20, paddingVertical: 12, borderRadius: raios.medio, backgroundColor: cores.acao },
  botaoTexto: { color: cores.superficie, fontSize: 14, fontWeight: "800" },
  lista: { padding: 16, gap: 12, width: "100%", maxWidth: 560, alignSelf: "center" },
  listaVazia: { flexGrow: 1 },
  cartao: {
    gap: 4,
    padding: 16,
    borderWidth: 1,
    borderColor: cores.borda,
    borderRadius: raios.grande,
    backgroundColor: cores.superficie,
  },
  titulo: { color: cores.texto, fontSize: 15, fontWeight: "700" },
  valor: { color: cores.texto, fontSize: 18, fontWeight: "800" },
  detalhe: { color: cores.textoSecundario, fontSize: 12.5, fontWeight: "600" },
  etiqueta: {
    flexDirection: "row",
    alignItems: "center",
    alignSelf: "flex-start",
    gap: 5,
    marginTop: 6,
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderRadius: raios.pill,
  },
  etiquetaTexto: { fontSize: 12, fontWeight: "800" },
  instrucao: { marginTop: 6, color: cores.textoSecundario, fontSize: 13, lineHeight: 19 },
  validacao: { gap: 10, marginTop: 10 },
  campoPin: {
    minHeight: 54,
    paddingHorizontal: 14,
    borderWidth: 1,
    borderColor: cores.borda,
    borderRadius: raios.medio,
    backgroundColor: cores.superficieSuave,
    color: cores.texto,
    fontSize: 26,
    fontWeight: "800",
    letterSpacing: 8,
    textAlign: "center",
    fontVariant: ["tabular-nums"],
  },
  campoPinErro: { borderColor: cores.erro },
  botaoConfirmar: {
    minHeight: 50,
    borderRadius: raios.grande,
    backgroundColor: cores.destaque,
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 8,
  },
  botaoConfirmarPressionado: { backgroundColor: cores.sucesso },
  desabilitado: { opacity: 0.5 },
  tentativas: { color: cores.textoSuave, fontSize: 12, textAlign: "center" },
  contestacao: {
    flexDirection: "row",
    alignItems: "flex-start",
    gap: 8,
    padding: 12,
    borderRadius: raios.medio,
    backgroundColor: cores.erroFundo,
  },
  contestacaoTexto: { flex: 1, color: cores.erro, fontSize: 13.5, lineHeight: 19, fontWeight: "600" },
  erro: { marginTop: 6, color: cores.erro, fontSize: 13, lineHeight: 19 },
});
