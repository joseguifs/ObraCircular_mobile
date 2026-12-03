import { Ionicons } from "@expo/vector-icons";
import { Image } from "expo-image";
import * as ImagePicker from "expo-image-picker";
import { useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";

import { adicionarFotos, FotoSelecionada, MAX_FOTOS_ANUNCIO } from "@/features/anuncios/fotos";
import { cores, raios } from "@/theme/tokens";

type SeletorFotosProps = {
  fotos: FotoSelecionada[];
  onChange: (fotos: FotoSelecionada[]) => void;
  disabled?: boolean;
};

export function SeletorFotos({ fotos, onChange, disabled = false }: SeletorFotosProps) {
  const [aviso, setAviso] = useState<string | null>(null);
  const [abrindo, setAbrindo] = useState(false);
  const vagas = MAX_FOTOS_ANUNCIO - fotos.length;

  async function escolher() {
    if (vagas <= 0) return;
    setAviso(null);
    setAbrindo(true);
    try {
      const resultado = await ImagePicker.launchImageLibraryAsync({
        mediaTypes: ["images"],
        allowsMultipleSelection: true,
        selectionLimit: vagas,
        orderedSelection: true,
        // Recomprime em JPEG: fotos menores e sem o formato HEIC do iPhone.
        quality: 0.8,
        preferredAssetRepresentationMode: ImagePicker.UIImagePickerPreferredAssetRepresentationMode.Compatible,
      });
      if (resultado.canceled) return;

      const novas = resultado.assets.map((asset, indice) => ({
        uri: asset.uri,
        nome: asset.fileName ?? `foto-${Date.now()}-${indice}.jpg`,
        tipo: asset.mimeType ?? "image/jpeg",
        tamanho: asset.fileSize ?? undefined,
      }));
      const { fotos: atualizadas, aviso: novoAviso } = adicionarFotos(fotos, novas);
      onChange(atualizadas);
      setAviso(novoAviso);
    } catch {
      setAviso("Não foi possível abrir a galeria. Verifique a permissão de fotos e tente novamente.");
    } finally {
      setAbrindo(false);
    }
  }

  function remover(indice: number) {
    setAviso(null);
    onChange(fotos.filter((_, posicao) => posicao !== indice));
  }

  return (
    <View style={styles.grupo}>
      <Text style={styles.label}>
        Fotos do material <Text style={styles.opcional}>(opcional)</Text>
      </Text>
      <Text style={styles.dica}>
        Até {MAX_FOTOS_ANUNCIO} fotos JPG, PNG ou WebP. A primeira é a capa do anúncio.
      </Text>

      <View style={styles.grade}>
        {fotos.map((foto, indice) => (
          <View key={foto.uri} style={styles.celula}>
            <Image accessibilityLabel={`Foto ${indice + 1} do anúncio`} contentFit="cover" source={{ uri: foto.uri }} style={styles.imagem} />
            {indice === 0 ? (
              <View style={styles.capa}>
                <Text style={styles.capaTexto}>Capa</Text>
              </View>
            ) : null}
            <Pressable
              accessibilityLabel={`Remover foto ${indice + 1}`}
              accessibilityRole="button"
              disabled={disabled}
              hitSlop={6}
              onPress={() => remover(indice)}
              style={({ pressed }) => [styles.remover, pressed ? styles.pressionado : null]}
            >
              <Ionicons color="#FFFFFF" name="close" size={16} />
            </Pressable>
          </View>
        ))}

        {vagas > 0 ? (
          <Pressable
            accessibilityHint={`Você pode adicionar mais ${vagas} ${vagas === 1 ? "foto" : "fotos"}.`}
            accessibilityLabel="Adicionar fotos da galeria"
            accessibilityRole="button"
            disabled={disabled || abrindo}
            onPress={escolher}
            style={({ pressed }) => [styles.celula, styles.adicionar, pressed ? styles.pressionado : null]}
          >
            <Ionicons color={cores.acao} name="images-outline" size={24} />
            <Text style={styles.adicionarTexto}>{abrindo ? "Abrindo..." : "Adicionar fotos"}</Text>
          </Pressable>
        ) : null}
      </View>

      {aviso ? (
        <Text accessibilityLiveRegion="polite" style={styles.aviso}>
          {aviso}
        </Text>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  grupo: { marginBottom: 20 },
  label: { marginBottom: 4, color: cores.texto, fontSize: 16, lineHeight: 20, fontWeight: "700" },
  opcional: { color: cores.textoSuave, fontWeight: "400" },
  dica: { marginBottom: 12, color: cores.textoSecundario, fontSize: 13, lineHeight: 18 },
  grade: { flexDirection: "row", flexWrap: "wrap", gap: 10 },
  celula: {
    width: "31%",
    aspectRatio: 1,
    borderRadius: raios.medio,
    overflow: "hidden",
    backgroundColor: cores.superficieSuave,
  },
  imagem: { width: "100%", height: "100%" },
  capa: {
    position: "absolute",
    left: 6,
    bottom: 6,
    paddingHorizontal: 8,
    paddingVertical: 3,
    borderRadius: raios.pill,
    backgroundColor: "rgba(12,30,54,0.82)",
  },
  capaTexto: { color: "#FFFFFF", fontSize: 11, fontWeight: "800" },
  remover: {
    position: "absolute",
    top: 6,
    right: 6,
    width: 28,
    height: 28,
    borderRadius: 14,
    alignItems: "center",
    justifyContent: "center",
    backgroundColor: "rgba(12,30,54,0.72)",
  },
  adicionar: {
    borderWidth: 1.5,
    borderStyle: "dashed",
    borderColor: cores.acao,
    alignItems: "center",
    justifyContent: "center",
    gap: 6,
    padding: 8,
    backgroundColor: "#EDF6FF",
  },
  adicionarTexto: { color: cores.acao, fontSize: 13, fontWeight: "700", textAlign: "center" },
  pressionado: { opacity: 0.7 },
  aviso: { marginTop: 8, color: cores.erro, fontSize: 12, lineHeight: 16 },
});
