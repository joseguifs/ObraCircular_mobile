import assert from "node:assert/strict";
import test from "node:test";

import { adicionarFotos, MAX_FOTOS_ANUNCIO, resolverUrlImagem } from "./fotos.ts";

function foto(nome, extras = {}) {
  return { uri: `file:///${nome}`, nome, tipo: "image/jpeg", tamanho: 1024, ...extras };
}

test("resolve as fotos enviadas pelo endereço da API e mantém links antigos", () => {
  assert.equal(
    resolverUrlImagem("/uploads/anuncios/1/a.jpg", "http://192.168.1.7:8000/"),
    "http://192.168.1.7:8000/uploads/anuncios/1/a.jpg",
  );
  assert.equal(resolverUrlImagem("https://example.com/piso.jpg", "http://api"), "https://example.com/piso.jpg");
  assert.equal(resolverUrlImagem(null, "http://api"), null);
  assert.equal(resolverUrlImagem("", "http://api"), null);
});

test("adiciona fotos válidas mantendo a ordem (a primeira é a capa)", () => {
  const { fotos, aviso } = adicionarFotos([foto("capa.jpg")], [foto("b.png", { tipo: "image/png" }), foto("c.webp", { tipo: "image/webp" })]);
  assert.deepEqual(fotos.map((item) => item.nome), ["capa.jpg", "b.png", "c.webp"]);
  assert.equal(aviso, null);
});

test("descarta tipos e tamanhos não aceitos com aviso", () => {
  const { fotos, aviso } = adicionarFotos([], [
    foto("ok.jpg"),
    foto("foto.heic", { tipo: "image/heic" }),
    foto("grande.jpg", { tamanho: 6 * 1024 * 1024 }),
    foto("sem-tamanho.jpg", { tamanho: undefined }),
  ]);
  assert.deepEqual(fotos.map((item) => item.nome), ["ok.jpg", "sem-tamanho.jpg"]);
  assert.match(aviso, /foto\.heic/);
  assert.match(aviso, /grande\.jpg/);
});

test("respeita o limite de fotos por anúncio", () => {
  const atuais = Array.from({ length: MAX_FOTOS_ANUNCIO - 1 }, (_, i) => foto(`${i}.jpg`));
  const { fotos, aviso } = adicionarFotos(atuais, [foto("x.jpg"), foto("y.jpg")]);
  assert.equal(fotos.length, MAX_FOTOS_ANUNCIO);
  assert.equal(fotos.at(-1).nome, "x.jpg");
  assert.match(aviso, /até 5 fotos/);
});
