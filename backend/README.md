# Backend do ObraCircular Mobile

API em FastAPI + PostgreSQL usada pelo app mobile. As regras de negócio seguem a [versão web do ObraCircular](https://github.com/joseguifs/obraCircular). Para a visão geral do projeto, veja o [README principal](../README.md).

## Executando

### Requisitos

- Python 3.11 ou superior;
- PostgreSQL em execução;
- banco de dados `obra_circular` criado.

### Configuração

No PowerShell, a partir da raiz do repositório:

```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Revise o `DATABASE_URL` do arquivo `backend/.env` com o usuário e a senha do seu PostgreSQL. Em seguida, aplique as migrations e inicie a API:

```powershell
python -m alembic upgrade head
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Use `python -m uvicorn` com o venv ativado. O comando `uvicorn` sozinho pode chamar o Python global, que não tem as dependências do projeto. Nesse caso a API para com a mensagem "O driver do banco (psycopg) não está instalado neste Python". Para resolver, ative o venv (`.\venv\Scripts\Activate.ps1`) ou instale as dependências no Python que você usa (`python -m pip install -r requirements.txt`). `--host 0.0.0.0` deixa a API acessível pelo celular na mesma rede.

A documentação interativa estará disponível em `http://127.0.0.1:8000/docs` e o endpoint de saúde em `http://127.0.0.1:8000/health`.

### Atualização de cidade e materiais (novembro de 2026)

Execute `python -m alembic upgrade head` antes de iniciar esta versão da API.
A migration `20261110_0005` une as ramificações de administração e perguntas sem
reescrever migrations já aplicadas. A `20261110_0006` adiciona os dados de materiais,
mantendo uma única ponta no Alembic. A atualização funciona a partir de qualquer
uma das ramificações anteriores e preserva os anúncios existentes.

As respostas de anúncios incluem `cidade` e `estado` do endereço vinculado, sem
incluir o endereço completo. O app usa esses dados para selecionar cidade/UF.
Cadastro e edição de anúncios aceitam:

| Campo | Valores |
| --- | --- |
| `quantidade` | Decimal não negativo, até 12 dígitos inteiros e 3 casas decimais. Na resposta, é uma string decimal, assim como `preco`. |
| `unidade` | `UNIDADE`, `M2`, `M3`, `METRO`, `KG`, `LITRO`, `CAIXA`, `SACO`, `LOTE`. |
| `estado_conservacao` | `NOVO`, `USADO`, `NAO_INFORMADO`. |
| `dimensoes` | Texto opcional de até 200 caracteres; `null` remove o valor na edição. |
| `modalidade_entrega` | `RETIRADA`, `ENTREGA`, `RETIRADA_ENTREGA`, `A_COMBINAR`. |

Para compatibilidade com os dados anteriores, campos omitidos no cadastro usam
`UNIDADE`, `NAO_INFORMADO`, `null` e `A_COMBINAR`, respectivamente. O app exige
conservação e modalidade explícitas em novos anúncios. O preço é o total da
quantidade anunciada.

### Estrutura das rotas

As rotas ficam em `backend/app/routes`. Os módulos de `usuarios`, `categorias`, `enderecos` e `anuncios` já estão preparados para receber os endpoints sob o prefixo `/api/v1`.

### Usuários

| Método | Rota | Comportamento |
| --- | --- | --- |
| POST | `/api/v1/usuarios` | Cadastra um usuário (201). |
| GET | `/api/v1/usuarios` | Lista usuários não excluídos (200). |
| GET | `/api/v1/usuarios/{usuario_id}` | Consulta um usuário pelo UUID (200). |
| PATCH | `/api/v1/usuarios/{usuario_id}` | Edita somente os campos enviados (200). |
| DELETE | `/api/v1/usuarios/{usuario_id}` | Preenche `deletado_em`, preservando o registro (204, sem corpo). |

A edição aceita `nome`, `email`, `senha`, `telefone` e `status` (`ATIVO`, `INATIVO` ou `BLOQUEADO`). As validações são as mesmas do cadastro. Envie `telefone: null` para remover o telefone; os demais campos não aceitam `null`. Campos omitidos são preservados, e a senha é armazenada como hash.

Consulta, edição e exclusão retornam 404 para UUIDs inexistentes ou usuários já excluídos. UUIDs e dados inválidos retornam 422. E-mails duplicados retornam 409, inclusive quando pertencem a usuários excluídos, conforme a restrição de unicidade do banco.

### Autenticação

| Método | Rota | Comportamento |
| --- | --- | --- |
| POST | `/api/v1/auth/login` | Autentica por e-mail e senha e retorna o usuário (200). |

Credenciais inválidas ou usuário excluído retornam 401 com uma mensagem genérica, para não indicar qual campo está errado. Contas com status diferente de `ATIVO` retornam 403.

### Administração

O painel administrativo usa o papel do usuário (`usuarios.papel`: `USUARIO` ou `ADMIN`) e sessões próprias na tabela `sessoes_admin`, que guarda apenas o hash SHA-256 do token. Para criar o primeiro administrador, cadastre o usuário normalmente e promova-o pela linha de comando, a partir de `backend`:

```powershell
python -m app.scripts.promover_admin email@exemplo.com
# para remover o papel: python -m app.scripts.promover_admin email@exemplo.com --remover
```

`POST /api/v1/admin/login` devolve um token que deve ser enviado nas demais rotas como `Authorization: Bearer <token>`. A sessão expira após `ADMIN_SESSAO_HORAS` (padrão: 8). Papel e status são conferidos a cada requisição, então rebaixar ou bloquear um admin encerra o acesso na hora.

| Método | Rota | Comportamento |
| --- | --- | --- |
| POST | `/api/v1/admin/login` | Autentica um admin ativo e cria a sessão (200). Usuário comum recebe 403. |
| POST | `/api/v1/admin/logout` | Revoga o token atual (204). |
| GET | `/api/v1/admin/me` | Retorna o admin logado. |
| GET | `/api/v1/admin/resumo` | Totais de usuários, anúncios e categorias por status. |
| GET | `/api/v1/admin/usuarios` | Lista usuários; filtros `busca`, `status`, `papel`, `incluir_excluidos`, `limite`. |
| PATCH | `/api/v1/admin/usuarios/{id}` | Altera `status` e/ou `papel`. |
| DELETE | `/api/v1/admin/usuarios/{id}` | Exclusão lógica (204). |
| POST | `/api/v1/admin/usuarios/{id}/restaurar` | Desfaz a exclusão lógica. |
| GET | `/api/v1/admin/anuncios` | Lista anúncios de todos os vendedores; filtros `busca`, `status`, `categoria_id`, `vendedor_id`, `incluir_excluidos`. |
| PATCH | `/api/v1/admin/anuncios/{id}` | Encerra (`ENCERRADO`) ou reativa (`ATIVO`) o anúncio. |
| DELETE | `/api/v1/admin/anuncios/{id}` | Exclusão lógica (204). |
| POST | `/api/v1/admin/anuncios/{id}/restaurar` | Desfaz a exclusão lógica. |
| GET | `/api/v1/admin/categorias` | Lista todas as categorias, inclusive inativas, com `total_anuncios`. |
| POST | `/api/v1/admin/categorias` | Cria categoria (201; 409 se o nome já existir). |
| PATCH | `/api/v1/admin/categorias/{id}` | Edita `nome`, `descricao` e `status`. |
| DELETE | `/api/v1/admin/categorias/{id}` | Exclui somente categorias sem anúncios; as demais retornam 409 e devem ser inativadas. |

O admin não pode alterar o status, o papel nem excluir a própria conta pelo painel (409). No app, o painel fica em `/admin/login`, e a tela inicial mostra o atalho "Painel administrativo" para usuários com papel `ADMIN`.
### Perguntas e respostas dos anúncios

| Método | Rota | Comportamento |
| --- | --- | --- |
| GET | `/api/v1/anuncios/{anuncio_id}/perguntas?offset=0&limit=20` | Lista as perguntas do anúncio, da mais recente para a mais antiga (200). |
| POST | `/api/v1/anuncios/{anuncio_id}/perguntas` | Envia `autor_id` e `pergunta` e cria a pergunta (201). |
| POST | `/api/v1/anuncios/{anuncio_id}/perguntas/{pergunta_id}/resposta` | Envia `vendedor_id` e `resposta` e registra a resposta do vendedor (200). |

A listagem é pública e retorna `items`, `total`, `offset` e `limit` (`limit` vai de 1 a 50). Quem perguntou aparece apenas pelo `autor_id`.

- A pergunta tem de 3 a 500 caracteres e a resposta de 1 a 1000, sem contar espaços nas pontas (422 fora disso).
- Somente usuários `ATIVO` perguntam ou respondem (403).
- O vendedor não pode perguntar no próprio anúncio (403) e só ele pode responder (403).
- Anúncios `ATIVO` e `ESGOTADO` recebem perguntas. Anúncios `ENCERRADO` retornam 400, e anúncios inexistentes ou excluídos retornam 404.
- Cada pergunta aceita uma única resposta. Uma segunda resposta retorna 409, e uma pergunta de outro anúncio retorna 404.

#### Minhas perguntas

`GET /api/v1/usuarios/{usuario_id}/perguntas?tipo=FEITAS|RECEBIDAS&offset=0&limit=20` lista, como na versão web, as perguntas feitas pelo usuário (`FEITAS`) ou recebidas nos anúncios dele (`RECEBIDAS`), da mais recente para a mais antiga. Cada item traz a pergunta e um resumo do anúncio (`id`, `titulo`, `status`, `imagem_capa_url`). Perguntas de anúncios excluídos ou encerrados ficam de fora. Sem `tipo` ou com `limit` acima de 50 a resposta é 422; usuário inexistente retorna 404.

No app, o caminho é **Perfil → Minhas perguntas**. A aba "Recebidas" mostra o selo "Aguardando sua resposta" e permite responder ali mesmo; "Feitas" mostra a resposta do vendedor. Tocar no título abre o anúncio, e "Carregar mais" busca a próxima página.

A tabela `anuncio_perguntas` é criada pela migration `20261027_0004`. Depois de atualizar o código, rode `python -m alembic upgrade head`.

Execute os testes dos endpoints com o ambiente virtual ativado, a partir de `backend`:

```powershell
python -m unittest discover -s tests -v
```

Os testes usam SQLite em memória e não alteram o banco configurado na aplicação.

### Pagamento com Pix (QR code)

A compra de um anúncio é paga com Pix gerado pela API de pagamentos do Mercado Pago (`/v1/payments`). O comprador escaneia o QR code ou copia o código "copia e cola" e paga no app de qualquer banco, sem sair do ObraCircular. O preço anunciado corresponde ao lote inteiro, então a compra aprovada esgota o anúncio.

Fluxo:

1. `POST /api/v1/pedidos/checkout-pix` cria o pedido, reserva o anúncio e gera a cobrança Pix, que vence junto com a reserva (`MP_CHECKOUT_MINUTES`, mínimo efetivo de 31 minutos). A resposta traz `pix.qr_code` (copia e cola), `pix.qr_code_base64` (imagem) e `pix.expira_em`. Se o mesmo comprador chamar de novo, recebe o mesmo Pix ainda válido.
2. O Mercado Pago avisa o backend em `POST /api/v1/webhooks/mercado-pago` (assinatura `x-signature` validada). O backend consulta o pagamento na API e só então confirma o pedido.
3. O app mostra o QR code com contagem regressiva e acompanha o pedido em `GET /api/v1/pedidos/{id}?comprador_id=...`. Periodicamente, ou no botão "Já paguei, atualizar", chama `POST /api/v1/pedidos/{id}/sincronizar?comprador_id=...`, que consulta o Mercado Pago diretamente. Assim o pagamento é confirmado mesmo sem webhook configurado.

4. A tela "Meus pedidos" (botão no perfil) lista as compras do usuário com `GET /api/v1/pedidos?comprador_id=...`, da mais recente para a mais antiga.

Reservas vencidas são liberadas automaticamente. Um Pix aprovado depois do vencimento confirma a compra se o anúncio continuar livre; caso contrário, o valor é devolvido automaticamente.

#### Chave Pix do vendedor

O comprador paga para a conta Mercado Pago da Obra Circular, que repassa o valor da venda para a chave Pix do vendedor. Cada usuário cadastra uma chave do tipo **e-mail** ou **CPF**:

- O cadastro da conta não pede a chave. Ela só é pedida quando a pessoa tenta anunciar: a tela de novo anúncio mostra o aviso "Cadastrar chave Pix", que abre a edição do perfil, e bloqueia o envio de anúncio com preço até a chave ser cadastrada.
- `PATCH /api/v1/usuarios/{id}` cadastra ou troca a chave: `chave_pix_tipo` (`EMAIL` ou `CPF`) e `chave_pix`, sempre juntos. A chave não pode ser removida. O CPF é validado pelos dígitos verificadores e armazenado só com números; o e-mail, em minúsculas (até 77 caracteres). O `POST /api/v1/usuarios` também aceita os dois campos, mas eles são opcionais.
- As respostas trazem apenas `chave_pix_tipo` e `chave_pix_mascarada` (ex.: `***.982.247-**`, `ma***@gmail.com`). A chave completa nunca é devolvida pela API.
- Contas sem chave usam o app normalmente (inclusive para comprar), mas só publicam anúncio com preço (ou mudam o preço de uma doação para um valor maior que zero) depois de cadastrar a chave (`409`). O checkout também é recusado (`409`) se o vendedor do anúncio não tiver chave. Doações (R$ 0,00) não precisam de chave.

Configuração (`backend/.env`, veja `.env.example`). Os mesmos nomes com prefixo `OBRA_CIRCULAR_` usados no `.env` da versão web também são aceitos:

- `MP_ACCESS_TOKEN`: access token da conta recebedora, que precisa ter chave Pix cadastrada.
- `MP_WEBHOOK_SECRET_TEST` / `MP_WEBHOOK_SECRET_PRODUCTION`: assinaturas secretas dos webhooks configurados no painel do Mercado Pago (evento "Pagamentos").
- `MP_PUBLIC_BASE_URL`: URL pública HTTPS do backend para receber webhooks. Em desenvolvimento, use o ngrok (`ngrok http 8000`). É opcional: sem ela, a confirmação vem pela sincronização do app.
- `MP_TEST_PAYER_EMAIL`: somente com `MP_LIVE_MODE=false`, substitui o e-mail do comprador como pagador (precisa ser diferente do e-mail da conta recebedora). Em produção (`MP_LIVE_MODE=true`) é ignorado e cada comprador usa o próprio e-mail cadastrado no app.
- `MP_LIVE_MODE`: `true` somente em produção.

Depois de configurar, aplique a migration com `alembic upgrade head`.

### PIN de entrega

Quando o Pix é aprovado, o pedido recebe um PIN aleatório de 6 dígitos. O comprador vê o PIN em "Meus pedidos" e o informa ao vendedor somente ao receber o material. O vendedor digita o PIN em "Minhas vendas" (no perfil) para confirmar a entrega.

- `GET /api/v1/pedidos/{id}?comprador_id=` devolve `pin_entrega` enquanto o pedido está pago e a entrega não foi confirmada, e `entregue_em` depois da confirmação.
- `GET /api/v1/vendas?vendedor_id=` lista as vendas pagas do vendedor, com as entregas pendentes primeiro. O PIN nunca é enviado ao vendedor.
- `POST /api/v1/vendas/{pedido_id}/confirmar-entrega` recebe `{"vendedor_id", "pin"}` e registra a entrega. Após 5 PINs incorretos a validação é bloqueada (`423`) e precisa do suporte.

### Repasses aos vendedores (painel admin)

O Pix do comprador cai na conta do Mercado Pago da Obra Circular. O repasse ao vendedor é feito manualmente pelo admin, que transfere o valor líquido para a chave Pix do vendedor e depois registra a transferência no painel.

- O vendedor cadastra a chave Pix (e-mail ou CPF) em "Editar dados" no perfil, conforme a seção [Chave Pix do vendedor](#chave-pix-do-vendedor). O painel mostra ao admin a chave completa e o tipo.
- `GET /api/v1/admin/repasses?status=PENDENTE|PAGO` lista as vendas pagas, das mais antigas para as mais recentes, com vendedor, chave Pix, valor bruto, taxa, valor líquido e o id do pagamento no Mercado Pago para conferência. Pedidos pagos ainda sem repasse aparecem como `PENDENTE`. Pedidos reembolsados, cancelados ou expirados não entram na fila.
- `POST /api/v1/admin/repasses/{pedido_id}/pagar` registra o repasse como feito, com uma `observacao` opcional (ex.: id do comprovante). Exige pedido pago e chave Pix cadastrada, e não permite registrar o mesmo pedido duas vezes.
- A taxa da Obra Circular vem de `MARKETPLACE_FEE_PERCENT` (padrão 20%). Os valores ficam gravados no repasse, então mudar a taxa depois não altera o histórico.
- O repasse fica liberado logo após o pagamento, exceto quando o comprador abre uma contestação (veja [Contestação de pedidos](#contestação-de-pedidos)).
- Se um pedido for reembolsado depois do repasse, ele aparece com `alerta_reembolso: true` e é contado em `repasses.alertas` no resumo do painel, porque o valor já saiu da conta.

Aplique a migration com `alembic upgrade head` para criar a tabela `repasses` e a coluna `usuarios.chave_pix`.

#### Migrations da chave Pix (dezembro de 2026)

As features de repasses e de chave Pix do vendedor criaram duas migrations com o mesmo id (`20261124_0008`), o que deixava o Alembic com duas pontas. A da chave Pix passou a ser a `20261124_0009`. Rode `python -m alembic upgrade head` normalmente, de qualquer estado anterior:

- vindo dos repasses: chaves já cadastradas que são e-mail ou CPF válidos recebem o tipo; as demais (telefone, CNPJ, aleatória) são apagadas, e o app pede ao vendedor para cadastrar de novo antes de anunciar;
- vindo da chave Pix: a tabela `repasses` é criada.

A restrição `ck_usuarios_chave_pix` também foi corrigida: a anterior aceitava chave sem tipo, porque `NULL IN (...)` não reprova uma CHECK.

### Contestação de pedidos

O comprador pode comunicar um problema com um pedido pago (material não recebido, danificado, diferente do anúncio etc.). As regras seguem a versão web.

| Método | Rota | Comportamento |
| --- | --- | --- |
| POST | `/api/v1/pedidos/{pedido_id}/contestacoes` | Envia `comprador_id`, `motivo` e `descricao` e abre a contestação (201, status `ABERTA`). |
| GET | `/api/v1/pedidos/{pedido_id}/contestacoes?comprador_id=...` | Histórico do pedido, da mais recente para a mais antiga (`items` e `total`). |

- Motivos: `PEDIDO_NAO_RECEBIDO`, `PRODUTO_DANIFICADO`, `QUANTIDADE_INCORRETA`, `PRODUTO_DIFERENTE`, `ENTREGA_PARCIAL`, `OUTRO`. A descrição tem de 1 a 5.000 caracteres, sem contar espaços nas pontas. Campos extras retornam 422.
- Pedido inexistente ou de outro comprador retorna 404. Comprador não `ATIVO` retorna 403.
- Retornam 409: contestação já em andamento, pedido que não está `PAGO`, valor já repassado ao vendedor e prazo encerrado. O prazo é `entregue_em` + `CONTESTACAO_PRAZO_DIAS` (padrão 7), contado da confirmação da entrega com o PIN, e o último instante ainda é aceito. Pedido pago ainda não entregue pode ser contestado sem prazo (ex.: "não recebi o pedido"), desde que o valor não tenha sido repassado.
- Ficam ativas as contestações `ABERTA`, `EM_ANALISE`, `AGUARDANDO_VENDEDOR` e `ACEITA`; só pode haver uma ativa por pedido (índice único parcial no banco, que também cobre aberturas simultâneas).
- As respostas de pedido trazem `prazo_contestacao_em`, `contestacao_ativa` e `pode_contestar`, usados pelo app para mostrar o atalho.
- Enquanto houver contestação ativa, o repasse fica bloqueado: o painel mostra o pedido como "Em contestação", `POST /api/v1/admin/repasses/{pedido_id}/pagar` retorna 409 e o resumo conta os casos em `repasses.em_contestacao`. O valor bloqueado não entra no total "a repassar".

No app, o caminho é **Meus pedidos → pedido → Abrir contestação**. Depois de aberta, o atalho vira "Acompanhar contestação" e a lista de pedidos mostra a etiqueta "Em contestação". Em **Minhas vendas**, o vendedor vê o aviso de que a venda foi contestada (`contestacao_ativa` em `GET /api/v1/vendas`).

#### Análise pelo admin e reembolsos

No painel, **Contestações** lista os casos e **Reembolsos** lista o que precisa ser devolvido aos compradores.

| Método | Rota | Comportamento |
| --- | --- | --- |
| GET | `/api/v1/admin/contestacoes?status=AGUARDANDO_ANALISE\|ACEITA\|RECUSADA\|RESOLVIDA\|CANCELADA` | Contestações com pedido, comprador, vendedor e id do pagamento no Mercado Pago. `AGUARDANDO_ANALISE` reúne `ABERTA`, `EM_ANALISE` e `AGUARDANDO_VENDEDOR`, das mais antigas para as mais recentes. |
| POST | `/api/v1/admin/contestacoes/{id}/decisao` | Envia `{"status": "ACEITA" \| "RECUSADA", "resolucao": "..."}` (3 a 2.000 caracteres). A justificativa aparece para o comprador no histórico. Contestação já analisada retorna 409. |
| GET | `/api/v1/admin/reembolsos?status=PENDENTE\|FEITO` | Contestações aceitas a reembolsar (`PENDENTE`) e já reembolsadas (`FEITO`), com contato do comprador e id do pagamento. |
| POST | `/api/v1/admin/reembolsos/{id}/registrar` | Registra que o valor já foi devolvido, com `observacao` opcional (ex.: id do estorno). |

- **Recusar** encerra a contestação e libera o repasse ao vendedor.
- **Aceitar** mantém o repasse bloqueado e coloca o pedido na fila de reembolsos. O admin faz o estorno pelo painel do Mercado Pago e registra aqui: a contestação vira `RESOLVIDA` e o pedido e o pagamento ficam `REEMBOLSADO`. Se o lote não chegou a ser entregue, ele volta para a vitrine; se já foi entregue, o anúncio continua esgotado.
- Se o Mercado Pago avisar o reembolso antes (webhook ou sincronização do pagamento), a contestação aceita é concluída automaticamente. Aceitar uma contestação de pedido já reembolsado também a conclui na hora.
- O resumo do painel traz `contestacoes.aguardando_analise` e `contestacoes.reembolsos_pendentes`.

#### Migrations da contestação

Rode `python -m alembic upgrade head`:

- `20261202_0010` cria a tabela `contestacoes`;
- `20261202_0011` une as duas pontas criadas em paralelo (PIN de entrega e contestação) e permite que um pedido entregue seja reembolsado;
- `20261202_0012` adiciona os dados do reembolso (`reembolsado_em`, `reembolsado_por`, `reembolso_observacao`) e exige justificativa em contestação aceita, recusada ou resolvida.

### Fotos dos anúncios

O vendedor escolhe até 5 fotos da galeria ao cadastrar o anúncio; a primeira é a capa. O campo de URL da imagem foi removido: `POST /api/v1/anuncios` e `PATCH /api/v1/anuncios/{id}` não aceitam mais `imagem_url`.

- `POST /api/v1/anuncios/{id}/imagens` (multipart) recebe `vendedor_id` e um ou mais `files` (JPG, PNG ou WebP de até 5 MB). Só o vendedor do anúncio pode enviar. Se uma das fotos for inválida, nenhuma é gravada.
- `GET /api/v1/anuncios/{id}/imagens` lista as fotos, a capa primeiro.
- Toda foto é regravada em JPEG de até 1600 px. Isso deixa os arquivos leves e remove os dados EXIF, que em fotos de celular costumam trazer a localização GPS.
- Os arquivos ficam em `backend/storage/` (ignorada pelo Git) e são servidos em `/uploads/...`. A resposta traz o caminho relativo, e o app monta o endereço com `EXPO_PUBLIC_API_URL`.
- A capa também fica em `imagem_url` na resposta do anúncio. Anúncios antigos com link continuam exibindo a imagem.
- Variáveis opcionais: `STORAGE_PATH`, `MAX_AD_IMAGES` e `MAX_IMAGE_SIZE_BYTES`, também aceitas com o prefixo `OBRA_CIRCULAR_` da versão web.

A estrutura segue a tabela `anuncio_imagens` da versão web. A migration `20261202_0013` cria essa tabela; rode `python -m alembic upgrade head`.

### Destaque de anúncios

Como na versão web, o vendedor pode pagar para que um anúncio próprio apareça antes dos demais. Na web o pagamento usa o Checkout Pro. No mobile ele usa o mesmo Pix com QR code dos pedidos, recebido pela conta da Obra Circular.

- **Pagamento simulado (padrão):** com `FEATURED_AD_SIMULATED_PAYMENT=true`, o checkout gera um Pix de demonstração. Ele não é enviado ao Mercado Pago e nenhum banco consegue pagá-lo. O app ativa o destaque pelo botão "Simular pagamento aprovado" (`POST /api/v1/destaques/{id}/simular-pagamento?vendedor_id=...`). Use `false` para cobrar de verdade. Se a biblioteca `qrcode` estiver instalada (`python -m pip install qrcode`), o Pix de demonstração também ganha a imagem do QR code.
- O preço e a duração vêm de `FEATURED_AD_PRICE` (padrão `10.00`) e `FEATURED_AD_DURATION_DAYS` (padrão `7`). Também são aceitos com o prefixo `OBRA_CIRCULAR_`. Valor e duração ficam congelados na compra.
- Só o vendedor destaca, e apenas anúncios `ATIVO`. Existe no máximo uma compra aguardando Pix por anúncio, e um Pix ainda válido é reaproveitado.
- O `external_reference` é `destaque:<id>`. O webhook de pagamentos (`/api/v1/webhooks/mercado-pago`) separa por esse prefixo os destaques dos pedidos.
- A aprovação grava o fim do período em `anuncios.destaque_ate`. Se o anúncio já estiver em destaque, os dias são somados ao fim do destaque atual. Pagamento aprovado é sempre honrado, mesmo com o QR code vencido.
- Um estorno (feito pelo painel do Mercado Pago) retira apenas o tempo ainda não usado daquela compra.
- `GET /api/v1/anuncios` lista primeiro os anúncios com destaque vigente. As respostas trazem `destaque_ate` e `em_destaque`.

| Método | Rota | Comportamento |
| --- | --- | --- |
| GET | `/api/v1/destaques/preco` | Preço e duração do destaque. |
| POST | `/api/v1/destaques/checkout-pix` | Corpo `{anuncio_id, vendedor_id}`. Gera o Pix (201) ou devolve o Pix ainda válido. Retorna 403 se o anúncio não for do vendedor e 409 se ele não estiver disponível. |
| GET | `/api/v1/destaques?vendedor_id=...&anuncio_id=...` | Compras de destaque do vendedor; `anuncio_id` é opcional. |
| GET | `/api/v1/destaques/{id}?vendedor_id=...` | Consulta uma compra. |
| POST | `/api/v1/destaques/{id}/sincronizar?vendedor_id=...` | Consulta o Mercado Pago sem esperar o webhook. |
| POST | `/api/v1/destaques/{id}/simular-pagamento?vendedor_id=...` | Só no modo simulado: confirma o Pix de demonstração e ativa o destaque. |

No app, o botão "Destacar anúncio" (ou "Estender destaque") fica em Meus anúncios. A home mostra a "Vitrine em destaque" no topo, e os anúncios destacados ganham o selo "Em destaque".

