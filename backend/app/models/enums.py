from enum import StrEnum


class StatusUsuario(StrEnum):
    ATIVO = "ATIVO"
    INATIVO = "INATIVO"
    BLOQUEADO = "BLOQUEADO"


class StatusCategoria(StrEnum):
    ATIVA = "ATIVA"
    INATIVA = "INATIVA"


class StatusAnuncio(StrEnum):
    ATIVO = "ATIVO"
    ESGOTADO = "ESGOTADO"
    ENCERRADO = "ENCERRADO"


class UnidadeMaterial(StrEnum):
    UNIDADE = "UNIDADE"
    M2 = "M2"
    M3 = "M3"
    METRO = "METRO"
    KG = "KG"
    LITRO = "LITRO"
    CAIXA = "CAIXA"
    SACO = "SACO"
    LOTE = "LOTE"


class EstadoConservacao(StrEnum):
    NAO_INFORMADO = "NAO_INFORMADO"
    NOVO = "NOVO"
    USADO = "USADO"


class ModalidadeEntrega(StrEnum):
    A_COMBINAR = "A_COMBINAR"
    RETIRADA = "RETIRADA"
    ENTREGA = "ENTREGA"
    RETIRADA_ENTREGA = "RETIRADA_ENTREGA"


class PapelUsuario(StrEnum):
    USUARIO = "USUARIO"
    ADMIN = "ADMIN"


class StatusPedido(StrEnum):
    AGUARDANDO_PAGAMENTO = "AGUARDANDO_PAGAMENTO"
    PAGO = "PAGO"
    CANCELADO = "CANCELADO"
    EXPIRADO = "EXPIRADO"
    REEMBOLSADO = "REEMBOLSADO"


class StatusPagamento(StrEnum):
    CRIADO = "CRIADO"
    PENDENTE = "PENDENTE"
    EM_PROCESSAMENTO = "EM_PROCESSAMENTO"
    APROVADO = "APROVADO"
    RECUSADO = "RECUSADO"
    CANCELADO = "CANCELADO"
    REEMBOLSADO = "REEMBOLSADO"


class StatusDestaque(StrEnum):
    AGUARDANDO_PAGAMENTO = "AGUARDANDO_PAGAMENTO"
    ATIVO = "ATIVO"
    CANCELADO = "CANCELADO"
    REEMBOLSADO = "REEMBOLSADO"


class MetodoPagamento(StrEnum):
    PIX = "PIX"
    CARTAO_CREDITO = "CARTAO_CREDITO"
    CARTAO_DEBITO = "CARTAO_DEBITO"
    BOLETO = "BOLETO"
    SALDO_MERCADO_PAGO = "SALDO_MERCADO_PAGO"
    OUTRO = "OUTRO"


class TipoChavePix(StrEnum):
    EMAIL = "EMAIL"
    CPF = "CPF"


class StatusRepasse(StrEnum):
    PENDENTE = "PENDENTE"
    PAGO = "PAGO"


class MotivoContestacao(StrEnum):
    PEDIDO_NAO_RECEBIDO = "PEDIDO_NAO_RECEBIDO"
    PRODUTO_DANIFICADO = "PRODUTO_DANIFICADO"
    QUANTIDADE_INCORRETA = "QUANTIDADE_INCORRETA"
    PRODUTO_DIFERENTE = "PRODUTO_DIFERENTE"
    ENTREGA_PARCIAL = "ENTREGA_PARCIAL"
    OUTRO = "OUTRO"


class StatusContestacao(StrEnum):
    ABERTA = "ABERTA"
    EM_ANALISE = "EM_ANALISE"
    AGUARDANDO_VENDEDOR = "AGUARDANDO_VENDEDOR"
    ACEITA = "ACEITA"
    RECUSADA = "RECUSADA"
    CANCELADA = "CANCELADA"
    RESOLVIDA = "RESOLVIDA"


# Ainda sem decisão do admin.
STATUS_CONTESTACAO_AGUARDANDO_ANALISE = (
    StatusContestacao.ABERTA,
    StatusContestacao.EM_ANALISE,
    StatusContestacao.AGUARDANDO_VENDEDOR,
)


class FiltroContestacaoAdmin(StrEnum):
    AGUARDANDO_ANALISE = "AGUARDANDO_ANALISE"
    ACEITA = "ACEITA"
    RECUSADA = "RECUSADA"
    RESOLVIDA = "RESOLVIDA"
    CANCELADA = "CANCELADA"


class StatusReembolso(StrEnum):
    PENDENTE = "PENDENTE"
    FEITO = "FEITO"


# Enquanto uma contestação está ativa, o repasse do pedido fica bloqueado.
# ACEITA continua ativa até o reembolso ao comprador ser confirmado.
STATUS_CONTESTACAO_ATIVA = (
    StatusContestacao.ABERTA,
    StatusContestacao.EM_ANALISE,
    StatusContestacao.AGUARDANDO_VENDEDOR,
    StatusContestacao.ACEITA,
)
