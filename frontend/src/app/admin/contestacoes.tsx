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
  aguardaAnalise,
  FiltroContestacaoAdmin,
  obterEtiquetaContestacao,
  RESOLUCAO_MAX,
  validarResolucao,
} from "@/features/admin/contestacoes";
import { formatarValor } from "@/features/admin/repasses";
import { useAoMudarFiltros, useCarregamentoAdmin } from "@/features/admin/useCarregamentoAdmin";
import { rotuloMotivoContestacao } from "@/features/pagamentos/contestacao";
import { formatarData } from "@/features/usuarios/perfil";
import { ContestacaoAdmin, decidirContestacao, listarContestacoesAdmin } from "@/services/admin";
import { cores, raios } from "@/theme/tokens";

const filtrosStatus: { valor: FiltroContestacaoAdmin | null; rotulo: string }[] = [
  { valor: "AGUARDANDO_ANALISE", rotulo: "Aguardando análise" },
  { valor: "ACEITA", rotulo: "A reembolsar" },
  { valor: "RESOLVIDA", rotulo: "Reembolsadas" },
  { valor: "RECUSADA", rotulo: "Recusadas" },
  { valor: null, rotulo: "Todas" },
];

export default function ContestacoesAdminScreen() {
  // A fila do que ainda precisa de decisão é a visão mais usada.
  const [filtro, setFiltro] = useState<FiltroContestacaoAdmin | null>("AGUARDANDO_ANALISE");
  const [resolucoes, setResolucoes] = useState<Record<string, string>>({});
  const [erros, setErros] = useState<Record<string, string>>({});
  const [processando, setProcessando] = useState<string | null>(null);
  const [mensagem, setMensagem] = useState<string | null>(null);
  const [aviso, setAviso] = useState<string | null>(null);

  const { estado, atualizando, atualizar, recarregar, tentarNovamente, definirDados, tratarErro } =
    useCarregamentoAdmin(() => listarContestacoesAdmin({ status: filtro }));
  useAoMudarFiltros(recarregar, [filtro], 0);

  async function decidir(contestacao: ContestacaoAdmin, status: "ACEITA" | "RECUSADA") {
    const texto = resolucoes[contestacao.id] ?? "";
    const erro = validarResolucao(texto);
    setErros((atuais) => ({ ...atuais, [contestacao.id]: erro ?? "" }));
    if (erro) return;

    const valor = formatarValor(contestacao.valor_total);
    const confirmado = await confirmar(
      status === "ACEITA" ? "Aceitar a contestação?" : "Recusar a contestação?",
      status === "ACEITA"
        ? `${contestacao.comprador_nome} deverá receber ${valor} de volta. O pedido entra na fila de reembolsos e o repasse ao vendedor continua bloqueado.`
        : `O repasse de ${valor} a ${contestacao.vendedor_nome} será liberado. A justificativa aparece para o comprador.`,
      status === "ACEITA" ? "Aceitar" : "Recusar",
    );
    if (!confirmado) return;

    setProcessando(contestacao.id);
    setMensagem(null);
    setAviso(null);
    try {
      const atualizada = await decidirContestacao(contestacao.id, status, texto.trim());
      definirDados((contestacoes) =>
        contestacoes.flatMap((item) => {
          if (item.id !== contestacao.id) return [item];
          // Na fila "Aguardando análise" o item sai da lista depois da decisão.
          return filtro === "AGUARDANDO_ANALISE" ? [] : [atualizada];
        }),
      );
      setResolucoes(({ [contestacao.id]: _, ...restantes }) => restantes);
      setAviso(
        atualizada.status === "ACEITA"
          ? "Contestação aceita. Faça o reembolso e registre-o em Reembolsos."
          : atualizada.status === "RESOLVIDA"
            ? "Contestação aceita. O pedido já constava como reembolsado."
            : "Contestação recusada. O repasse ao vendedor foi liberado.",
      );
    } catch (erro) {
      setMensagem(tratarErro(erro, "Não foi possível registrar a decisão."));
      // A contestação pode ter sido analisada por outro admin enquanto isso.
      recarregar();
    } finally {
      setProcessando(null);
    }
  }

  const cabecalho = (
    <View style={estilosAdmin.cabecalhoLista}>
      <Text style={estilosAdmin.subtitulo}>
        Analise o problema relatado pelo comprador. Aceitar leva o pedido para a fila de reembolsos; recusar libera o
        repasse ao vendedor.
      </Text>
      <FiltroOpcoes onChange={setFiltro} opcoes={filtrosStatus} selecionado={filtro} />
      <MensagemErro mensagem={mensagem} />
      {aviso ? (
        <Text accessibilityLiveRegion="polite" style={styles.aviso}>
          {aviso}
        </Text>
      ) : null}
      {estado.situacao === "pronto" ? (
        <Text style={estilosAdmin.contagem}>
          {estado.dados.length} {estado.dados.length === 1 ? "contestação" : "contestações"}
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
              titulo="Não foi possível carregar as contestações"
            />
          ) : (
            <EstadoTela
              icone="flag-outline"
              texto={filtro === "AGUARDANDO_ANALISE" ? "Nenhuma contestação espera análise." : undefined}
              titulo="Nenhuma contestação encontrada"
            />
          )
        }
        ListHeaderComponent={cabecalho}
        refreshControl={<RefreshControl onRefresh={atualizar} refreshing={atualizando} />}
        renderItem={({ item: contestacao }) => {
          const etiqueta = obterEtiquetaContestacao(contestacao.status);
          const pendente = aguardaAnalise(contestacao.status);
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

              <View style={styles.relato}>
                <Text style={styles.motivo}>{rotuloMotivoContestacao(contestacao.motivo)}</Text>
                <Text selectable style={styles.descricao}>
                  {contestacao.descricao}
                </Text>
                <Text style={estilosAdmin.detalhe}>
                  Aberta em {formatarData(contestacao.criado_em) ?? "-"} por {contestacao.comprador_nome}
                </Text>
              </View>

              <Text style={estilosAdmin.detalhe}>
                Comprador: {contestacao.comprador_nome} · {contestacao.comprador_email}
              </Text>
              <Text style={estilosAdmin.detalhe}>Vendedor: {contestacao.vendedor_nome}</Text>
              <Text style={estilosAdmin.detalhe}>
                Pago em {contestacao.pedido_pago_em ? (formatarData(contestacao.pedido_pago_em) ?? "-") : "-"} ·{" "}
                {contestacao.pedido_entregue_em
                  ? `entregue em ${formatarData(contestacao.pedido_entregue_em) ?? "-"}`
                  : "entrega não confirmada"}
              </Text>

              {contestacao.resolucao ? (
                <View style={styles.decisao}>
                  <Text style={styles.decisaoTitulo}>
                    Decisão{contestacao.resolvida_em ? ` em ${formatarData(contestacao.resolvida_em) ?? "-"}` : ""}
                  </Text>
                  <Text style={styles.descricao}>{contestacao.resolucao}</Text>
                </View>
              ) : null}

              {pendente ? (
                <>
                  <TextInput
                    accessibilityHint="A justificativa aparece para o comprador."
                    accessibilityLabel="Justificativa da decisão"
                    editable={!ocupado}
                    maxLength={RESOLUCAO_MAX}
                    multiline
                    onChangeText={(valor) => {
                      setResolucoes((atuais) => ({ ...atuais, [contestacao.id]: valor }));
                      if (erros[contestacao.id]) setErros((atuais) => ({ ...atuais, [contestacao.id]: "" }));
                    }}
                    placeholder="Justificativa para o comprador"
                    placeholderTextColor={cores.textoSuave}
                    style={[styles.justificativa, erros[contestacao.id] ? styles.justificativaErro : null]}
                    textAlignVertical="top"
                    value={resolucoes[contestacao.id] ?? ""}
                  />
                  {erros[contestacao.id] ? <Text style={styles.erro}>{erros[contestacao.id]}</Text> : null}
                  <View style={estilosAdmin.acoes}>
                    <BotaoAcao
                      desabilitado={ocupado}
                      icone="checkmark-circle-outline"
                      onPress={() => decidir(contestacao, "ACEITA")}
                      principal
                      rotulo="Aceitar e reembolsar"
                    />
                    <BotaoAcao
                      desabilitado={ocupado}
                      icone="close-circle-outline"
                      onPress={() => decidir(contestacao, "RECUSADA")}
                      perigo
                      rotulo="Recusar"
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
  valor: { color: cores.texto, fontSize: 22, fontWeight: "800", letterSpacing: -0.5 },
  relato: { gap: 4, padding: 12, borderRadius: raios.medio, backgroundColor: cores.superficieSuave },
  motivo: { color: cores.texto, fontSize: 15, fontWeight: "700" },
  descricao: { color: cores.texto, fontSize: 14, lineHeight: 20 },
  decisao: { gap: 4, padding: 12, borderRadius: raios.medio, borderWidth: 1, borderColor: cores.borda },
  decisaoTitulo: { color: cores.textoSecundario, fontSize: 13, fontWeight: "700" },
  justificativa: {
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
  justificativaErro: { borderColor: cores.erro, backgroundColor: cores.erroFundo },
  erro: { color: cores.erro, fontSize: 12.5 },
  aviso: {
    padding: 12,
    borderRadius: raios.medio,
    backgroundColor: cores.sucessoFundo,
    color: cores.sucesso,
    fontSize: 14,
    fontWeight: "600",
  },
});
