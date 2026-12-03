import assert from "node:assert/strict";
import test from "node:test";

import {
  ABAS_PERGUNTAS,
  aguardaSuaResposta,
  descreverSituacaoPergunta,
  descreverVazio,
  temMaisPerguntas,
} from "./minhas.ts";

test("só pergunta recebida e sem resposta espera o usuário", () => {
  assert.equal(aguardaSuaResposta("RECEBIDAS", { resposta: null }), true);
  assert.equal(aguardaSuaResposta("RECEBIDAS", { resposta: "Sim" }), false);
  assert.equal(aguardaSuaResposta("FEITAS", { resposta: null }), false);
});

test("descreve a situação conforme quem precisa agir", () => {
  assert.equal(descreverSituacaoPergunta("RECEBIDAS", { resposta: null }), "Aguardando sua resposta");
  assert.equal(descreverSituacaoPergunta("FEITAS", { resposta: null }), "Aguardando o vendedor");
  assert.equal(descreverSituacaoPergunta("FEITAS", { resposta: "Sim" }), "Respondida");
});

test("indica quando ainda há páginas para carregar", () => {
  assert.equal(temMaisPerguntas(20, 45), true);
  assert.equal(temMaisPerguntas(45, 45), false);
  assert.equal(temMaisPerguntas(0, 0), false);
});

test("tem abas e textos vazios para os dois recortes", () => {
  assert.deepEqual(ABAS_PERGUNTAS.map((aba) => aba.valor), ["RECEBIDAS", "FEITAS"]);
  assert.match(descreverVazio("RECEBIDAS").titulo, /recebida/);
  assert.match(descreverVazio("FEITAS").titulo, /feita/);
});
