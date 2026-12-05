import { Ionicons } from "@expo/vector-icons";
import * as Clipboard from "expo-clipboard";
import { Image } from "expo-image";
import { useEffect, useRef, useState } from "react";
import { Linking, Pressable, StyleSheet, Text, View } from "react-native";

import { formatarTempoRestante, uriImagemQrCode } from "@/features/pagamentos/pagamento";
import { formatarPreco } from "@/features/usuarios/perfil";
import type { CobrancaPix } from "@/services/pedidos";
import { cores, raios } from "@/theme/tokens";

type PainelPixProps = {
  pix: CobrancaPix;
  valor: string;
  aoVencer: () => void;
  /** Texto abaixo do título; o padrão explica como pagar no app do banco. */
  instrucao?: string;
};

/** QR code, contagem regressiva e "copia e cola" de uma cobrança Pix (pedidos e destaques). */
export function PainelPix({ pix, valor, aoVencer, instrucao }: PainelPixProps) {
  const [agora, setAgora] = useState(() => Date.now());
  const [copiado, setCopiado] = useState(false);
  const [erroCopia, setErroCopia] = useState<string | null>(null);
  const vencidoRef = useRef(false);
  const restante = formatarTempoRestante(pix.expira_em, agora);
  const imagem = uriImagemQrCode(pix.qr_code_base64);

  useEffect(() => {
    const relogio = setInterval(() => setAgora(Date.now()), 1000);
    return () => clearInterval(relogio);
  }, []);

  useEffect(() => {
    // Ao vencer, consulta o backend uma vez para mostrar a reserva expirada.
    if (restante === null && !vencidoRef.current) {
      vencidoRef.current = true;
      aoVencer();
    }
  }, [restante, aoVencer]);

  useEffect(() => {
    if (!copiado) return;
    const tempo = setTimeout(() => setCopiado(false), 3000);
    return () => clearTimeout(tempo);
  }, [copiado]);

  async function copiar() {
    try {
      await Clipboard.setStringAsync(pix.qr_code);
      setErroCopia(null);
      setCopiado(true);
    } catch {
      setErroCopia("Não foi possível copiar. Selecione o código abaixo e copie manualmente.");
    }
  }

  return (
    <View style={styles.pix}>
      <Text accessibilityRole="header" style={styles.pixTitulo}>Pague {formatarPreco(valor)} com Pix</Text>
      <Text style={styles.pixTexto}>
        {instrucao ?? "Escaneie o QR code ou copie o código e cole na área Pix do app do seu banco."}
      </Text>

      {imagem ? (
        <Image
          accessibilityLabel="QR code do Pix"
          contentFit="contain"
          source={{ uri: imagem }}
          style={styles.qrCode}
        />
      ) : null}

      <View style={[styles.tempo, restante === null ? styles.tempoVencido : null]}>
        <Ionicons color={restante ? "#8A5A00" : cores.erro} name="hourglass-outline" size={16} />
        <Text style={[styles.tempoTexto, restante === null ? styles.tempoTextoVencido : null]}>
          {restante ? `Expira em ${restante}` : "Pix expirado"}
        </Text>
      </View>

      <Pressable
        accessibilityHint="Copia o código Pix copia e cola para a área de transferência."
        accessibilityRole="button"
        disabled={restante === null}
        onPress={copiar}
        style={({ pressed }) => [
          styles.botaoPix,
          pressed ? styles.botaoPixPressionado : null,
          restante === null ? styles.desabilitado : null,
        ]}
      >
        <Ionicons color={cores.superficie} name={copiado ? "checkmark" : "copy-outline"} size={20} />
        <Text style={styles.botaoPrimarioTexto}>{copiado ? "Código copiado!" : "Copiar código Pix"}</Text>
      </Pressable>
      {erroCopia ? <Text accessibilityRole="alert" style={styles.erro}>{erroCopia}</Text> : null}

      <Text numberOfLines={3} selectable style={styles.codigo}>{pix.qr_code}</Text>

      {pix.ticket_url ? (
        <Pressable accessibilityRole="link" onPress={() => Linking.openURL(pix.ticket_url as string)} style={styles.link}>
          <Text style={styles.linkTexto}>Abrir Pix no Mercado Pago</Text>
        </Pressable>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  pix: {
    alignItems: "stretch",
    gap: 12,
    padding: 16,
    borderWidth: 1,
    borderColor: cores.borda,
    borderRadius: raios.grande,
    backgroundColor: cores.superficie,
  },
  pixTitulo: { color: cores.texto, fontSize: 17, fontWeight: "800", textAlign: "center" },
  pixTexto: { color: cores.textoSecundario, fontSize: 13.5, lineHeight: 20, textAlign: "center" },
  qrCode: { width: 220, height: 220, alignSelf: "center" },
  tempo: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 6,
    alignSelf: "center",
    paddingHorizontal: 12,
    paddingVertical: 6,
    borderRadius: raios.pill,
    backgroundColor: "#FFF7E6",
  },
  tempoVencido: { backgroundColor: cores.erroFundo },
  tempoTexto: { color: "#8A5A00", fontSize: 13, fontWeight: "800", fontVariant: ["tabular-nums"] },
  tempoTextoVencido: { color: cores.erro },
  codigo: {
    padding: 10,
    borderRadius: raios.pequeno,
    backgroundColor: cores.superficieSuave,
    borderWidth: 1,
    borderColor: cores.borda,
    color: cores.textoSecundario,
    fontSize: 12,
    lineHeight: 17,
  },
  botaoPix: {
    minHeight: 52,
    borderRadius: raios.grande,
    backgroundColor: cores.destaque,
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 9,
  },
  botaoPixPressionado: { backgroundColor: cores.sucesso },
  desabilitado: { opacity: 0.5 },
  erro: { color: cores.erro, fontSize: 13, lineHeight: 19 },
  botaoPrimarioTexto: { color: cores.superficie, fontSize: 14, fontWeight: "800" },
  link: { alignItems: "center", padding: 8 },
  linkTexto: { color: cores.acao, fontSize: 14, fontWeight: "700" },
});
