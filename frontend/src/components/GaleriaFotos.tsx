import { Image } from "expo-image";
import { ReactNode, useState } from "react";
import { NativeScrollEvent, NativeSyntheticEvent, ScrollView, StyleSheet, Text, View } from "react-native";

type GaleriaFotosProps = {
  fotos: string[];
  altura: number;
  titulo: string;
  /** Conteúdo sobreposto à foto (ex.: categoria e status). */
  children?: ReactNode;
};

/** Fotos do anúncio lado a lado, passando com o dedo; mostra a posição atual. */
export function GaleriaFotos({ fotos, altura, titulo, children }: GaleriaFotosProps) {
  const [largura, setLargura] = useState(0);
  const [atual, setAtual] = useState(0);

  function aoRolar(evento: NativeSyntheticEvent<NativeScrollEvent>) {
    if (!largura) return;
    setAtual(Math.round(evento.nativeEvent.contentOffset.x / largura));
  }

  return (
    <View onLayout={(evento) => setLargura(evento.nativeEvent.layout.width)} style={[styles.container, { height: altura }]}>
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
            <Image
              accessibilityLabel={`Foto ${indice + 1} de ${fotos.length} de ${titulo}`}
              contentFit="cover"
              key={url}
              source={{ uri: url }}
              style={{ width: largura, height: altura }}
              transition={150}
            />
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
