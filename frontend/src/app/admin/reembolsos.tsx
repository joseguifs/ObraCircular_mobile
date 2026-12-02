import { Ionicons } from "@expo/vector-icons";
import { useState } from "react";
import { FlatList, RefreshControl, StyleSheet, Text, TextInput, View } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";

import {
  BotaoAcao,
  Carregando,
  CartaoAdmin,
  EstadoTela,
  estilosAdmin,
  FiltroOpcoes,
  MensagemErro,
} from "@/components/admin/ComponentesAdmin";
import { EtiquetaStatus } from "@/components/EtiquetaStatus";
import { confirmar } from "@/features/admin/confirmar";
import {
  aguardaReembolso,
  obterEtiquetaContestacao,
  somarReembolsosPendentes,
  StatusReembolso,
} from "@/features/admin/contestacoes";
import { formatarValor } from "@/features/admin/repasses";
import { useAoMudarFiltros, useCarregamentoAdmin } from "@/features/admin/useCarregamentoAdmin";
import { rotuloMotivoContestacao } from "@/features/pagamentos/contestacao";
import { formatarData, formatarTelefone } from "@/features/usuarios/perfil";
import { ContestacaoAdmin, listarReembolsosAdmin, registrarReembolso } from "@/services/admin";
import { cores, raios } from "@/theme/tokens";

const filtrosStatus: { valor: StatusReembolso | null; rotulo: string }[] = [
  { valor: "PENDENTE", rotulo: "A reembolsar" },
  { valor: "FEITO", rotulo: "Reembolsados" },
  { valor: null, rotulo: "Todos" },
];

export default function ReembolsosAdminScreen() {
  const [filtro, setFiltro] = useState<StatusReembolso | null>("PENDENTE");
  const [observacoes, setObservacoes] = useState<Record<string, string>>({});
  const [processando, setProcessando] = useState<string | null>(null);
  const [mensagem, setMensagem] = useState<string | null>(null);

  const { estado, atualizando, atualizar, recarregar, tentarNovamente, definirDados, tratarErro } =
    useCarregamentoAdmin(() => listarReembolsosAdmin({ status: filtro }));
  useAoMudarFiltros(recarregar, [filtro], 0);

  async function marcarComoReembolsado(contestacao: ContestacaoAdmin) {
    const confirmado = await confirmar(
      "Marcar como reembolsado?",
      `Confirme que você já devolveu ${formatarValor(contestacao.valor_total)} a ${contestacao.comprador_nome}` +
        (contestacao.pagamento_externo_id
          ? ` (estorno do pagamento nº ${contestacao.pagamento_externo_id} no Mercado Pago).`
          : "."),
      "Marcar como reembolsado",
    );
    if (!confirmado) return;

    setProcessando(contestacao.id);
    setMensagem(null);
    try {
      const observacao = observacoes[contestacao.id]?.trim() || null;
      const atualizada = await registrarReembolso(contestacao.id, observacao);
      definirDados((itens) =>
        itens.flatMap((item) => {
          if (item.id !== contestacao.id) return [item];
          // Na fila "A reembolsar" o item sai da lista depois de registrado.
          return filtro === "PENDENTE" ? [] : [atualizada];
        }),
      );
      setObservacoes(({ [contestacao.id]: _, ...restantes }) => restantes);
    } catch (erro) {
      setMensagem(tratarErro(erro, "Não foi possível registrar o reembolso."));
      recarregar();
    } finally {
      setProcessando(null);
    }
  }

  const cabecalho = (
    <View style={estilosAdmin.cabecalhoLista}>
      <Text style={estilosAdmin.subtitulo}>
        Contestações aceitas. Devolva o valor ao comprador pelo painel do Mercado Pago (estorno do pagamento) e depois
        registre o reembolso aqui.
      </Text>
      <FiltroOpcoes onChange={setFiltro} opcoes={filtrosStatus} selecionado={filtro} />
      <MensagemErro mensagem={mensagem} />
      {estado.situacao === "pronto" ? (
        <Text style={estilosAdmin.contagem}>
          {estado.dados.length} {estado.dados.length === 1 ? "pedido" : "pedidos"}
          {filtro !== "FEITO" ? ` · ${formatarValor(somarReembolsosPendentes(estado.dados))} a reembolsar` : ""}
        </Text>
      ) : null}
    </View>
  );

  return (
    <SafeAreaView edges={["right", "bottom", "left"]} style={estilosAdmin.safeArea}>
      <FlatList
        contentContainerStyle={estilosAdmin.lista}
        data={estado.situacao === "pronto" ? estado.dados : []}
        keyboardShouldPersistTaps="handled"
        keyExtractor={(contestacao) => contestacao.id}
        ListEmptyComponent={
          estado.situacao === "carregando" ? (
            <Carregando />
          ) : estado.situacao === "falha" ? (
            <EstadoTela
              acao={{ rotulo: "Tentar novamente", onPress: tentarNovamente }}
              erro
              icone="cloud-offline-outline"
              texto={estado.mensagem}
              titulo="Não foi possível carregar os reembolsos"
            />
          ) : (
            <EstadoTela
              icone="return-down-back-outline"
              texto={filtro === "PENDENTE" ? "Nenhum reembolso pendente." : undefined}
              titulo="Nenhum reembolso encontrado"
            />
          )
        }
        ListHeaderComponent={cabecalho}
        refreshControl={<RefreshControl onRefresh={atualizar} refreshing={atualizando} />}
        renderItem={({ item: contestacao }) => {
          const etiqueta = obterEtiquetaContestacao(contestacao.status);
          const telefone = formatarTelefone(contestacao.comprador_telefone);
          const ocupado = processando === contestacao.id;
          return (
            <CartaoAdmin>
              <View style={estilosAdmin.linhaTopo}>
                <Text numberOfLines={2} style={estilosAdmin.titulo}>
                  {contestacao.titulo}
                </Text>
                <EtiquetaStatus rotulo={etiqueta.rotulo} tom={etiqueta.tom} />
              </View>
              <Text style={styles.valor}>{formatarValor(contestacao.valor_total)}</Text>

              <View style={styles.comprador}>
                <Text style={styles.compradorNome}>{contestacao.comprador_nome}</Text>
                <Text style={estilosAdmin.detalhe}>
                  {contestacao.comprador_email}
                  {telefone ? ` · ${telefone}` : ""}
                </Text>
                <View style={styles.pagamento}>
                  <Ionicons color={cores.acao} name="receipt-outline" size={16} />
                  <Text selectable style={styles.pagamentoTexto}>
                    {contestacao.pagamento_externo_id
                      ? `Mercado Pago nº ${contestacao.pagamento_externo_id}`
                      : "Pagamento sem identificador no Mercado Pago"}
                  </Text>
                </View>
              </View>

              <Text style={estilosAdmin.detalhe}>
                {rotuloMotivoContestacao(contestacao.motivo)} · aceita em{" "}
                {contestacao.resolvida_em ? (formatarData(contestacao.resolvida_em) ?? "-") : "-"}
              </Text>
              {contestacao.resolucao ? (
                <Text style={estilosAdmin.detalhe}>Decisão: {contestacao.resolucao}</Text>
              ) : null}
              {contestacao.reembolsado_em ? (
                <Text style={estilosAdmin.detalhe}>
                  Reembolsado em {formatarData(contestacao.reembolsado_em) ?? "-"}
                  {contestacao.reembolso_observacao ? ` · ${contestacao.reembolso_observacao}` : ""}
                </Text>
              ) : null}

              {aguardaReembolso(contestacao.status) ? (
                <>
                  <TextInput
                    accessibilityLabel="Comprovante do estorno (opcional)"
                    editable={!ocupado}
                    maxLength={255}
                    onChangeText={(valor) => setObservacoes((atuais) => ({ ...atuais, [contestacao.id]: valor }))}
                    placeholder="Comprovante do estorno (opcional)"
                    placeholderTextColor={cores.textoSuave}
                    style={styles.observacao}
                    value={observacoes[contestacao.id] ?? ""}
                  />
                  <View style={estilosAdmin.acoes}>
                    <BotaoAcao
                      desabilitado={ocupado}
                      icone="checkmark-circle-outline"
                      onPress={() => marcarComoReembolsado(contestacao)}
                      principal
                      rotulo="Marcar como reembolsado"
                    />
                  </View>
                </>
              ) : null}
            </CartaoAdmin>
          );
        }}
      />
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  valor: { color: cores.texto, fontSize: 24, fontWeight: "800", letterSpacing: -0.5 },
  comprador: { gap: 4, padding: 12, borderRadius: raios.medio, backgroundColor: cores.superficieSuave },
  compradorNome: { color: cores.texto, fontSize: 15, fontWeight: "700" },
  pagamento: { flexDirection: "row", alignItems: "center", gap: 6, marginTop: 2 },
  pagamentoTexto: { flex: 1, color: cores.acao, fontSize: 14, fontWeight: "700" },
  observacao: {
    minHeight: 44,
    paddingHorizontal: 14,
    borderWidth: 1,
    borderColor: cores.borda,
    borderRadius: raios.medio,
    color: cores.texto,
    fontSize: 14,
    backgroundColor: cores.superficie,
  },
});
