# ObraCircular Mobile

Versão mobile do **ObraCircular**, marketplace de compra, venda e reaproveitamento de materiais excedentes de obras e reformas.

O app leva para o celular os fluxos da [versão web do ObraCircular](https://github.com/joseguifs/obraCircular): vitrine de materiais, anúncios com fotos, perguntas ao vendedor, compra com Pix, confirmação de entrega, contestação de pedidos e painel administrativo.

## Apresentação

A apresentação do projeto está em [docs/apresentacao/apresentacao.pdf](docs/apresentacao/apresentacao.pdf).

## Instituição

**Universidade Federal do Tocantins (UFT)**  
Curso: Ciência da Computação  
Disciplina: Desenvolvimento web mobile — 2026.2  
Professor: Dr. Jackson Gomes de Souza

## Equipe

| Integrante | GitHub |
|---|---|
| Breno Borges | [@Brenoborgesbr](https://github.com/Brenoborgesbr) |
| José Guilherme Ferreira Sobrinho | [@joseguifs](https://github.com/joseguifs) |
| Matheus Felipe Lopes Valadares | [@MatheusF-del](https://github.com/MatheusF-del) |
| Mario Felipe Bastos Noleto | [@Mario-FelipeBN](https://github.com/Mario-FelipeBN) |

## Sobre o projeto

Construções e reformas costumam deixar sobras que ainda podem ser usadas, como pisos, telhas, tijolos, tubos, portas, janelas e peças elétricas e hidráulicas. Muitas ficam guardadas por tempo indeterminado ou são descartadas, enquanto outras pessoas procuram exatamente esses materiais, em pequenas quantidades ou em modelos que já saíram de linha.

Hoje essa negociação acontece de forma informal, em grupos de mensagens e redes sociais, com pouca visibilidade, informações incompletas e dificuldade para comparar preço e localização. O ObraCircular reúne essas ofertas em um ambiente especializado e cuida do pagamento e da entrega entre comprador e vendedor.

Em Palmas, onde o projeto será validado, a construção civil está entre os setores de maior expansão: segundo o Observatório Econômico da Prefeitura, **807 novas empresas ligadas ao setor foram abertas entre janeiro e maio de 2026**.

```mermaid
flowchart LR
    A[Material excedente] --> B[Anúncio no app]
    B --> C[Comprador encontra e pergunta]
    C --> D[Pagamento com Pix]
    D --> E[Entrega confirmada com PIN]
    E --> F[Repasse ao vendedor]
```

### Objetivos

- conectar quem tem materiais sobrando a quem precisa deles;
- facilitar a busca por produtos específicos e em pequenas quantidades;
- permitir que vendedores recuperem parte do valor investido;
- ajudar compradores a economizar em construções e reformas;
- incentivar a economia circular na construção civil;
- oferecer no celular a mesma experiência da versão web.

### Público-alvo

- **Vendedores:** moradores que terminaram uma obra, profissionais da construção (pedreiros, pintores, eletricistas, encanadores), arquitetos, engenheiros, lojas e construtoras.
- **Compradores:** pessoas construindo ou reformando, pequenos empreiteiros e quem procura peças de reposição ou modelos fora de linha.

## Funcionalidades do app

### Conta e perfil

- cadastro e login (o cadastro leva ao login com o e-mail já preenchido);
- perfil com dados de contato, cidades dos endereços e anúncios publicados;
- edição de nome, e-mail, telefone e foto de perfil;
- chave Pix (e-mail ou CPF) para receber as vendas, pedida apenas na hora de anunciar.

### Anúncios

- cadastro com categoria, quantidade e unidade (m², kg, caixas etc.), estado de conservação, dimensões, modalidade de retirada/entrega e até 5 fotos;
- aba **Anúncios** com os anúncios do próprio usuário;
- detalhe com galeria de fotos, informações do material e contato com o vendedor pelo WhatsApp;
- perguntas e respostas no anúncio e tela **Minhas perguntas** (feitas e recebidas).

### Busca na vitrine

- busca por título, descrição e categoria, sem diferenciar acentos;
- filtros por cidade/UF, categoria e faixa de preço;
- ordenação por mais recentes, menor preço ou maior preço.

### Compra, entrega e contestação

- pagamento com Pix (QR code ou copia e cola) pelo Mercado Pago, com reserva do anúncio durante o pagamento;
- **Meus pedidos**, com o PIN de entrega que o comprador informa ao receber o material;
- **Minhas vendas**, onde o vendedor confirma a entrega digitando o PIN;
- contestação de pedidos pagos (material não recebido, danificado, diferente do anúncio etc.).

### Painel administrativo

- resumo da plataforma, gestão de usuários, anúncios, categorias e perguntas;
- análise de contestações e registro de reembolsos;
- fila de repasses aos vendedores, com a taxa da plataforma descontada.

## Próximos passos

Recursos da versão web que ainda não estão no app:

- sessão com token: hoje o login não gera token, e a publicação de anúncios usa um usuário de desenvolvimento;
- edição, encerramento e exclusão de anúncios pelo próprio vendedor;
- recuperação de senha;
- edição e exclusão de endereços;
- cancelamento de pedido pelo comprador;
- destaque pago de anúncios;
- conta Mercado Pago do vendedor com repasse automático.

## Tecnologias

| Camada | Tecnologias |
| --- | --- |
| App | Expo SDK 54, React Native 0.81, Expo Router, TypeScript |
| API | Python 3.11+, FastAPI, SQLAlchemy, Alembic, Pillow |
| Banco de dados | PostgreSQL |
| Pagamentos | Mercado Pago (Pix) |

## Estrutura do repositório

```
ObraCircular_mobile/
├── backend/            API FastAPI (rotas, modelos, migrations e testes)
├── frontend/           App Expo / React Native
│   └── src/
│       ├── app/        Telas (roteamento por arquivos do Expo Router)
│       ├── components/ Componentes reutilizáveis
│       ├── features/   Regras de cada funcionalidade e testes
│       ├── services/   Chamadas à API
│       └── theme/      Cores e tokens visuais
└── docs/
    └── apresentacao/   PDF da apresentação
```

## Como executar

### Backend

Requisitos: Python 3.11 ou superior e PostgreSQL com o banco `obra_circular` criado. No PowerShell, a partir da raiz do repositório:

```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python -m alembic upgrade head
fastapi dev app/main.py
```

Revise o `DATABASE_URL` em `backend/.env` antes de aplicar as migrations. A documentação interativa fica em `http://127.0.0.1:8000/docs`.

### App

```bash
cd frontend
npm ci
cp .env.example .env
npm start
```

Ajuste `EXPO_PUBLIC_API_URL` no `frontend/.env` conforme o ambiente (emulador, simulador ou celular) e abra o app pelo Expo Go lendo o QR code. Também estão disponíveis `npm run android`, `npm run ios` e `npm run web`.

## Documentação técnica

- [backend/README.md](backend/README.md): rotas da API, Pix, PIN de entrega, repasses, contestações, fotos e migrations.
- [frontend/README.md](frontend/README.md): telas do app, configuração da API, uso em redes que isolam o celular e verificações (`lint`, `typecheck` e testes).

## Regras de uso

- o anúncio deve ter descrição e fotos reais do material;
- o vendedor é responsável por informar corretamente a condição do material;
- produtos vencidos, ilícitos, perigosos ou sem identificação não são permitidos;
- a plataforma não certifica a qualidade técnica dos produtos;
- o comprador só informa o PIN de entrega depois de receber e conferir o material;
- o administrador pode encerrar anúncios e bloquear contas que descumpram as regras.

## Licença

Distribuído sob a licença MIT. Veja [LICENSE](LICENSE).
