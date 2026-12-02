import assert from "node:assert/strict";
import test from "node:test";

import {
  contestacaoAtiva,
  DESCRICAO_CONTESTACAO_MAX,
  descreverStatusContestacao,
  MOTIVOS_CONTESTACAO,
  obterAtalhoContestacao,
  rotuloMotivoContestacao,
  validarContestacao,
} from "./contestacao.ts";

test("exige motivo conhecido e descrição dentro do limite do backend", () => {
  assert.deepEqual(validarContestacao("PRODUTO_DANIFICADO", "  Telhas quebradas.  "), {});
  assert.ok(validarContestacao("", "Telhas quebradas.").motivo);
  assert.ok(validarContestacao("ARREPENDIMENTO", "Telhas quebradas.").motivo);
  assert.match(validarContestacao("OUTRO", "   ").descricao, /Descreva/);
  assert.deepEqual(validarContestacao("OUTRO", ` ${"a".repeat(DESCRICAO_CONTESTACAO_MAX)} `), {});
  assert.match(validarContestacao("OUTRO", "a".repeat(DESCRICAO_CONTESTACAO_MAX + 1)).descricao, /no máximo 5000/);
});

test("oferece os mesmos motivos da versão web", () => {
  assert.deepEqual(
    MOTIVOS_CONTESTACAO.map((opcao) => opcao.valor),
    ["PEDIDO_NAO_RECEBIDO", "PRODUTO_DANIFICADO", "QUANTIDADE_INCORRETA", "PRODUTO_DIFERENTE", "ENTREGA_PARCIAL", "OUTRO"],
  );
  assert.equal(rotuloMotivoContestacao("ENTREGA_PARCIAL"), "Entrega parcial");
  assert.equal(rotuloMotivoContestacao("DESCONHECIDO"), "Motivo não informado");
});

test("considera ativas as contestações que ainda bloqueiam o repasse", () => {
  for (const status of ["ABERTA", "EM_ANALISE", "AGUARDANDO_VENDEDOR", "ACEITA"]) {
    assert.equal(contestacaoAtiva(status), true, status);
  }
  for (const status of ["RECUSADA", "CANCELADA", "RESOLVIDA"]) {
    assert.equal(contestacaoAtiva(status), false, status);
  }
  assert.equal(descreverStatusContestacao("RECUSADA").tom, "erro");
  assert.equal(descreverStatusContestacao("XYZ").rotulo, "Status desconhecido");
});

test("mostra o atalho certo no detalhe do pedido", () => {
  const prazo = "2026-12-09T12:00:00Z";
  assert.equal(
    obterAtalhoContestacao({ status: "PAGO", pode_contestar: true, prazo_contestacao_em: prazo }).rotulo,
    "Abrir contestação",
  );
  assert.match(obterAtalhoContestacao({ status: "PAGO", pode_contestar: true, prazo_contestacao_em: prazo }).dica, /até/);
  assert.equal(
    obterAtalhoContestacao({ status: "PAGO", contestacao_ativa: true, pode_contestar: false }).rotulo,
    "Acompanhar contestação",
  );
  // Fora do prazo ou já repassado: só o histórico.
  assert.equal(obterAtalhoContestacao({ status: "PAGO", pode_contestar: false }).rotulo, "Ver contestações");
  assert.equal(obterAtalhoContestacao({ status: "REEMBOLSADO" }).rotulo, "Ver contestações");
  for (const status of ["AGUARDANDO_PAGAMENTO", "CANCELADO", "EXPIRADO"]) {
    assert.equal(obterAtalhoContestacao({ status }), null, status);
  }
});
