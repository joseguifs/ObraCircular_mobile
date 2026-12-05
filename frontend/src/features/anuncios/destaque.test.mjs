import assert from "node:assert/strict";
import test from "node:test";

import {
  MAXIMO_VITRINE,
  compraEmAndamento,
  descreverCompraDestaque,
  descreverInicioDestaque,
  estaEmDestaque,
  podeDestacar,
  rotuloAcaoDestaque,
  separarVitrine,
} from "./destaque.ts";

const agora = Date.parse("2026-12-05T12:00:00Z");
const futuro = "2026-12-10T12:00:00Z";
const passado = "2026-12-01T12:00:00Z";

test("considera em destaque apenas anúncios com data futura", () => {
  assert.equal(estaEmDestaque({ id: "a", destaque_ate: futuro }, agora), true);
  assert.equal(estaEmDestaque({ id: "a", destaque_ate: passado }, agora), false);
  assert.equal(estaEmDestaque({ id: "a", destaque_ate: null }, agora), false);
  assert.equal(estaEmDestaque({ id: "a", destaque_ate: "data inválida" }, agora), false);
});

test("separa a vitrine sem repetir anúncios na lista", () => {
  const anuncios = [
    { id: "pago", destaque_ate: futuro },
    { id: "comum", destaque_ate: null },
    { id: "vencido", destaque_ate: passado },
  ];
  const { vitrine, demais } = separarVitrine(anuncios, false, agora);
  assert.deepEqual(vitrine.map((a) => a.id), ["pago"]);
  assert.deepEqual(demais.map((a) => a.id), ["comum", "vencido"]);
});

test("não monta vitrine enquanto o usuário filtra", () => {
  const anuncios = [{ id: "pago", destaque_ate: futuro }];
  const { vitrine, demais } = separarVitrine(anuncios, true, agora);
  assert.deepEqual(vitrine, []);
  assert.deepEqual(demais.map((a) => a.id), ["pago"]);
});

test("limita a vitrine e deixa os excedentes na lista", () => {
  const anuncios = Array.from({ length: MAXIMO_VITRINE + 2 }, (_, i) => ({ id: `p${i}`, destaque_ate: futuro }));
  const { vitrine, demais } = separarVitrine(anuncios, false, agora);
  assert.equal(vitrine.length, MAXIMO_VITRINE);
  assert.equal(demais.length, 2);
});

test("só anúncios ativos podem ser destacados", () => {
  assert.equal(podeDestacar({ status: "ATIVO" }), true);
  assert.equal(podeDestacar({ status: "ESGOTADO" }), false);
  assert.equal(podeDestacar({ status: "ENCERRADO" }), false);
});

test("oferece estender quando o anúncio já está em destaque", () => {
  assert.equal(rotuloAcaoDestaque({ id: "a", destaque_ate: futuro }, agora), "Estender destaque");
  assert.equal(rotuloAcaoDestaque({ id: "a", destaque_ate: null }, agora), "Destacar anúncio");
});

test("descreve os estados da compra", () => {
  const base = { status_pagamento: "PENDENTE", expira_em: null, anuncio_destaque_ate: null };
  assert.equal(descreverCompraDestaque({ ...base, status: "AGUARDANDO_PAGAMENTO" }).tom, "pendente");
  assert.match(descreverCompraDestaque({ ...base, status: "AGUARDANDO_PAGAMENTO", simulado: true }).descricao, /demonstração/);
  assert.equal(descreverCompraDestaque({ ...base, status: "AGUARDANDO_PAGAMENTO", status_pagamento: "RECUSADO" }).rotulo, "Pagamento recusado");
  assert.equal(descreverCompraDestaque({ ...base, status: "CANCELADO" }).tom, "erro");
  assert.equal(descreverCompraDestaque({ ...base, status: "REEMBOLSADO" }).rotulo, "Destaque estornado");
  const ativo = descreverCompraDestaque({ ...base, status: "ATIVO", status_pagamento: "APROVADO", anuncio_destaque_ate: futuro });
  assert.equal(ativo.tom, "sucesso");
  assert.match(ativo.descricao, /^Seu anúncio aparece em destaque até /);
});

test("explica se o destaque começa agora ou soma dias", () => {
  assert.match(descreverInicioDestaque(futuro, agora), /somados ao destaque atual/);
  assert.match(descreverInicioDestaque(passado, agora), /Começa assim que/);
  assert.match(descreverInicioDestaque(null, agora), /Começa assim que/);
});

test("a compra está em andamento só enquanto aguarda o Pix", () => {
  assert.equal(compraEmAndamento({ status: "AGUARDANDO_PAGAMENTO" }), true);
  assert.equal(compraEmAndamento({ status: "ATIVO" }), false);
});
