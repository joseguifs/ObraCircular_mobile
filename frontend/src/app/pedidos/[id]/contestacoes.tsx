import { Ionicons } from "@expo/vector-icons";
import { useLocalSearchParams } from "expo-router";
import { useCallback, useEffect, useRef, useState } from "react";
import {
  ActivityIndicator,
  KeyboardAvoidingView,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from "react-native";

import { OpcoesFormulario } from "@/components/OpcoesFormulario";
import {
  DESCRICAO_CONTESTACAO_MAX,
  descreverStatusContestacao,
  ErrosContestacao,
  formatarPrazo,
  MOTIVOS_CONTESTACAO,
  MotivoContestacao,
  rotuloMotivoContestacao,
  validarContestacao,
} from "@/features/pagamentos/contestacao";
import { coresStatusPedido } from "@/features/pagamentos/coresStatus";
import { descreverStatusPedido, lerParametro } from "@/features/pagamentos/pagamento";
import { formatarPreco } from "@/features/usuarios/perfil";
import { abrirContestacao, Contestacao, listarContestacoes, obterPedido, Pedido } from "@/services/pedidos";
import { cores, raios } from "@/theme/tokens";

type Estado =
  | { situacao: "carregando" }
  | { situacao: "falha"; mensagem: string }
  | { situacao: "pronto"; pedido: Pedido; contestacoes: Contestacao[] };

function protocolo(id: string) {
  return id.slice(0, 8).toUpperCase();
}

export default function ContestacoesPedidoScreen() {
  const params = useLocalSearchParams<{ id: string; usuarioId?: string }>();
  const pedidoId = lerParametro(params.id) ?? "";
  const usuarioId = lerParametro(params.usuarioId) ?? "";
  const [estado, setEstado] = useState<Estado>({ situacao: "carregando" });
  const [motivo, setMotivo] = useState<MotivoContestacao | "">("");
  const [descricao, setDescricao] = useState("");
  const [erros, setErros] = useState<ErrosContestacao>({});
  const [erroEnvio, setErroEnvio] = useState<string | null>(null);
  const [protocoloEnviado, setProtocoloEnviado] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);
  // Bloqueia cliques repetidos antes de o estado "enviando" chegar à tela.
  const envioEmCurso = useRef(false);

  const carregar = useCallback(async () => {
    if (!pedidoId || !usuarioId) {
      setEstado({ situacao: "falha", mensagem: "Pedido inválido. Volte para Meus pedidos e tente novamente." });
      return;
    }
    try {
      const [pedido, historico] = await Promise.all([
        obterPedido(pedidoId, usuarioId),
        listarContestacoes(pedidoId, usuarioId),
      ]);
      setEstado({ situacao: "pronto", pedido, contestacoes: historico.items });
    } catch (error) {
      setEstado({
        situacao: "falha",
        mensagem: error instanceof Error ? error.message : "Não foi possível carregar o pedido.",
      });
    }
  }, [pedidoId, usuarioId]);

  useEffect(() => {
    carregar();
  }, [carregar]);

  async function enviar() {
    if (envioEmCurso.current) return;
    const novosErros = validarContestacao(motivo, descricao);
    setErros(novosErros);
    setProtocoloEnviado(null);
    if (Object.keys(novosErros).length || !motivo) return;

    envioEmCurso.current = true;
    setEnviando(true);
    setErroEnvio(null);
    try {
      const contestacao = await abrirContestacao(pedidoId, {
        comprador_id: usuarioId,
        motivo,
        descricao: descricao.trim(),
      });
      setProtocoloEnviado(protocolo(contestacao.id));
      setMotivo("");
      setDescricao("");
    } catch (error) {
      // A descrição digitada é mantida para o comprador tentar de novo.
      setErroEnvio(error instanceof Error ? error.message : "Não foi possível enviar a contestação.");
    } finally {
      envioEmCurso.current = false;
      setEnviando(false);
      // Mesmo após erro: a resposta pode ter se perdido com a contestação já criada.
      await carregar();
    }
  }

  if (estado.situacao !== "pronto") {
    return (
      <View style={styles.centro}>
        {estado.situacao === "falha" ? (
          <>
            <Ionicons color={cores.erro} name="cloud-offline-outline" size={34} />
            <Text accessibilityLiveRegion="polite" style={styles.avisoTexto}>{estado.mensagem}</Text>
            <Pressable accessibilityRole="button" onPress={carregar} style={styles.botaoPrimario}>
              <Text style={styles.botaoPrimarioTexto}>Tentar novamente</Text>
            </Pressable>
          </>
        ) : (
          <>
            <ActivityIndicator color={cores.acao} size="large" />
            <Text style={styles.avisoTexto}>Carregando contestações…</Text>
          </>
        )}
      </View>
    );
  }

  const { pedido, contestacoes } = estado;
  const statusPedido = descreverStatusPedido(pedido.status);
  const prazo = formatarPrazo(pedido.prazo_contestacao_em);

  return (
    <KeyboardAvoidingView behavior={Platform.OS === "ios" ? "padding" : undefined} style={styles.flex}>
      <ScrollView contentContainerStyle={styles.conteudo} keyboardShouldPersistTaps="handled">
        <View style={styles.cartao}>
          <Text style={styles.titulo}>{pedido.titulo}</Text>
          <Text style={styles.valor}>{formatarPreco(pedido.valor_total)}</Text>
          <Text style={styles.detalhe}>
            {statusPedido.rotulo} · Pedido {protocolo(pedido.id)}
          </Text>
        </View>

        {protocoloEnviado ? (
          <View accessibilityLiveRegion="polite" style={[styles.aviso, styles.avisoSucesso]}>
            <Ionicons color={cores.sucesso} name="checkmark-circle" size={22} />
            <Text style={[styles.avisoCorpo, { color: cores.sucesso }]}>
              Contestação enviada (protocolo {protocoloEnviado}). O valor fica retido até a análise da equipe.
            </Text>
          </View>
        ) : null}

        {pedido.pode_contestar ? (
          <View style={styles.cartao}>
            <Text accessibilityRole="header" style={styles.secao}>Abrir contestação</Text>
            <Text style={styles.texto}>
              Conte o que aconteceu com o material. Enquanto a contestação estiver em análise, o valor pago não é
              repassado ao vendedor.
              {prazo
                ? ` Você pode contestar até ${prazo}.`
                : " Depois que a entrega for confirmada com o PIN, você terá alguns dias para contestar."}
            </Text>

            <View style={styles.formulario}>
              <OpcoesFormulario
                disabled={enviando}
                erro={erros.motivo}
                onChange={(valor) => {
                  setMotivo(valor as MotivoContestacao);
                  setErros((atuais) => ({ ...atuais, motivo: undefined }));
                }}
                opcoes={MOTIVOS_CONTESTACAO}
                rotulo="Motivo"
                valor={motivo}
              />

              <Text style={styles.rotulo}>Descrição</Text>
              <TextInput
                accessibilityHint="Descreva o problema com o material recebido."
                accessibilityLabel="Descrição da contestação"
                editable={!enviando}
                maxLength={DESCRICAO_CONTESTACAO_MAX}
                multiline
                onChangeText={(valor) => {
                  setDescricao(valor);
                  if (erros.descricao) setErros((atuais) => ({ ...atuais, descricao: undefined }));
                }}
                placeholder="Ex.: 30 das 200 telhas chegaram quebradas."
                placeholderTextColor={cores.textoSuave}
                style={[styles.campo, erros.descricao ? styles.campoErro : null]}
                textAlignVertical="top"
                value={descricao}
              />
              <View style={styles.linhaCampo}>
                {erros.descricao ? (
                  <Text accessibilityLiveRegion="polite" style={styles.erro}>{erros.descricao}</Text>
                ) : (
                  <View />
                )}
                <Text style={styles.contador}>
                  {descricao.trim().length}/{DESCRICAO_CONTESTACAO_MAX}
                </Text>
              </View>

              {erroEnvio ? <Text accessibilityRole="alert" style={styles.erro}>{erroEnvio}</Text> : null}

              <Pressable
                accessibilityRole="button"
                accessibilityState={{ busy: enviando, disabled: enviando }}
                disabled={enviando}
                onPress={enviar}
                style={({ pressed }) => [
                  styles.botaoEnviar,
                  pressed ? styles.botaoEnviarPressionado : null,
                  enviando ? styles.desabilitado : null,
                ]}
              >
                {enviando ? (
                  <ActivityIndicator color={cores.superficie} />
                ) : (
                  <Ionicons color={cores.superficie} name="flag-outline" size={18} />
                )}
                <Text style={styles.botaoPrimarioTexto}>{enviando ? "Enviando…" : "Enviar contestação"}</Text>
              </Pressable>
            </View>
          </View>
        ) : (
          <View style={styles.aviso}>
            <Ionicons color={cores.textoSecundario} name="information-circle-outline" size={22} />
            <Text style={styles.avisoCorpo}>
              {pedido.contestacao_ativa
                ? "Este pedido já tem uma contestação em andamento. Acompanhe a situação abaixo."
                : pedido.status === "PAGO"
                  ? "O prazo para contestar este pedido pelo app terminou ou o valor já foi repassado ao vendedor. Se precisar de ajuda, fale com o suporte da Obra Circular."
                  : "Somente pedidos pagos podem ser contestados."}
            </Text>
          </View>
        )}

        {erroEnvio && !pedido.pode_contestar ? (
          <Text accessibilityRole="alert" style={styles.erro}>{erroEnvio}</Text>
        ) : null}

        <Text accessibilityRole="header" style={styles.secao}>Histórico</Text>
        {contestacoes.length ? (
          contestacoes.map((contestacao) => <ItemContestacao contestacao={contestacao} key={contestacao.id} />)
        ) : (
          <Text style={styles.texto}>Nenhuma contestação aberta para este pedido.</Text>
        )}
      </ScrollView>
    </KeyboardAvoidingView>
  );
}

function ItemContestacao({ contestacao }: { contestacao: Contestacao }) {
  const status = descreverStatusContestacao(contestacao.status);
  const tom = coresStatusPedido[status.tom];
  const abertaEm = formatarPrazo(contestacao.criado_em);
  const resolvidaEm = formatarPrazo(contestacao.resolvida_em);

  return (
    <View style={styles.cartao}>
      <View style={styles.linhaTopo}>
        <Text style={styles.itemTitulo}>{rotuloMotivoContestacao(contestacao.motivo)}</Text>
        <View style={[styles.etiqueta, { backgroundColor: tom.fundo }]}>
          <Ionicons color={tom.texto} name={tom.icone} size={14} />
          <Text style={[styles.etiquetaTexto, { color: tom.texto }]}>{status.rotulo}</Text>
        </View>
      </View>
      <Text style={styles.detalhe}>
        Protocolo {protocolo(contestacao.id)}
        {abertaEm ? ` · aberta em ${abertaEm}` : ""}
      </Text>
      <Text selectable style={styles.descricao}>{contestacao.descricao}</Text>
      <Text style={styles.detalhe}>{status.descricao}</Text>
      {contestacao.resolucao ? (
        <View style={styles.resolucao}>
          <Text style={styles.rotuloPequeno}>Resposta da equipe{resolvidaEm ? ` em ${resolvidaEm}` : ""}</Text>
          <Text style={styles.texto}>{contestacao.resolucao}</Text>
        </View>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  flex: { flex: 1 },
  centro: { flex: 1, alignItems: "center", justifyContent: "center", gap: 12, padding: 32 },
  avisoTexto: { color: cores.textoSecundario, fontSize: 14, lineHeight: 20, textAlign: "center" },
  conteudo: { padding: 18, gap: 14, width: "100%", maxWidth: 560, alignSelf: "center" },
  cartao: {
    gap: 6,
    padding: 16,
    borderWidth: 1,
    borderColor: cores.borda,
    borderRadius: raios.grande,
    backgroundColor: cores.superficie,
  },
  titulo: { color: cores.texto, fontSize: 17, fontWeight: "700" },
  valor: { color: cores.texto, fontSize: 22, fontWeight: "800" },
  detalhe: { color: cores.textoSecundario, fontSize: 12.5, lineHeight: 18, fontWeight: "600" },
  secao: { color: cores.texto, fontSize: 17, fontWeight: "800" },
  texto: { color: cores.textoSecundario, fontSize: 14, lineHeight: 21 },
  formulario: { marginTop: 12 },
  rotulo: { marginBottom: 8, color: cores.texto, fontSize: 16, fontWeight: "700" },
  campo: {
    minHeight: 130,
    padding: 14,
    borderWidth: 1,
    borderColor: cores.borda,
    borderRadius: raios.medio,
    backgroundColor: cores.superficieSuave,
    color: cores.texto,
    fontSize: 15,
    lineHeight: 21,
  },
  campoErro: { borderColor: cores.erro, backgroundColor: cores.erroFundo },
  linhaCampo: { flexDirection: "row", justifyContent: "space-between", gap: 8, marginTop: 6, marginBottom: 14 },
  contador: { color: cores.textoSuave, fontSize: 12, fontVariant: ["tabular-nums"] },
  erro: { flex: 1, color: cores.erro, fontSize: 13, lineHeight: 19 },
  aviso: {
    flexDirection: "row",
    alignItems: "flex-start",
    gap: 10,
    padding: 14,
    borderRadius: raios.grande,
    backgroundColor: "#EEF3FA",
  },
  avisoSucesso: { backgroundColor: cores.sucessoFundo },
  avisoCorpo: { flex: 1, color: "#25415F", fontSize: 14, lineHeight: 20 },
  botaoPrimario: { paddingHorizontal: 20, paddingVertical: 12, borderRadius: raios.medio, backgroundColor: cores.acao },
  botaoPrimarioTexto: { color: cores.superficie, fontSize: 14, fontWeight: "800" },
  botaoEnviar: {
    minHeight: 52,
    marginTop: 4,
    borderRadius: raios.grande,
    backgroundColor: cores.acao,
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 9,
  },
  botaoEnviarPressionado: { backgroundColor: cores.acaoPressionada },
  desabilitado: { opacity: 0.6 },
  linhaTopo: { flexDirection: "row", alignItems: "center", justifyContent: "space-between", gap: 10 },
  itemTitulo: { flex: 1, color: cores.texto, fontSize: 15, fontWeight: "700" },
  etiqueta: {
    flexDirection: "row",
    alignItems: "center",
    gap: 5,
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderRadius: raios.pill,
  },
  etiquetaTexto: { fontSize: 12, fontWeight: "800" },
  descricao: { color: cores.texto, fontSize: 14, lineHeight: 21, marginVertical: 4 },
  resolucao: { marginTop: 6, padding: 12, borderRadius: raios.medio, backgroundColor: cores.superficieSuave, gap: 4 },
  rotuloPequeno: { color: cores.texto, fontSize: 13, fontWeight: "700" },
});
