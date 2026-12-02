"""Gera os ícones do ObraCircular a partir do símbolo "anel de aduelas".

O símbolo é um anel de 12 blocos de alvenaria (como as pedras de um arco
fechado em círculo). A pedra de fecho, no topo, fica em verde: é a peça
reaproveitada que volta para a obra.

Uso (a partir da pasta frontend):
    python scripts/gerar_icones.py
"""

import math
from pathlib import Path

from PIL import Image, ImageDraw

NOITE = (12, 30, 54, 255)  # #0C1E36, mesmo fundo do cabeçalho do app
CONCRETO = (220, 230, 242, 255)  # #DCE6F2
VERDE = (63, 181, 122, 255)  # #3FB57A
BRANCO = (255, 255, 255, 255)

BLOCOS_POR_FIADA = 9
# Raios das duas fiadas, em fração do raio externo.
FIADA_EXTERNA = (0.76, 1.0)
FIADA_INTERNA = (0.50, 0.76)
JUNTA = 0.055  # espessura da argamassa, em fração do raio externo
SALIENCIA_FECHO = 0.08  # quanto a pedra de fecho avança para fora
SUPERAMOSTRAGEM = 4

PASTA = Path(__file__).resolve().parent.parent / "assets" / "images"


def _arco(cx, cy, raio, inicio, fim, meia_junta, passos=24):
    # A junta tem largura constante: o recuo angular depende do raio.
    recuo = math.degrees(meia_junta / raio)
    inicio, fim = inicio + recuo, fim - recuo
    pontos = []
    for i in range(passos + 1):
        angulo = math.radians(inicio + (fim - inicio) * i / passos)
        pontos.append((cx + raio * math.cos(angulo), cy + raio * math.sin(angulo)))
    return pontos


def _bloco(desenho, cx, cy, interno, externo, inicio, fim, meia_junta, cor):
    pontos = _arco(cx, cy, externo, inicio, fim, meia_junta)
    pontos += list(reversed(_arco(cx, cy, interno, inicio, fim, meia_junta)))
    desenho.polygon(pontos, fill=cor)


def desenhar_anel(desenho, cx, cy, raio, cor_bloco, cor_fecho, blocos=BLOCOS_POR_FIADA, junta=JUNTA):
    passo = 360 / blocos
    meia_junta = raio * junta / 2
    # Fiada externa: a pedra de fecho fica centralizada no topo.
    for i in range(blocos):
        centro = -90 + i * passo
        fecho = i == 0
        externo = raio * (FIADA_EXTERNA[1] + (SALIENCIA_FECHO if fecho else 0))
        interno = raio * FIADA_EXTERNA[0] + meia_junta
        _bloco(desenho, cx, cy, interno, externo, centro - passo / 2, centro + passo / 2,
               meia_junta, cor_fecho if fecho else cor_bloco)
    # Fiada interna desencontrada meio bloco, como numa parede de tijolos.
    for i in range(blocos):
        centro = -90 + passo / 2 + i * passo
        _bloco(desenho, cx, cy, raio * FIADA_INTERNA[0], raio * FIADA_INTERNA[1] - meia_junta,
               centro - passo / 2, centro + passo / 2, meia_junta, cor_bloco)


def gerar(nome, tamanho, raio_relativo, fundo=None, cor_bloco=CONCRETO, cor_fecho=VERDE, raio_canto=0.0,
          simplificado=False):
    """simplificado: menos blocos e juntas mais grossas, para tamanhos pequenos."""
    lado = tamanho * SUPERAMOSTRAGEM
    imagem = Image.new("RGBA", (lado, lado), (0, 0, 0, 0))
    desenho = ImageDraw.Draw(imagem)
    if fundo is not None:
        if raio_canto:
            desenho.rounded_rectangle((0, 0, lado - 1, lado - 1), radius=lado * raio_canto, fill=fundo)
        else:
            desenho.rectangle((0, 0, lado, lado), fill=fundo)
    # Desloca o centro um pouco para baixo para compensar a saliência do fecho.
    raio = lado * raio_relativo
    if raio:
        cy = lado / 2 + raio * SALIENCIA_FECHO / 2
        extras = {"blocos": 6, "junta": 0.11} if simplificado else {}
        desenhar_anel(desenho, lado / 2, cy, raio, cor_bloco, cor_fecho, **extras)
    imagem = imagem.resize((tamanho, tamanho), Image.LANCZOS)
    if fundo is not None and not raio_canto:
        imagem = imagem.convert("RGB")
    imagem.save(PASTA / nome, optimize=True)
    print(f"{nome}: {tamanho}x{tamanho}")


def main():
    # iOS e ícone geral: quadrado cheio (o sistema arredonda os cantos).
    gerar("icon.png", 1024, 0.33, fundo=NOITE)
    # Android adaptativo: o símbolo precisa caber no círculo seguro (66/108).
    gerar("android-icon-background.png", 512, 0.0, fundo=NOITE)
    gerar("android-icon-foreground.png", 512, 0.27)
    gerar("android-icon-monochrome.png", 432, 0.27, cor_bloco=BRANCO, cor_fecho=BRANCO)
    # Splash: só o símbolo, sobre o fundo definido no app.json.
    gerar("splash-icon.png", 1024, 0.42)
    gerar("favicon.png", 48, 0.38, fundo=NOITE, raio_canto=0.22, simplificado=True)
    # Símbolo usado dentro do app (Marca e cabeçalho), sempre sobre fundo escuro.
    gerar("marca-simbolo.png", 192, 0.44, simplificado=True)


if __name__ == "__main__":
    main()
