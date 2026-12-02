import assert from "node:assert/strict";
import test from "node:test";

import {
  aguardaAnalise,
  aguardaReembolso,
  obterEtiquetaContestacao,
  RESOLUCAO_MAX,
  somarReembolsosPendentes,
  validarResolucao,
} from "./contestacoes.ts";

test("só contestações sem decisão podem ser analisadas", () => {
  for (const status of ["ABERTA", "EM_ANALISE", "AGUARDANDO_VENDEDOR"]) {
    assert.equal(aguardaAnalise(status), true, status);
  }
  for (const status of ["ACEITA", "RECUSADA", "RESOLVIDA", "CANCELADA"]) {
    assert.equal(aguardaAnalise(status), false, status);
  }
  assert.equal(aguardaReembolso("ACEITA"), true);
  assert.equal(aguardaReembolso("RESOLVIDA"), false);
});

test("exige justificativa dentro do limite do backend", () => {
  assert.match(validarResolucao("  ok  "), /pelo menos 3/);
  assert.equal(validarResolucao("  Fotos confirmam o dano.  "), null);
  assert.equal(validarResolucao("a".repeat(RESOLUCAO_MAX)), null);
  assert.match(validarResolucao("a".repeat(RESOLUCAO_MAX + 1)), /no máximo 2000/);
});

test("escolhe a etiqueta conforme a etapa da contestação", () => {
  assert.deepEqual(obterEtiquetaContestacao("ABERTA"), { rotulo: "Aguardando análise", tom: "alerta" });
  assert.deepEqual(obterEtiquetaContestacao("ACEITA"), { rotulo: "Aceita · reembolsar", tom: "alerta" });
  assert.deepEqual(obterEtiquetaContestacao("RESOLVIDA"), { rotulo: "Reembolsada", tom: "sucesso" });
  assert.deepEqual(obterEtiquetaContestacao("RECUSADA"), { rotulo: "Recusada", tom: "erro" });
  assert.equal(obterEtiquetaContestacao("XYZ").rotulo, "Status desconhecido");
});

test("soma só os reembolsos ainda não feitos, sem erro de arredondamento", () => {
  const itens = [
    { status: "ACEITA", valor_total: "0.10" },
    { status: "ACEITA", valor_total: "0.20" },
    { status: "RESOLVIDA", valor_total: "300.00" },
  ];
  assert.equal(somarReembolsosPendentes(itens), 0.3);
  assert.equal(somarReembolsosPendentes([]), 0);
});
