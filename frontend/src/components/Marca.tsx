import { Image } from "expo-image";
import { StyleSheet, Text, View } from "react-native";

import { cores } from "@/theme/tokens";

const simbolo = require("../../assets/images/marca-simbolo.png");

export function Marca() {
  return (
    <View accessibilityLabel="ObraCircular" accessible style={styles.container}>
      <View style={styles.simbolo}>
        <Image contentFit="contain" source={simbolo} style={styles.imagem} />
      </View>
      <Text style={styles.nome}>ObraCircular</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flexDirection: "row", alignItems: "center", gap: 11 },
  simbolo: {
    width: 43,
    height: 43,
    borderRadius: 12,
    alignItems: "center",
    justifyContent: "center",
    backgroundColor: "#0C1E36",
  },
  imagem: { width: 33, height: 33 },
  nome: { color: cores.texto, fontSize: 20, fontWeight: "700", letterSpacing: -0.3 },
});
