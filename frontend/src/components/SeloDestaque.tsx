import { Ionicons } from "@expo/vector-icons";
import { StyleSheet, Text, View, type StyleProp, type ViewStyle } from "react-native";

import { raios } from "@/theme/tokens";

export const COR_DESTAQUE = "#F2B705";
export const COR_DESTAQUE_TEXTO = "#3D2E00";

/** Selo "Em destaque" dos anúncios pagos, com a cor de sinalização usada na web. */
export function SeloDestaque({ style, compacto = false }: { style?: StyleProp<ViewStyle>; compacto?: boolean }) {
  return (
    <View accessibilityLabel="Anúncio em destaque" style={[styles.selo, compacto ? styles.compacto : null, style]}>
      <Ionicons color={COR_DESTAQUE_TEXTO} name="star" size={compacto ? 10 : 12} />
      <Text style={[styles.texto, compacto ? styles.textoCompacto : null]}>Em destaque</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  selo: {
    alignSelf: "flex-start",
    flexDirection: "row",
    alignItems: "center",
    gap: 4,
    paddingHorizontal: 9,
    paddingVertical: 4,
    borderRadius: raios.pill,
    backgroundColor: COR_DESTAQUE,
  },
  compacto: { paddingHorizontal: 7, paddingVertical: 3 },
  texto: { color: COR_DESTAQUE_TEXTO, fontSize: 11, fontWeight: "800", letterSpacing: 0.3 },
  textoCompacto: { fontSize: 9.5 },
});
