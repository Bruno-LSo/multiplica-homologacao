# MultipliqueAi: página de homologação

Página estática para o cliente ver, testar e homologar a MultipliqueAi. As 35 telas são as do produto: o código da web da MultipliqueAi roda dentro da página, em modo de exemplo. Nenhuma tela foi redesenhada.

Todo dado da página é fictício. As contas de demonstração usam o domínio `multipliqueai.example`. A página não chama o banco da MultipliqueAi.

Versão 2.2, de 31/12/2026.

## O que a página mostra

A página inteira cabe numa tela só, de 280 a 3.840 px de largura, em pé e deitada. Ela não rola. Só rola o miolo da tela do produto ou de uma janela. Ela tem 3 áreas, cada uma com um rótulo fixo.

- Topo: "Homologação da MultipliqueAi", a versão, a data, o perfil e "Mais" (parte técnica, lista de telas, meus comentários, guia e tema). O fim de "Mais" tem a linha de autoria.
- CAMINHO: o uso do produto em 11 capítulos. Só o capítulo atual fica aberto. Cada passo mostra se tem tela ou se acontece sozinho, e a marca de aprovado, ajuste pedido ou comentado. "Anterior", "Próximo" e as setas do teclado andam na ordem do uso.
- TELA DO PRODUTO: a linha do passo e a mesa com a moldura. O seletor de aparelho tem "Computador", "iPhone", "Android" e, quando as 3 cabem com leitura boa, "Lado a lado". O Computador sozinho ocupa a mesa inteira, na escala 1: em tela grande, a letra e o conteúdo crescem como no produto. No celular, em janela muito baixa, as barras do aparelho saem da moldura, para o menu do produto caber inteiro. Passo sem tela mostra um cartão: o que acontece, quando e o que a pessoa percebe.
- POR TRÁS DESTA TELA: 5 caixas, sempre na mesma ordem e cor (De fora, Regras, Banco, Avisos, Tela). A camada que não participa do passo fica apagada. Cada caixa abre a explicação, as tabelas e os passos vizinhos.
- Mapa completo: o fluxograma inteiro, em janela. O texto de cada cartão encolhe e cresce junto com o cartão e nunca some. O máximo é 200%.
- Janela única: nunca abre uma janela sobre outra. Ela fecha por "Fechar e voltar", pela tecla Esc, pelo clique fora e pelo Voltar do navegador.
- Estados: o "?" da linha do passo abre "Sobre", que mostra a tela carregando, vazia, com erro e sem permissão. As telas usam o quadro padrão da MultipliqueAi. Quando um estado não existe na tela, ou tem forma própria, a página diz o motivo.
- Parte técnica, em 8 abas. "Campos e cálculos" diz onde cada campo dos cadastros é usado e de onde vem cada conta.
- Guia de 3 passos na primeira visita.

Cada tela tem endereço próprio (`#tela-21`) e cada passo também (`#passo-convite`).

## Perfis

O seletor abre em "Jornada completa". Cada perfil vê só as próprias telas.

Os gastos da candidatura só aparecem com o perfil "Acesso total" escolhido. Com qualquer outra escolha, inclusive "Jornada completa", a tela 30 e o passo dela não existem na página: nem no Caminho, nem no Mapa completo, nem na lista de telas, nem na Parte técnica, nem no guia. O número 30 fica sem uso nessa vista, para as outras telas manterem o endereço.

O modelo é um só. O item marcado com `so_com_gastos`, ou o texto dentro de `com_gastos`, só entra na vista do Acesso total. O `montar.py` tira as 2 vistas do mesmo modelo e confere as 2.

A tela Entrar também abre um perfil preso à região, que não tem caminho próprio. Toque em "Coordenação regional" e entre. Ele vê 65 das 160 pessoas.

| Perfil | Passos | Passos com tela | Passos sem tela |
|---|---|---|---|
| Jornada completa | 63 | 36 | 27 |
| Acesso total | 49 | 25 | 24 |
| Administração da plataforma | 20 | 10 | 10 |
| Frente ou Partido | 25 | 13 | 12 |
| Liderança | 25 | 11 | 14 |
| Equipe sem dado pessoal | 27 | 16 | 11 |
| Pessoa que recebe o convite | 10 | 3 | 7 |
| Apoiador | 8 | 2 | 6 |

As telas "Equipe" e "Esqueci a senha" aparecem em 2 passos cada uma. Por isso a jornada completa tem 36 passos com tela e 34 telas. Com os gastos, o modelo tem 64 passos, 37 deles com tela, e 35 telas.

## Comentários do revisor

"Aprovo", "Pedir ajuste" e "Comentar" ficam em "Homologar", que abre recolhido.

- Cada revisor tem o próprio link: `?r=bruno`, `?r=vinicius` e `?r=priscilla`. A lista fica em `modelo/produto.json`, em `comentarios.revisores`.
- A página mostra "Registrando como" com o nome, e "Não sou eu" para trocar. Sem revisor no endereço, ela pede o nome 1 vez.
- Os registros são separados por revisor no mesmo navegador. A fila reenvia cada registro com o revisor do próprio registro.
- O envio vai para a função `homologacao_registrar_comentario`, com a chave pública e o projeto `multiplica`.
- Enquanto o projeto não está cadastrado em `homologacao.projeto`, o registro fica guardado no navegador. A página não mostra erro e oferece "Copiar meus comentários". Depois do cadastro, a fila sai sozinha.
- Limite de 2.000 caracteres por comentário e de 1 envio por segundo.

## Aplicativo instalável

Nome: "Homologação MultipliqueAi". O manifesto traz 2 capturas da página, 1 de computador e 1 de celular, para o quadro de instalação. Depois de mudança visual, gere de novo com `py -3.12 ferramentas/capturas_manifesto.py`. O `sw.js` guarda 6 arquivos públicos: a página, o manifesto e 4 ícones. Nunca guarda resposta do banco nem o que a pessoa escreve. O `scope` é a pasta da página. Com versão nova, a página mostra "Atualizar". Sem rede, o topo mostra "Sem rede", as telas continuam e o comentário espera a rede voltar.

A política de segurança (CSP) só deixa rodar o código desta página, por hash. A única saída para a rede é o envio de comentário.

## Como montar

```
py -3.12 montar.py
```

O `montar.py` confere o modelo, a identidade e a origem do código das telas. Depois grava `index.html`, `manifest.webmanifest` e `sw.js`. Montar 2 vezes gera arquivos idênticos. Erro no modelo para a montagem. O `index.html` nunca é editado à mão.

Quando a web da MultipliqueAi mudar:

```
node ferramentas/embutir_web.mjs <pasta do repositório da MultipliqueAi>
py -3.12 montar.py
```

O `embutir_web.mjs` só lê o repositório da MultipliqueAi. Ele grava em `produto/` o código das telas, os estilos, os dados de exemplo e o `origem.json`, com o commit e o hash de cada arquivo. Copia também a marca, sem mudança: 4 logos, o símbolo e os 4 ícones. A versão 2.2 usa o commit `8e9da9b`.

O código da tela de Gastos entra pelo caminho do exemplo local do produto. No produto no ar, ele só chega a quem tem a permissão, conferida no servidor.

Ele faz só estas trocas. Se um trecho ou um nome a trocar não existe mais, ele para.

| Troca | Motivo |
|---|---|
| Nomes de pessoa e de entidade, e o domínio dos e-mails | Alguns nomes lembram pessoa ou entidade real. O domínio de exemplo é reservado e não recebe e-mail |
| Endereço e chave do banco, em `config.js` | A página nunca chama o banco do produto e roda sempre em modo de exemplo |
| Lista de partidos, em `referencias.js` | Nenhuma sigla de partido real aparece na página |
| Service worker, em `servico.js` | Quem instala é esta página, não o produto |
| Aparelho, em `componentes/instalar.js` | Vale o aparelho da moldura, não o de quem abre a página |

## Como testar

```
py -3.12 -m pytest -q
```

| Arquivo | O que prova |
|---|---|
| `testes/test_modelo.py` | Coerência e contagens do modelo, perfis, textos em linguagem do cliente, campos e cálculos, fornecedor só no Ecossistema, erro no modelo para a montagem |
| `testes/test_pagina.py` | 2 montagens idênticas, nenhum segredo, nenhum e-mail real, nenhum sobrenome, partido ou caminho local, CSP, manifesto, service worker e peso |
| `testes/test_nome.py` | O nome antigo não volta ao texto lido da página, do manifesto, do service worker, das ajudas nem deste README. A logo é a do produto |
| `testes/test_identidade.py` | Bloco do CSS igual ao json, nenhuma cor fora dele, contraste nos 2 temas, fonte única, autoria |
| `testes/test_gastos.py` | Com cada perfil sem a permissão, nenhum texto visível traz gasto, pagamento ou "financeiro", na página, nas janelas e dentro da moldura. Com o Acesso total, eles aparecem. No Chromium |
| `testes/test_revisores.py` | Registros por revisor, "Não sou eu", fila e migração, no Chromium, com envio simulado |
| `testes/test_troca_rapida.py` | A rota atrasada da tela anterior não traz a página de volta, e andar dentro da moldura continua a mudar o passo. No Chromium |
| `testes/test_mapa_zoom.py` | Mapa completo em 1.366x768, 390x844 e 280x480, do zoom mínimo ao máximo, no Chromium |

Provas no navegador, 1 por vez:

```
powershell -File ferramentas/na_vez.ps1 py -3.12 -X utf8 ferramentas/conferir.py pagina
```

Partes: `pagina`, `telas`, `perfis`, `estados`, `janelas`, `homologar`, `comentarios`, `navegacao`, `caminho`, `aplicativo`, `novidades`, `mudancas`, `mudancas14`, `mudancas15`, `mudancas16`, `mudancas17`, `mudancas18`, `mudancas20`, `mudancas21`, `mudancas22` e `entrada`. O filtro escolhe um pedaço, como `pagina:390x844`, `perfis:lideranca`, `telas:ios`, `estados:1-12`, `novidades:web`, `mudancas:ios/filtros/claro`, `mudancas14:web/convite/claro` e `mudancas15:ios/senha/escuro`. O `na_vez.ps1` espera a vez: nenhum outro navegador de teste trabalhando, 3 GB de memória livre e 4 GB de memória confirmada livre.

A prova `novidades` usa, dentro da moldura, o que mudou no produto na versão 1.2: autorização de mensagens, seleção da Lista, ritmo da meta, marca do gasto, fontes de Cenários e a área da Liderança.

A prova `mudancas` usa o que mudou na versão 1.3: perfil preso à região na Rede, na ficha, na árvore e no Mapa, Histórico sem quem está fora da área, planilha de cenários, pagamentos no celular e filtros ligados na Rede e em 15 telas. O pedaço `encaixe` abre as 35 telas no iPhone inteiro e confere que a moldura cabe na mesa.

A prova `mudancas14` usa o que mudou na versão 1.4: convite com CEP, idade e ano da eleição, filtro Área de atuação, "Pediu para sair", entradas por link e por QR, população de 2026 no Mapa, e Hoje, Gestão e Planilhas com e sem a permissão de gastos.

A prova `mudancas15` usa o que mudou na versão 1.5: Esqueci a senha com o código, o aviso de e-mail nas 4 janelas da senha inicial, "Final do link" ao criar Frente, Partido, candidatura e convite, links e QR com o domínio do produto, prévia única, limites do e-mail e a logo.

A prova `mudancas16` usa o que mudou na versão 1.6: vidro e fundo vivo nas 3 molduras e nos 2 temas, nenhuma animação com "reduzir movimento", botão Filtros no celular nas 17 telas com filtro, Incluir acesso com todos os perfis do lugar, link pronto no alto do passo 3, botões presos no pé da janela, nome de perfil repetido, Sair sem aviso, a moldura cheia em 1.920 e 3.840 px, e o menu inteiro em janela muito baixa. O filtro é aparelho, pedaço e tema, como `mudancas16:ios/filtros/claro`.

A prova `mudancas17` usa o que mudou na versão 1.7: Filtros de Gastos e aviso do pedido no alto da Equipe no celular, convite em passos do primeiro ao último, ano da eleição pelo cargo e em "Mudar dados", contagem na lista do Mapa, a mesma frase nas prévias de Marca e de Ajustes, candidatura recém-criada, "Mudar o final do link" na candidatura, na Frente e no Partido, com o link antigo, e o aviso de acesso novo. O filtro `baixa` anda no convite em janela muito baixa, como `mudancas17:baixa/360x640/claro`. O filtro `larga` mede a sobra em tela larga, como `mudancas17:larga/1920/claro`. Nele, a Hoje cabe sem rolar de 1.366 x 768 px por dentro em diante.

A prova `mudancas18` usa o que mudou na versão 1.8: os 3 totais de Gastos com filtro e com busca, contra a soma da lista e a do dado de exemplo, a ajuda do ano em "Mudar dados", a mesma faixa do ano na criação e em "Mudar dados", o cabeçalho de Cenários no celular e a Hoje em janela baixa. Desde a versão 1.9, Cenários tem até 3 linhas de cabeçalho em 390, 360 e 320 px, pelo endereço e pelo botão Filtros. O filtro `hoje/moldura` mede a Hoje na moldura do Computador, e `hoje/direta` abre a tela fora da moldura, no tamanho exato. Com 1.366 px de largura ou mais, por dentro, a Hoje cabe inteira de 759 px de altura em diante. Em altura menor, até 490 px, aparece o botão "Mais abaixo" quando ela não cabe. Na página, o botão aparece em janela de 1.720 x 960 px. Em janela de 1.366 px, a moldura é menor que isso, e a Hoje rola sem o botão.

A prova `mudancas20` usa o que mudou na versão 2.0: a fase de cada cadeira em Cenários, contra a conta refeita na própria prova pela regra do TSE; a janela "E-mails enviados", pelo cartão da Gestão e pela busca; e Gastos nos 3 aparelhos, pelo endereço e pela Gestão. O aparelho `direta` abre a tela fora da moldura: a Hoje em 1.366 x 520 px e em 1.366 x 490 px, com o botão "Mais abaixo", e Cenários em 280 x 480 px, com até 3 linhas de cabeçalho. O filtro é aparelho, pedaço e tema, como `mudancas20:ios/emails/claro`.

A prova `mudancas21` usa o que mudou na versão 2.1: "E-mails enviados" com "Filtros (1)" e a etiqueta com "x", a seta e o estado de "Ver os dias" e de "Fase de cada cadeira", 2 Ctrl K seguidos com 1 janela de busca, e a lista de pessoas em janela com o botão "Filtros" no iPhone. O filtro é aparelho, pedaço e tema, como `mudancas21:ios/emails/claro`. Os pedaços são `emails`, `setas`, `busca` e `lista`.

A prova `mudancas22` usa o que mudou na versão 2.2: Hoje no Computador, em janela de 1.920 x 1.080 e de 2.560 x 1.440 px, com "Ver os dias" aberto. As 5 pessoas de "Quem entrou agora" ficam à vista, a tela do produto não rola e nenhum cartão muda de altura. O filtro é tamanho e tema, como `mudancas22:1920x1080/claro`.

A prova `entrada` abre Entrar e Esqueci a senha (o e-mail e o código) nos 3 aparelhos e nos 2 temas, e compara a caixa de cada texto e de cada controle com a de todos os outros. Nenhuma pode cobrir outra nem sair da largura. O filtro são os tamanhos da janela, como `entrada:390x844`.

A prova `estados` exige o quadro padrão. Estado com forma própria está em `estado_proprio`, em `modelo/telas.json`, com o motivo e o elemento que a prova procura.

A parte técnica é conferida contra as 90 migrações da MultipliqueAi: tabelas, campos, o que cada passo lê e grava, 12 contagens de listas e a base da população.

```
py -3.12 -X utf8 ferramentas/conferir_banco.py <pasta do repositório da MultipliqueAi>
```

## Estrutura

| Caminho | Conteúdo |
|---|---|
| `modelo/produto.json` | Nome, versão, data, perfis, revisores e serviço de comentários |
| `modelo/telas.json` | 35 telas: nome, endereço no produto, perfis, funcionalidades e seções. `ajudas_comuns` guarda 1 vez a ajuda que serve a várias telas |
| `modelo/fluxo.json` | 64 passos, 73 ligações, 11 capítulos, faixas, tipos e camadas |
| `modelo/banco.json` | 49 tabelas: para que serve, campos, quem lê e quem grava |
| `modelo/ecossistema.json` | Serviços com situação e custo, integrações, avisos, limites e o que falta decidir |
| `modelo/usos.json` | Onde cada campo dos cadastros é usado e de onde vem cada conta |
| `modelo/identidade.json` | Cores dos 2 temas, fonte, tamanhos, forma, símbolo e efeitos da página. O bloco `produto` descreve o vidro, o miolo e os efeitos das telas do produto |
| `produto/` | Código real das telas, gerado por `embutir_web.mjs`. Não editar |
| `src/pagina.html`, `src/estilo.css` | Esqueleto e estilo da página. O bloco "Identidade" fica no começo do CSS |
| `src/app/` | Base, layout, palco, caminho, por trás, mapa, comentários e parte técnica |
| `src/produto/` | Liga o código das telas ao quadro: conta de exemplo, tema, aparelho e estado |
| `src/sw.js` | Modelo do service worker |
| `fonts/`, `marca/`, `icones/` | Fonte Geist (licença OFL), símbolo, logos, ícones e capturas do manifesto |

## Histórico de versões

| Versão | Data | Mudança | Autor |
|---|---|---|---|
| 2.2 | 31/12/2026 | Web `8e9da9b`: em Hoje, em tela larga, a lista de "Ver os dias" abre dentro do cartão e rola nele. Os cartões vizinhos não esticam mais. Sem mudança no banco | Bruno-LSO |
| 2.1 | 31/12/2026 | Web `d2daa76`: "E-mails enviados" com os filtros das outras telas e as datas do exemplo. Botão "Filtros" também nas listas que abrem em janela. Seta em todo título que abre e fecha. Ctrl K de novo não abre outra busca. Ajudas novas: "Título com seta" e "Buscar". Na página, a troca rápida de tela não volta mais sozinha: a mensagem da tela anterior é descartada. Sem mudança no banco | Bruno-LSO |
| 2.0 | 31/12/2026 | Web `8d4e2bc`: Cenários mostra a fase em que cada cadeira saiu, pela Resolução TSE 23.677/2021, e aceita os votos dos candidatos, sem nome. Limites do código de senha por origem, no pedido e nas tentativas. Janela "E-mails enviados" na Gestão da plataforma, pelo cartão e pela busca. Hoje com "Mais abaixo" de 490 px de altura em diante. Cenários com 3 linhas de cabeçalho em 280 px. O código de Gastos só chega a quem tem a permissão. Tabelas novas: `regra_eleitoral`, `conta_origem` e `acesso_bilhete`. Parte técnica conferida contra as migrações 1 a 90 | Bruno-LSO |
| 1.9 | 30/12/2026 | Web `5138264`: a Hoje escolhe o desenho pela medida da tela e cabe inteira em tela larga e baixa, como 1.920 x 768 px. O botão "Mais abaixo" só aparece quando ela não cabe. A etiqueta de filtro é medida parada, e Cenários com 1 filtro tem 3 linhas de cabeçalho em 390, 360 e 320 px. Sem mudança no banco | Bruno-LSO |
| 1.8 | 30/12/2026 | Web `af9eb07`: em Gastos, os totais combinado, pago e a pagar somam só os gastos à vista, com filtro ou busca. Em "Mudar dados", a ajuda diz que o campo abre com o ano gravado da eleição. A criação e "Mudar dados" aceitam a mesma faixa de ano, do ano de hoje a 8 anos à frente. Cenários com 3 linhas de cabeçalho em celular de 390 px, com o filtro ligado pelo botão Filtros. Faixa "Você está em" em 1 linha com nome longo. Hoje em janela baixa com o botão "Mais abaixo". Parte técnica conferida contra as migrações 1 a 85 | Bruno-LSO |
| 1.7 | 30/12/2026 | Web `10d6fd9`: no celular, toda tela com filtro usa o botão Filtros, e as etiquetas ficam em 1 linha, com "+N". Na Equipe, o aviso do pedido de acesso fica no alto. A lista do Mapa diz quantos municípios estão à vista. Convite em passos em tela baixa. Ano da eleição pelo cargo, com troca à mão, também em "Mudar dados". "Mudar o final do link" na candidatura, na Frente e no Partido, e o link antigo continua a abrir. Passo novo "E-mail de acesso novo". Limite de e-mails por dia com trava e limite por origem no pedido de código. Parte técnica conferida contra as migrações 1 a 84. Prova nova de sobreposição em Entrar e Esqueci a senha | Bruno-LSO |
| 1.6 | 29/12/2026 | Web `ed333be`: telas em vidro, com fundo vivo e efeitos, nos 2 temas. No celular, os filtros da Rede, dos Convites, dos Aliados e do Histórico da Plataforma ficam no botão Filtros. Incluir acesso com todos os perfis do lugar, nome de perfil que não repete, link pronto no alto do último passo, botões de gravar presos no pé da janela e Sair sem aviso de sessão. O Computador sozinho ocupa a mesa inteira, e a letra cresce em tela grande. Aba "Identidade visual" com o vidro, os efeitos e o miolo que rola. Parte técnica conferida contra as migrações 1 a 79 | Bruno-LSO |
| 1.5 | 28/12/2026 | Web `50d2783`: o produto passa a se chamar MultipliqueAi, com logo, ícones e domínio `multipliqueai.com.br`. Tela nova "Esqueci a senha", com código por e-mail. Aviso por e-mail de conta criada e de senha nova. "Final do link" ao criar Frente, Partido, candidatura e convite. Prévia única do link e site fora dos buscadores. Capítulo novo "Entrar e recuperar a senha" e 6 passos novos. Serviço de e-mail e domínio no Ecossistema. Capturas no manifesto. Parte técnica conferida contra as migrações 1 a 77 | Bruno-LSO |
| 1.4 | 28/12/2026 | Web `517f194`: gastos só com o perfil Acesso total, "Pediu para sair" retira a autorização de mensagens, população de 2026 em tabela com ano e fonte, convite com CEP, idade e ano da eleição, filtro Área de atuação, entradas por link e por QR, e botão "Coordenação regional" em Entrar. O perfil "Coordenação da candidatura" passa a se chamar "Acesso total", como no produto. Passo novo "Autorização de mensagens retirada". Em tela estreita, "Perfis e telas" vira lista. Parte técnica conferida contra as migrações 1 a 73 | Bruno-LSO |
| 1.3 | 27/12/2026 | Web `bb9902b`: Histórico e Quem trouxe sem identificar quem está fora da área, árvore com a mesma soma da Lista, planilha de cenários com 1 linha por número, filtros ligados à vista em toda tela com filtros, pagamentos em lista no celular e perfil preso à região no exemplo. O Caminho e o Por trás acompanham toda conta do exemplo, e a moldura é medida de novo quando a mesa muda de altura. Parte técnica conferida contra as migrações 1 a 66 | Bruno-LSO |
| 1.2 | 27/12/2026 | Web `4a0acef`: mensagem só para quem autorizou, ritmo da meta até o prazo, marca da prestação de contas em Gastos, fonte e lei das sobras em Cenários, e seleção da Lista só com quem está à vista. Parte técnica conferida contra as migrações 1 a 64, com a área de cada perfil. "Campos e cálculos" ganhou Cenário e Ritmo até o prazo | Bruno-LSO |
| 1.1 | 26/12/2026 | Web `1cf577b`, com o quadro único dos 4 estados. Parte técnica conferida contra as migrações 1 a 59 e com a aba "Campos e cálculos". Prova de estados sem aviso só em texto. Metas vazia de verdade no estado vazio | Bruno-LSO |
| 1.0 | 26/12/2026 | Primeira versão: 34 telas do produto na moldura, 10 capítulos, 7 perfis, parte técnica, homologação por revisor e aplicativo instalável | Bruno-LSO |
