import assert from "node:assert/strict";
import test from "node:test";

import {
  descreverSituacaoEntrega,
  formatarPin,
  normalizarPin,
  pinCompleto,
  situacaoEntrega,
} from "./entrega.ts";

test("normaliza o PIN digitado ou colado", () => {
  assert.equal(normalizarPin("123 456"), "123456");
  assert.equal(normalizarPin("12a-34"), "1234");
  assert.equal(normalizarPin("12345678"), "123456");
  assert.equal(normalizarPin(""), "");
});

test("aceita apenas PIN com 6 dígitos", () => {
  assert.equal(pinCompleto("123456"), true);
  assert.equal(pinCompleto("12345"), false);
  assert.equal(pinCompleto("1234567"), false);
  assert.equal(pinCompleto("12345a"), false);
});

test("formata o PIN em dois blocos", () => {
  assert.equal(formatarPin("123456"), "123 456");
  assert.equal(formatarPin("012"), "012");
});

test("descreve a situação da entrega", () => {
  assert.equal(situacaoEntrega({ entregue_em: "2026-12-02T10:00:00Z", tentativas_restantes: 0 }), "entregue");
  assert.equal(situacaoEntrega({ entregue_em: null, tentativas_restantes: 0 }), "bloqueada");
  assert.equal(situacaoEntrega({ entregue_em: null, tentativas_restantes: 3 }), "pendente");
  assert.equal(descreverSituacaoEntrega("pendente").rotulo, "Aguardando entrega");
  assert.match(descreverSituacaoEntrega("bloqueada").descricao, /suporte/);
});
