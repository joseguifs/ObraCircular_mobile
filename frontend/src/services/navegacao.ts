import type { Router } from "expo-router";

/**
 * Volta à tela inicial do usuário logado.
 *
 * Depois do login a home vira a base da pilha (com nome e id nos parâmetros), então
 * basta desempilhar até ela. Sem pilha (ex.: página recarregada na web), não há como
 * saber quem está logado e o app volta ao login.
 */
export function voltarAoInicio(router: Router) {
  if (router.canDismiss()) {
    router.dismissAll();
    return;
  }
  router.replace("/login");
}
