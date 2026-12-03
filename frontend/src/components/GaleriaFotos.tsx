import { Image } from "expo-image";
import { ReactNode, useState } from "react";
import { NativeScrollEvent, NativeSyntheticEvent, ScrollView, StyleSheet, Text, View } from "react-native";

// Formato recomendado para as fotos dos anúncios na versão web (1200 × 900 px).
const PROPORCAO = 3 / 4;
const ALTURA_MAXIMA = 520;

type GaleriaFotosProps = {
  fotos: string[];
  titulo: string;
  /** Conteúdo sobreposto à foto (ex.: categoria e status). */
  children?: ReactNode;
};

/**
 * Fotos do anúncio lado a lado, passando com o dedo; mostra a posição atual.
 * A foto aparece inteira (sem cortes) num quadro 4:3; o espaço que sobra em fotos
 * verticais ou muito largas é preenchido pela própria foto desfocada.
 */
export function GaleriaFotos({ fotos, titulo, children }: GaleriaFotosProps) {
  const [largura, setLargura] = useState(0);
  const [atual, setAtual] = useState(0);
  const altura = largura ? Math.min(Math.round(largura * PROPORCAO), ALTURA_MAXIMA) : 0;

  function aoRolar(evento: NativeSyntheticEvent<NativeScrollEvent>) {
    if (!largura) return;
    setAtual(Math.round(evento.nativeEvent.contentOffset.x / largura));
  }

  return (
    <View
      onLayout={(evento) => setLargura(evento.nativeEvent.layout.width)}
      style={[styles.container, largura ? { height: altura } : styles.semMedida]}
    >
      {largura ? (
        <ScrollView
          horizontal
          onMomentumScrollEnd={aoRolar}
          onScroll={aoRolar}
          pagingEnabled
          scrollEventThrottle={64}
          showsHorizontalScrollIndicator={false}
        >
          {fotos.map((url, indice) => (
            <View key={url} style={{ width: largura, height: altura }}>
              <Image
                accessibilityElementsHidden
                blurRadius={28}
                contentFit="cover"
                importantForAccessibility="no-hide-descendants"
                source={{ uri: url }}
                style={StyleSheet.absoluteFill}
              />
              <View style={styles.veu} />
              <Image
                accessibilityLabel={`Foto ${indice + 1} de ${fotos.length} de ${titulo}`}
                contentFit="contain"
                source={{ uri: url }}
                style={StyleSheet.absoluteFill}
                transition={150}
              />
            </View>
          ))}
        </ScrollView>
      ) : null}

      <View pointerEvents="box-none" style={styles.sobreposicao}>
        {fotos.length > 1 ? (
          <View accessibilityElementsHidden importantForAccessibility="no-hide-descendants" style={styles.contador}>
            <Text style={styles.contadorTexto}>
              {atual + 1}/{fotos.length}
            </Text>
          </View>
        ) : null}
        <View pointerEvents="box-none" style={styles.rodape}>
          {children}
        </View>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { overflow: "hidden", backgroundColor: "#0C1E36" },
  // Antes de medir a largura, reserva o espaço do quadro 4:3 para não pular o layout.
  semMedida: { aspectRatio: 4 / 3, maxHeight: ALTURA_MAXIMA },
  veu: { ...StyleSheet.absoluteFillObject, backgroundColor: "rgba(12,30,54,0.35)" },
  sobreposicao: { ...StyleSheet.absoluteFillObject, padding: 16, justifyContent: "space-between" },
  contador: {
    alignSelf: "flex-end",
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderRadius: 999,
    backgroundColor: "rgba(12,30,54,0.72)",
  },
  contadorTexto: { color: "#FFFFFF", fontSize: 12, fontWeight: "800" },
  rodape: { marginTop: "auto", flexDirection: "row", alignItems: "flex-end", justifyContent: "space-between" },
});
