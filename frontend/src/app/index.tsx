import { Redirect } from "expo-router";

// O app abre no login; o cadastro fica em /cadastro (como na versão web).
export default function Inicio() {
  return <Redirect href="/login" />;
}
