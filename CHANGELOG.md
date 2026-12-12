# CHANGELOG

## [Não liberado]

### Alterado — configuração explícita
- Backend: `REMOBS_PNBOIA_TOKEN` e `REMOBS_PNBOIA_BASE_URL` sem valor padrão (prévia responde 503 `pnboia_not_configured` sem elas; o script de importação exige as duas); `REMOBS_JWT_SECRET` obrigatória fora de `dev`/`test`.
- `register_inventory_task_definition.py`: copia o contêiner inteiro, exige `--profile` e `--image` com etiqueta fixa, recusa variável sensível nova.

## [2026-10-21]

### Publicado — adicionar item rápido na nota fiscal
- Produção: frontend no Amplify job `52` `SUCCEED` (app `d1oidnxd2f4saq`, branch `prod`), bundle `index-BTnbkPUk.js`, cache PWA `v27`; assets, `/app/receipts/invoice` e rotas com id respondem 200. Backend inalterado (`remobs-inventario-backend:22`, rollout `COMPLETED`).
- Incidente: o job `51` subiu um zip do `Compress-Archive` (PowerShell 5.1) com separador `\`; os arquivos de `assets/` ficaram fora do caminho e o site respondeu 404 nos scripts por poucos minutos até o job `52`, com o zip gerado em Python (`/`). Para deploy manual, zipar com caminhos `/` e conferir um asset com `curl` antes de encerrar.
- Rollback: republicar o `dist` do commit `4cfa600` (job 50).

### Adicionado — adicionar item rápido no recebimento por nota fiscal
- Nas etapas Dados e Revisão do recebimento por nota, o botão "Adicionar item que não foi lido" abre um diálogo (nome, quantidade na nota, unidade) e inclui a linha na conferência, com "cadastrar item novo" como padrão para quem pode criar. Nota lida sem itens deixa de travar a conferência. Somente frontend; cache PWA `v27`. Plano: `planos/2026-10-21-nf-adicionar-item-rapido.md`.

## [2026-10-17]

### Publicado — entregas de 2026-10-16
- Produção: migração `0010_invoice_acquisition_need` aplicada, backend na task definition `remobs-inventario-backend:22` (imagem `prod-2026-10-17-recebimento-plataformas`, cópia da `:21` só com a imagem trocada), rollout `COMPLETED`, `/healthz` 200 e rotas novas no OpenAPI. Frontend no Amplify job `50` `SUCCEED`, bundle `index-C3Ms5CC4.js`, cache PWA `v26`.
- Sem permissão nova no `remobs-users` nem IAM novo (a leitura de foto do item usa a mesma role de visão da nota fiscal).
- Rollback: ECS de volta para `remobs-inventario-backend:21` e republicação do job 49 no Amplify; a coluna `acquisition_need_id` pode ficar.

## [2026-10-16]

### Corrigido — revisão das entregas do dia
- Data de recebimento: dia passado é gravado ao meio-dia de Brasília (meia-noite UTC aparecia como o dia anterior), o padrão do campo usa a data local e o filtro do mês usa limites de Brasília. O campo saiu da entrada manual, onde não tinha efeito (sem nota fiscal não há registro no relatório).
- Sincronização PNBOIA: plataforma existente só tem tipo e status atualizados; fabricante, modelo e descrição só são preenchidos se estiverem vazios, para não apagar o que o import completo gravou. Fabricante/modelo iguais ao tipo da boia (sem metadados) não viram dado. Plataforma excluída com o mesmo nome é restaurada em vez de gerar erro de nome duplicado.
- Termo de Cautela: a devolução prevista não muda mais de dia por fuso.
- CSV do relatório: valor com vírgula decimal e células iniciadas por `=`, `+`, `-` ou `@` neutralizadas.
- Foto do item: o botão aceita galeria além da câmera e o backend recusa foto acima de 15 MB.
- Recebimento por nota: o aviso de número patrimonial aparece só para item permanente.

### Alterado — consumível não exige número patrimonial
- O cadastro de item (`POST /inventory/items`) deixa de gerar número patrimonial para itens do tipo `consumable`; o `REM-` continua sendo gerado/validado apenas para `permanent_component`. O formulário de item esconde o campo "Patrimônio" quando o tipo é consumível. Banco e listagem já aceitavam patrimônio nulo. Consumíveis já existentes mantêm o número atual. Plano: `planos/2026-10-16-consumivel-sem-patrimonio.md`.

### Alterado — recebimento por nota fiscal usa "cadastrar item novo" por padrão
- Na conferência item a item, quando não há sugestão confiável do estoque, o padrão passa a ser "cadastrar item novo" (para quem tem `inventory:item:create`), já preenchido com o nome e a unidade da linha da nota. Uma sugestão confiável (código do fornecedor ou similaridade alta) continua vencendo. Somente frontend. Plano: `planos/2026-10-16-nf-padrao-item-novo.md`.

### Adicionado — nome e número de série separados na leitura da nota fiscal
- A leitura da nota passa a devolver, por linha, o nome limpo do produto (`name`) e o número de série/lote (`serial_number`), além da descrição crua. No cadastro rápido durante a conferência, o nome vem limpo e há o campo "Número de série" já preenchido quando a leitura o separa; ambos são editáveis e o `serial_number` é gravado no item. Backend: prompt do leitor de visão e `InvoiceLine` com `name`/`serial_number` (opcionais, sem migração). Plano: `planos/2026-10-16-nf-nome-numero-serie.md`.

### Adicionado — sincronizar plataformas com a API PNBOIA
- A tela de Plataformas ganha o botão "Sincronizar PNBOIA": consulta a API de boias, lista as plataformas retornadas marcando cada uma como "nova" ou "atualiza" (casada por nome) e grava só as que o usuário confirmar. Backend: `GET /platforms/pnboia/preview` (busca sem gravar) e `POST /platforms/pnboia/sync` (grava as confirmadas), reaproveitando `fetch_platform_payloads`; permissão `platform:create`/`platform:update`. Nível de plataforma; o enriquecimento profundo (casco/sistemas/sensores) segue no script CLI. Plano: `planos/2026-10-16-sincronizar-plataformas-pnboia.md`.

### Adicionado — ler a foto do item para preencher o cadastro
- O cadastro de item novo ganha o botão "Preencher pela foto do item": a foto é lida pelo modelo de visão (Amazon Bedrock) e preenche nome, marca, modelo, categoria, unidade, número de série e descrição, para o usuário conferir e salvar. Backend: `POST /inventory/items/read-photo` (permissão de criar ou editar item) reaproveitando o leitor de visão. Sem migração nem nova dependência. Plano: `planos/2026-10-16-ler-foto-item-visao.md`.

### Adicionado — Termo de Cautela para empréstimo/Navio
- O pedido de retirada com finalidade empréstimo ou plataforma (aprovado ou entregue) ganha o botão "Imprimir cautela", que gera um Termo de Cautela A4 com o código do pedido, solicitante, finalidade, destino (plataforma/Navio), devolução prevista, itens em cautela, declaração e campos de assinatura. Somente frontend, impressão em janela própria; o Navio é cadastrado como plataforma de destino. Plano: `planos/2026-10-16-termo-cautela-navio.md`.

### Adicionado — Termo de Recebimento Provisório
- O detalhe de uma nota fiscal recebida ganha o botão "Imprimir termo de recebimento", que gera um documento A4 imprimível com o cabeçalho da nota, os itens recebidos (patrimônio, tipo, quantidade), total, observações e campos de assinatura. Somente frontend, impressão em janela própria (`window.print()`), sem nova dependência. Plano: `planos/2026-10-16-termo-recebimento-provisorio.md`.

### Adicionado — relatório mensal de recebimentos com data informada
- O recebimento por nota fiscal ganha o campo "Data de recebimento" (padrão hoje, no fuso de Brasília), que define a data da nota recebida; dia passado é gravado ao meio-dia de Brasília e o filtro do mês usa limites de Brasília. A tela de notas fiscais recebidas ganha filtro por mês, resumo (notas, unidades e valor do período) e exportação em CSV das notas visíveis. Backend: `received_date` no recebimento e filtro `date_from`/`date_to` em `GET /inventory/receipts/invoices`. Plano: `planos/2026-10-16-relatorio-mensal-recebimentos.md`.

### Adicionado — vincular a nota fiscal a um pedido de aquisição
- A partir de um pedido na etapa "em compra" (tela Aquisições), os botões "Receber por NF" e "Entrada manual" iniciam o recebimento já vinculado ao pedido. A nota fiscal guarda o pedido (`received_invoices.acquisition_need_id`), a alocação abate esse pedido com preferência e a lista de notas recebidas mostra o processo vinculado. Backend: migração `0010_invoice_acquisition_need`, `need_id` no recebimento e `prefer_need_id` na alocação. Plano: `planos/2026-10-16-associar-nf-a-demanda-pedido.md`.

### Adicionado — agrupar itens iguais na listagem
- A listagem de itens ganha o botão "Agrupar iguais": na visão agrupada, itens com o mesmo tipo, nome, marca e modelo viram um card único com a quantidade de unidades e o saldo somado, útil para permanentes que geram um registro por peça. Clicar no grupo busca pelo nome e volta à visão detalhada; seleção e impressão de etiquetas por unidade seguem na visão padrão. Somente frontend, agrupamento no cliente. Plano: `planos/2026-10-16-listagem-agrupar-itens-iguais.md`.

## [2026-10-13]

### Alterado — paiol cadastra item novo no recebimento por nota fiscal
- A role `inventario-paiol` passa a incluir `inventory:item:create` no catálogo (`register_inventory_permissions.py`). Sem ela, a opção "Não está no estoque: cadastrar item novo" não aparecia na conferência da nota fiscal.
- Impacto: o paiol também passa a ver "Novo item" na lista de itens e o cadastro rápido em "Receber material". Sem alteração de código do frontend, das rotas ou do banco do inventário.
- Produção: pendente anexar a permissão à role no `remobs-users`. Plano: `planos/2026-10-13-paiol-cadastra-item-na-nota-fiscal.md`.

## [2026-09-23]

### Publicado — tela de notas fiscais recebidas
- Produção: migração `0009_received_invoices` aplicada, backend na task definition `remobs-inventario-backend:21` (imagem `prod-2026-09-23-notas-recebidas`) e frontend no Amplify job `49` `SUCCEED`, bundle `index-Df0KDfMU.js`, cache PWA `v25`.
- Rollback: ECS de volta para `remobs-inventario-backend:20` e republicação do job 48 no Amplify; a tabela pode ficar.

### Adicionado — tela de notas fiscais recebidas
- Nova tela "Notas fiscais" (`/app/receipts/invoices`, grupo Estoque) lista as notas recebidas, da mais recente para a mais antiga, com busca por número, fornecedor, CNPJ ou chave de acesso. Cada nota mostra total, fornecedor, data, quem recebeu, local, unidades e se houve divergência; ao abrir, traz CNPJ, emissão, chave, observações, o botão "Baixar nota fiscal" e os itens recebidos, com link para a ficha de cada um.
- O cabeçalho conferido da nota passa a ser gravado ao registrar a entrada. A mesma nota não pode ser registrada duas vezes e, ao ler uma nota já recebida, a etapa Dados avisa quando e por quem ela entrou.
- O item ativo do menu passa a ser identificado por segmento de caminho.
- Backend: migração `0009_received_invoices` (com preenchimento das entradas por nota já feitas), rotas `GET /inventory/receipts/invoices` e `GET /inventory/receipts/invoices/{id}`, campo `already_received` na leitura e novos campos de cabeçalho na entrada. Cache PWA `remobs-inventario-v25`. Plano: `planos/2026-09-23-lista-notas-fiscais.md`.

### Publicado — unidade nova por peça e download da nota fiscal
- Produção: migração `0008_movement_invoice` aplicada, backend na task definition `remobs-inventario-backend:20` (imagem `prod-2026-09-23-nota-fiscal-unidades`) e frontend no Amplify job `48` `SUCCEED`, bundle `index-FYKvn8Jd.js`, cache PWA `v24`.
- Rollback: ECS de volta para `remobs-inventario-backend:19` e republicação do job 47 no Amplify; a coluna `invoice_id` pode ficar.

### Alterado — permanente vira unidade nova por peça e nota fiscal para baixar
- Na entrada de material (por nota fiscal ou manual), cada peça de um item permanente vira uma unidade nova, com número patrimonial e etiqueta próprios e o mesmo cadastro (nome, categoria, marca, modelo, unidade e descrição) do item informado, que não recebe saldo. Um permanente cadastrado e ainda sem movimento nem saldo é usado como a primeira peça.
- No recebimento por nota, o item permanente mostra quantas unidades serão criadas, a foto vai para cada unidade nova e as etiquetas impressas são as das unidades.
- A nota fiscal fica guardada no S3 (`inventario-remobs`) e ligada a cada movimento de entrada. Ela pode ser baixada na conclusão do recebimento e pelo botão "Nota fiscal" no histórico do item.
- Backend: migração `0008_movement_invoice` (`stock_movements.invoice_id`), rotas `GET /inventory/receipts/invoices/{id}/files` e `GET /inventory/receipts/invoices/{id}/files/{file_id}/content`; a resposta da entrada passa a trazer `items` e aceita `invoice_number`. Cache PWA `remobs-inventario-v24`. Plano: `planos/2026-09-23-recebimento-nota-fiscal.md`.

### Publicado — recebimento de material por nota fiscal
- Produção: backend na task definition `remobs-inventario-backend:19` (imagem `prod-2026-09-23-nota-fiscal`) e frontend no Amplify job `47` `SUCCEED`, bundle `index-CQS0u9we.js`, cache PWA `v23`. Sem migração.
- IAM: role `remobs-inventario-invoice-reader` na conta de IA (`543483798724`), só com `bedrock:InvokeModel` no Qwen3-VL, e permissão de assumi-la na task role do backend. Leitura validada em produção por uma task avulsa.
- Rollback: ECS de volta para `remobs-inventario-backend:18` e republicação do job 46 no Amplify.

### Adicionado — recebimento de material por nota fiscal
- Nova tela "Receber por nota fiscal" (`/app/receipts/invoice`), em quatro etapas: envio da nota (foto pela câmera, várias páginas ou PDF), conferência dos dados lidos (fornecedor, CNPJ, número, série, emissão e total, com destaque para leitura incerta), conferência item a item e revisão.
- Em cada item, o sistema mostra a linha lida da nota e sugere o item do estoque. O usuário confirma a sugestão, busca outro item ou cadastra um novo já preenchido com os dados da nota, ajusta a quantidade recebida e pode tirar foto do material (opcional). "Item não veio" registra a falta.
- Quantidade diferente da nota e itens que não vieram entram como divergências no texto da entrada. A nota fica guardada e ligada à entrada. No desktop, a nota aparece ao lado da conferência.
- O código do produto do fornecedor é memorizado: na próxima nota do mesmo CNPJ, o item já vinculado aparece primeiro.
- Backend: `POST /inventory/receipts/invoice/read` (leitura pelo modelo de visão `qwen.qwen3-vl-235b-a22b` no Amazon Bedrock da conta de IA, via role entre contas) e `POST /inventory/receipts/photos` (foto do recebimento, só imagem, com as permissões de recebimento). A entrada aceita `invoice_id`, `supplier_cnpj` e `supplier_code` por linha. Novas dependências `pypdfium2` e `Pillow`; novas variáveis `REMOBS_INVOICE_AI_MODEL_ID`, `REMOBS_INVOICE_AI_REGION` e `REMOBS_INVOICE_AI_ROLE_ARN`. Sem migração. Cache PWA `remobs-inventario-v23`. Plano: `planos/2026-09-23-recebimento-nota-fiscal.md`.

### Publicado — folha A4 de etiquetas e QR Code na lista de itens
- Produção: somente frontend, Amplify job `46` `SUCCEED`, bundle `index-C0ffVh9a.js`, cache PWA `v22`. Backend e banco sem alteração. Rollback: republicar o job 45 no Amplify.

### Adicionado — folha A4 de etiquetas e QR Code na lista de itens
- A lista de itens mostra o QR Code e o número patrimonial de cada item.
- Na lista, os itens podem ser selecionados um a um ou todos os visíveis (respeitando busca e filtro), e o botão "Imprimir etiquetas" gera uma folha A4 com 27 etiquetas de 62 × 29 mm por página (3 × 9), com linha de corte tracejada.
- A etiqueta individual do detalhe do item passa a usar o mesmo módulo de impressão. Somente frontend, sem migração. Cache PWA `remobs-inventario-v22`. Plano: `planos/2026-09-23-etiquetas-lote-qr-lista.md`.

### Publicado — número patrimonial e QR Code do item
- Produção: migração `0007_item_patrimony_unique` aplicada (831 itens numerados de `REM-000001` a `REM-000831`, sem duplicados), backend na task definition `remobs-inventario-backend:18` e frontend no Amplify job `45` `SUCCEED`, bundle `index-DYl9f8kD.js`, cache PWA `v21`.
- Rollback: ECS de volta para `remobs-inventario-backend:17` e republicação do job 44 no Amplify; os números gerados permanecem.

### Adicionado — número patrimonial e QR Code do item
- Todo item passa a ter número patrimonial único. O cadastro gera `REM-000001`, `REM-000002`… quando o número não é informado; um item com plaqueta existente pode usar o número dela. Número repetido é recusado e o prefixo `REM-` fica reservado ao sistema.
- O número não pode ser alterado depois do cadastro.
- O detalhe do item mostra o QR Code do patrimônio, com impressão da etiqueta de 62 × 29 mm e download do PNG. O QR abre a ficha do item pelo link `/app/p/<número>`.
- Solicitar retirada ganha o botão "Escanear QR Code", com leitura contínua: cada etiqueta lida entra na lista, consumível repetido soma 1 à quantidade e permanente não é duplicado. Etiqueta danificada pode ter o número digitado.
- Migração `0007_item_patrimony_unique`: preenche o patrimônio dos itens existentes sem número, pela ordem de cadastro, e cria índice único. Cache PWA `remobs-inventario-v21`. Plano: `planos/2026-09-23-patrimonio-qr-code-item.md`.

### Publicado — QR Code da devolução
- Produção: somente frontend, Amplify job `44` `SUCCEED`, bundle `index-BxLO3gZC.js`, cache PWA `v20`. Backend e banco sem alteração. Rollback: republicar o job 43 no Amplify.

### Adicionado — QR Code da devolução
- Cada devolução pendente gera um QR Code próprio e o código curto `DEV-XXXXXXXX`, exibidos ao solicitante no pedido, com tela cheia, cópia do código e download PNG.
- O responsável pelo paiol lê o QR na tela Escanear (ou digita o código `DEV-`) e abre o pedido com a devolução destacada, pronta para aceitar ou recusar. As permissões de decisão não mudam.
- Somente frontend, sem migração nem mudança de contrato. Cache PWA `remobs-inventario-v20`. Plano: `planos/2026-09-23-qr-code-devolucao.md`.

### Publicado — leitura pela câmera no iPhone
- Produção: somente frontend, Amplify jobs `42` e `43` `SUCCEED`, bundle `index-B93GDWZf.js`, cache PWA `v19`. Backend e banco sem alteração.
- Regra de reescrita SPA do Amplify ajustada para incluir `wasm` entre as extensões servidas como arquivo; antes, o `.wasm` do leitor era trocado pelo `index.html`. O job `43` republicou o mesmo pacote para limpar o cache da CDN.
- Verificado em produção: `.wasm` servido como `application/wasm` e QR Code da retirada decodificado pelo leitor zxing-wasm em navegador sem API nativa.
- Rollback: republicar o job 41 no Amplify; a regra com `wasm` pode permanecer.

### Corrigido — leitura pela câmera no iPhone
- A tela Escanear passa a ler QR Code e códigos de barras pela câmera no iPhone (Safari e Chrome) e no Chrome desktop do Windows, que não têm a API nativa `BarcodeDetector`. Nesses navegadores, o leitor zxing-wasm é carregado sob demanda do próprio app, sem CDN externa; onde há API nativa, nada muda.
- A câmera é liberada ao sair da tela antes de a permissão ser concedida, e leituras sobrepostas são evitadas.
- Nova dependência de frontend `barcode-detector`. Sem mudança no backend. Cache PWA `remobs-inventario-v19`. Plano: `planos/2026-09-23-leitor-camera-iphone.md`.

### Publicado — leitura do QR Code da retirada
- Produção: somente frontend, Amplify job `41` `SUCCEED`, bundle `index-DReM2KDq.js`, cache PWA `v18`. Backend e banco sem alteração. Rollback: republicar o job 40 no Amplify.

### Corrigido — leitura do QR Code da retirada na tela Escanear
- Ler o QR Code da retirada na tela Escanear abre diretamente o pedido, já na etapa em que ele se encontra (aprovação, entrega, devolução ou baixa). Antes, o id do pedido era tratado como id de material e abria uma ficha inexistente.
- O código curto `RET-XXXXXXXX` digitado também abre o pedido correspondente, entre as retiradas visíveis ao usuário; sem correspondência, a tela avisa.
- Somente frontend, sem mudança no backend. Cache PWA `remobs-inventario-v18`. Plano: `planos/2026-09-23-escanear-qr-retirada.md`.

### Publicado — QR Code da retirada
- Produção: somente frontend, Amplify job `40` `SUCCEED`, bundle `index-BVLoAyPa.js`, cache PWA `v17`. Backend e banco sem alteração. Rollback: republicar o job 39 no Amplify.

### Adicionado — QR Code da retirada
- Ao solicitar uma retirada, o usuário é levado ao pedido criado, que mostra o QR Code e o código curto da retirada (`RET-` + 8 primeiros caracteres do id) enquanto o pedido aguarda aprovação ou entrega. O QR abre o próprio pedido, agilizando a conferência no paiol. Há tela cheia para leitura, cópia do código e download em PNG. Funciona em desktop e mobile.
- Nova dependência de frontend `qrcode.react`. Sem mudança no backend nem migração. Plano: `planos/2026-09-23-qr-code-retirada.md`.
- Cache PWA `remobs-inventario-v17`.

### Corrigido — feedback nos diálogos de pedido
- Os diálogos de confirmação dos pedidos (solicitar retirada, aprovar, recusar, entregar, aceitar/recusar custódia, devolução e baixa) mostram carregamento no botão de confirmar enquanto a requisição está em andamento. Confirmar, Cancelar, o campo de motivo e o fechamento por clique fora ou Esc ficam bloqueados até a resposta, evitando envio duplicado e a impressão de que nada aconteceu.
- Mesmo comportamento em Aquisições (decisão, nova necessidade e gerar sugestões) e na Entrada de material (cadastro rápido e registrar entrada).
- Cache PWA `remobs-inventario-v16`.

### Publicado — admin executa todo o fluxo
- Produção: imagem `prod-2026-09-23-admin-fluxo`, task definition `remobs-inventario-backend:17` (`COMPLETED`), Amplify job `38` `SUCCEED`, cache PWA `v15`.

### Alterado — admin executa todo o fluxo
- O admin do inventário (`inventory:movement:approve` ou `*`) aprova, entrega, registra devolução ou baixa por qualquer pessoa e decide essas solicitações, inclusive nos próprios pedidos. Todas as etapas ficam no histórico com ator, papéis e motivo. Paiol comum continua sem decidir o próprio pedido.
- Cache PWA `remobs-inventario-v15`.

### Publicado — autoaprovação
- Produção: imagem `prod-2026-09-23-autoaprovacao`, task definition `remobs-inventario-backend:16` (`COMPLETED`), Amplify job `37` `SUCCEED`, cache PWA `v14`.

### Alterado — autoaprovação
- O admin do inventário (`inventory:movement:approve` ou `*`) pode aprovar ou recusar o próprio pedido de retirada. O histórico registra `withdrawal_self_approved` ou `withdrawal_self_rejected` com ator, papéis e motivo. Paiol comum continua sem decidir o próprio pedido, e a entrega do próprio pedido segue bloqueada.
- Lista e detalhe de pedidos explicam por que o botão de aprovar não aparece.
- Cache PWA `remobs-inventario-v14`.

### Corrigido
- Links diretos para rotas com id (`/app/withdrawals/<id>`, `/app/inventory/<id>` e outras) davam 404. A regra de reescrita do Amplify passou a mandar todo caminho sem extensão de arquivo para `/index.html` com status 200. Sem mudança de código. Plano: `planos/2026-09-23-reescrita-spa-amplify.md`.

### Publicado
- Produção: imagem `prod-2026-09-23-admin-aprova`, task definition `remobs-inventario-backend:15` (`COMPLETED`), Amplify job `36` `SUCCEED`, cache PWA `v13`. Sem migração de banco.

### Alterado
- O admin do inventário (`inventory:movement:approve`) passa a ver todos os pedidos de retirada e a aprovar ou recusar, inclusive por linha. Entrega e decisão de devolução e baixa continuam só com o paiol, e ninguém decide o próprio pedido. Sem permissão nova no `remobs-users`. Plano: `planos/2026-09-23-admin-aprova-pedidos.md`.
- Cache PWA `remobs-inventario-v13`.

## [2026-09-22] — Redesenho por fluxos

### Publicado
- Produção: banco migrado para `0006_acquisition_needs`, imagem `prod-2026-09-22-fluxos`, task definition `remobs-inventario-backend:14` (`COMPLETED`), Amplify job `35` `SUCCEED` com cache PWA `v12`. Inclui o fluxo do paiol, antes sem deploy. Detalhes e rollback em `planos/2026-09-22-redesenho-telas-por-fluxos.md`.

### Alterado
- Etapa 1: menu agrupado por intenção (Operação, Estoque, Campo, Administração), barra inferior mobile com Início, Pedidos, Itens e Menu, e Início por perfil: ações do dia, material com o usuário, pedidos em andamento e filas do paiol. Indicadores gerais ficam só para quem lê estoque.
- Etapa 2: “Operação” virou “Pedidos”, com abas por fila (Aprovar, Entregar, Devoluções, Meus pedidos, Comigo, Todos). O paiol aprova por material: pode liberar quantidade menor ou recusar uma linha (quantidade 0), e a diferença volta ao disponível. Se todas as linhas forem zeradas, o pedido fica recusado. A entrega ignora linhas recusadas e o pedido fecha quando as demais fecham. A lista de pedidos passa a trazer devoluções e baixas pendentes.
- Etapa 3: o pedido tem finalidade (consumo, empréstimo ou plataforma). Empréstimo exige data de devolução que não esteja no passado; plataforma exige destino. Pedidos, detalhe e Início mostram a finalidade e marcam empréstimo vencido, e o paiol vê a fila “Empréstimos vencidos”. Migração `0005_withdrawal_purpose` adiciona `purpose` (padrão `consumo`), `due_date` e `platform_id` em `withdrawal_orders`.
- Etapa 4: entrada de material como fluxo próprio. `POST /inventory/receipts` recebe origem (compra, doação ou transferência), documento, local e linhas; soma ao saldo, grava movimento `entrada` concluído por material, reavalia o alerta de mínimo e registra `receipt_registered` no histórico do item. Autorizado para quem tem `inventory:item:update` ou `inventory:withdrawal:deliver` (paiol), sem permissão nova. A tela “Receber material” (`/app/receipts/new`) permite cadastrar um material novo sem sair da entrada, para quem tem `inventory:item:create`.
- Etapa 5: necessidades de aquisição (`acquisition_needs`, migração `0006_acquisition_needs`). Saldo abaixo do mínimo nacional abre uma sugestão até o estoque ideal, sem duplicar enquanto houver uma aberta. Etapas: sugerida → aprovada → em compra → atendida, ou cancelada; a entrada abate primeiro o que está em compra e fecha a necessidade quando completa. API em `/inventory/acquisitions` (lista com `inventory:item:read`; criar, varrer e mudar etapa com `inventory:movement:approve`, sem permissão nova), com auditoria em cada mudança. Tela “Aquisições” com abas por etapa.
- Etapa 6: leitor de etiquetas em `/app/scan` (aba “Escanear” no mobile). Usa a câmera pela API nativa `BarcodeDetector` quando o navegador tem (QR, Code 128/39, EAN); sem ela, o código é digitado. Link ou id do item abre a ficha direto; patrimônio ou série exatos também; vários resultados viram lista. A busca `GET /inventory/items?q=` passa a procurar também em patrimônio e número de série.

## [2026-09-22]

### Adicionado
- Pedido de retirada com uma ou mais linhas, reserva na solicitação, aprovação e entrega pelo perfil paiol, devolução e baixa de consumo com aceite ou recusa.
- Histórico auditável do pedido e do item, com ator, papel e motivo.
- Permissões novas e role `paiol` no script de registro, sem conceder decisão de paiol à role `admin-inventario`.
- Telas de solicitação em lista, fila do paiol e detalhe com devolução, baixa e linha do tempo.
- Cache PWA `remobs-inventario-v12`.
- Proposta de redesenho das telas mobile e desktop orientada a fluxos (entrada, retirada e empréstimo, devolução, aquisição), com mapa de jornadas e mudanças de backend necessárias: `planos/2026-09-22-redesenho-telas-por-fluxos.md`.

### Documentado
- O fluxo antigo de saída unitária permanece para pedidos já pendentes.
- A reserva ocorre na solicitação, para dois pedidos não consumirem o mesmo saldo. A aprovação mantém a reserva; a recusa libera; a entrega baixa o saldo e cria a posse.
- Plano de correção: `planos/2026-09-22-fluxo-retirada-paiol-devolucao-baixa.md`.
- Plano de implementação, commits, deploy e roteiro de teste: `planos/2026-09-22-implementacao-retirada-paiol.md`.
- Deploy da API e do frontend de inventário ainda não executado.
- No controle de usuários, os papéis do inventário passaram a usar o prefixo `inventario`: `admin-inventario` virou `inventario-admin` (id 24) e `paiol` virou `inventario-paiol` (id 31). O papel `inventario-usuario` (id 32) foi criado para consulta e solicitação, ainda sem usuário associado. `foloni` permanece em `inventario-admin` e `inventario-paiol`.

## [2026-08-12]

### Publicado
- Deploy em produção da correção da origem na saída e do reparo de saldos; cache PWA `remobs-inventario-v11`.
- Backend: imagem ECR `prod-2026-08-12-origem-saida`, task definition `remobs-inventario-backend:13`, rollout `COMPLETED`.
- Frontend Amplify app `d1oidnxd2f4saq`, branch `prod`, job `34` `SUCCEED`.
- Plano de deploy: `planos/2026-08-12-deploy-origem-saida-sem-saldo.md`.

### Corrigido
- Solicitar saída passa a pré-preencher Origem com o **Local** do item mesmo quando não há linha de saldo (`stock_balances` vazio), usando a lista de Locais cadastrados.
- Cadastro de item sempre cria saldo no local (quantidade 0 quando a inicial é 0); edição de local cria saldo no novo local se ainda não existir.
- Causa em produção: ADCP `bfdf5c9c-d282-4293-85be-b43575dd19e8` está em Paiol PNBOIA, mas sem saldo — a origem ficava em branco.
- Plano: `planos/2026-08-12-correcao-origem-saida-sem-saldo.md`.

### Operação em produção
- Reparo de **61** permanentes ativos sem `stock_balances`: criado saldo quantidade 1 no local atual (em geral Paiol PNBOIA).
- Inclui o ADCP Nortek Signature 500 (`bfdf5c9c-d282-4293-85be-b43575dd19e8`).
- Script: `backend/scripts/repair_missing_stock_balances.py`.

### Documentado
- Avaliação de chaves primárias: manter UUID v4 nas entidades de inventário; não migrar para inteiro sequencial.
- Motivo: PWA/sync offline, dados e arquivos já em produção, e identificadores humanos já existentes (série, patrimônio, código do casco).
- Plano: `planos/2026-08-12-avaliacao-uuid-vs-int-sequencial.md`.

### Publicado
- Deploy em produção (ECS + Amplify) das entregas de Locais, origem na saída e visualização de imagem; cache PWA `remobs-inventario-v10`.
- Backend: imagem ECR `prod-2026-08-12-locais-saida`, task definition `remobs-inventario-backend:12`, rollout `COMPLETED`.
- Frontend Amplify app `d1oidnxd2f4saq`, branch `prod`, job `33` `SUCCEED` (inclui fallbacks SPA de `/app/locations`).
- Permissões `location:read|create|update|delete` criadas e anexadas à role `admin-inventario` (catálogo inventário 25/25).
- Plano de deploy: `planos/2026-08-12-deploy-locais-saida-producao.md`.

### Corrigido
- No detalhe do item, fotos anexadas passam a abrir em Dialog para visualização (clique na miniatura ou botão Visualizar), sem forçar download.
- Botão Baixar permanece apenas para documentos (não-imagem).
- Plano: `planos/2026-08-12-visualizar-imagem-item-sem-download.md`.
- Solicitar saída pré-preenche **Origem** com o local atual do item (`current_location_id`) quando houver saldo disponível nesse local; ao vir do detalhe, não reutiliza origem de outro item no rascunho.
- Plano: `planos/2026-08-12-preencher-origem-saida-local-item.md`.

### Adicionado
- CRUD de Locais (`/locations`) com listagem, cadastro, edição e inativação (`is_active=false`), auditoria e permissões `location:read|create|update|delete`.
- Menu **Locais** no frontend; autocomplete de destino (e origem por saldos) na solicitação de saída, enviando `to_location_id` quando o local existir.
- Campo **Local** no cadastro de itens passa a sugerir a partir da lista de Locais.
- Plano: `planos/2026-08-12-crud-locais-autocomplete-saida.md`.

## [2026-08-06]

### Corrigido
- Edição de item (`PATCH /inventory/items/{id}`) retornava **500** em produção por `sqlalchemy.exc.MissingGreenlet` ao serializar `updated_at` expirado após update assíncrono.
- `update_item` agora faz `flush` + `refresh` antes de `serialize_item`/auditoria; teste de regressão `test_updates_inventory_item_without_missing_greenlet`.
- Plano: `planos/2026-08-06-correcao-edit-item-missing-greenlet.md`.

### Publicado
- Backend ECS: imagem ECR `prod-2026-08-06-fix-edit-item`, task definition `remobs-inventario-backend:11`, rollout `COMPLETED` (1/1).
- Plano de deploy: `planos/2026-08-06-deploy-fix-edit-item-missing-greenlet.md`.

### Operação em produção
- Soft-delete de **533** componentes permanentes fora da allowlist (ACDC, LANTERNA, PAINEL SOLAR, ESTAÇÃO METEOROLÓGICA, PLUVIOMETRO, ANEMOMETRO).
- Permaneceram **31** permanentes ativos: 16 painéis solares, 6 lanternas, 3 anemômetros, 3 estações meteorológicas, 3 pluviômetros (nenhum ACDC cadastrado).
- Script: `backend/scripts/cleanup_permanent_items_allowlist.py`; plano: `planos/2026-08-06-apagar-permanentes-fora-lista-producao.md`.
- Consumíveis não foram alterados; exclusão foi soft-delete com auditoria.
- Restore de **11** itens ADCP soft-deletados (`is_active=true`, `deleted_at=null`) via `backend/scripts/restore_soft_deleted_adcp.py`; permanentes ativos após restore: **42**.
- Restore de **3** itens `Unidade de Comando` (MessenOcean UCMO) via `backend/scripts/restore_soft_deleted_by_name.py`; permanentes ativos após restore: **45**.

### Publicado
- Backend ECS: imagem ECR `prod-2026-08-06-crud-permissions`, task definition `remobs-inventario-backend:10`, rollout `COMPLETED`.
- Frontend Amplify app `d1oidnxd2f4saq`, branch `prod`, job `31` `SUCCEED`; cache PWA `remobs-inventario-v8`.
- Plano de deploy: `planos/2026-08-06-deploy-crud-completo-permissoes.md`.

### Adicionado
- CRUD completo de cadastros no inventário: edição de itens, plataformas e sensores; exclusão de sensores e checklists; botões Editar/Excluir nos detalhes e listagens com gate de permissão.
- Permissões granulares novas: `platform:create|delete`, `sensor:create|delete`, `checklist:read|create|update|delete` (além das existentes), com compatibilidade legada no backend (`*:update` / `checklist:submit` ainda autorizam create/delete/list por uma versão).
- Endpoint `DELETE /sensors/{id}` (soft delete + auditoria) e `DELETE /checklists/{id}` (hard delete com reason e auditoria, inclusive submitted).
- Rotas frontend de edição: `/inventory/:id/edit`, `/platforms/:id/edit`, `/sensors/:id/edit`.
- Script `register_inventory_permissions.py` atualizado para registrar o catálogo completo e anexar à role `admin-inventario` (merge com permissões já existentes da role).
- Em produção (`remobs_users`): 8 permissões novas criadas e anexadas à role `admin-inventario` (id 24); catálogo inventário 21/21 na role.
- Plano `planos/2026-08-06-crud-completo-permissoes-cadastros.md`.

### Adicionado
- Feedback visual global com Snackbar (`SnackbarProvider`) para ações mutáveis: anexar/baixar/remover arquivo, cadastros, exclusões, aprovação de movimentações, checklist, sync e inconsistência de sensor.
- Autocomplete rápido nos campos Nome, Marca, Modelo, Categoria e Local do cadastro de itens (`InventoryFormPage`), com sugestão a partir de 1 letra.
- Endpoint `GET /inventory/items/suggestions?field=name|brand|model|category_name|location_name&q=...&limit=20` com valores distintos por prefixo (case-insensitive), itens/categorias/locais ativos e limite baixo para baixa latência.
- Índices em `inventory_items.brand` e `inventory_items.model` (migração `0003_item_brand_model_idx`).
- Plano `planos/2026-08-06-autocomplete-campos-cadastro-itens.md`.

### Corrigido
- Upload de arquivos e imagens no detalhe do item de inventário, que existia apenas como botões estáticos sem backend nem integração.

### Adicionado
- Endpoints de anexos por item: `GET/POST /inventory/items/{id}/files`, `GET .../files/{entity_file_id}/content` e `DELETE .../files/{entity_file_id}`.
- Serviço de armazenamento local configurável (`REMOBS_STORAGE_LOCAL_PATH`, limite `REMOBS_STORAGE_MAX_BYTES`) com validação de papel (`foto`/`documento`), MIME e tamanho.
- UI de anexos no `InventoryDetailPage`: enviar foto/documento, listar, pré-visualizar imagens autenticadas, baixar e remover (soft delete com auditoria).
- Plano `planos/2026-08-06-correcao-upload-arquivos-imagens.md` e testes de contrato backend/frontend.
- Storage S3 no backend (`REMOBS_STORAGE_BACKEND=s3`) com bucket `inventario-remobs` (região `sa-east-1`, prefixo `remobs-inventario/`), dependência `boto3` e script `backend/scripts/provision_inventario_s3_bucket.py`.
- Role IAM `remobs-inventario-backend-task-role` com permissão de leitura/escrita/exclusão no prefixo do bucket; script de task definition atualizado para injetar envs S3 e `taskRoleArn`.
- Plano `planos/2026-08-06-bucket-s3-inventario-remobs.md`.

### Publicado
- Frontend Amplify app `d1oidnxd2f4saq`, branch `prod`, job `30` `SUCCEED` com feedback Snackbar nas ações; cache PWA `remobs-inventario-v7`.
- Plano de deploy: `planos/2026-08-06-deploy-feedback-snackbar.md`.
- Backend em produção: imagem ECR `prod-2026-08-06-autocomplete`, task definition `remobs-inventario-backend:9`, migração `0003_item_brand_model_idx`, serviço ECS estável com autocomplete de cadastro.
- Frontend Amplify job `29` `SUCCEED` (autocomplete); cache PWA `remobs-inventario-v6`.
- Plano de deploy: `planos/2026-08-06-deploy-autocomplete-cadastro-itens.md`.
- Backend em produção (upload S3 anterior): imagem ECR `prod-2026-08-06-s3-files`, task definition `remobs-inventario-backend:8` com `taskRoleArn` e storage S3 no bucket `inventario-remobs` (prefixo `remobs-inventario/`).
- Frontend Amplify job `28` `SUCCEED` (upload); plano `planos/2026-08-06-deploy-upload-s3-producao.md`.

## [2026-08-04]

### Adicionado
- Exclusão na listagem de inventário (`InventoryListPage`) com botão por item, confirmação e permissão `inventory:item:delete`, usando o endpoint já existente `DELETE /inventory/items/{id}`.
- Exclusão na listagem de plataformas (`PlatformsPage`) com botão por plataforma, confirmação e permissão `platform:update`.
- Endpoint `DELETE /platforms/{platform_id}` no backend, com soft delete (`deleted_at`), auditoria e motivo obrigatório.
- Métodos `deleteItem` e `deletePlatform` no serviço frontend `inventoryService`.
- Role `admin-inventario` criado em produção no controle de usuários REMOBS (`api-controle-usuarios.remobs.com.br` / banco `remobs_users`), com as 13 permissões do inventário: `inventory:item:read|create|update|delete`, `inventory:movement:request|approve`, `platform:read|update`, `sensor:read|update`, `checklist:submit`, `audit:log:read` e `sync:write`.
- Registro operacional em `planos/2026-08-04-criar-role-admin-inventario-producao.md` e `planos/2026-08-04-exclusao-listas-itens-plataformas.md`.

### Adicionado
- Importação de plataformas a partir da API de boias PNBOIA (`/v1/info/available_buoys`), com metadados (`buoy_id`, local, coordenadas, modo, tipo, endpoint) e marcador de origem `remobs-import:pnboia-buoy:{id}`.
- Serviço `backend/app/services/pnboia_platforms.py` e script `backend/scripts/import_pnboia_platforms.py` para sincronização idempotente.
- Filtro `active_only` em `GET /platforms` (padrão `true`) e switch “Somente ativas” na listagem de plataformas (padrão ligado).
- Enriquecimento via `/v1/info/metadata`: fabricante/modelo real da boia, casco (`hulls`), sistemas (Fundeio, Estrutura, Aquisição, Histórico) e sensores vinculados (`sensors` + `sensor_installations`), a partir de atributos de sensores e parâmetros da API.

### Publicado
- Backend em produção: imagem ECR `prod-2026-08-04-delete-lists`, task definition `remobs-inventario-backend:6`, serviço ECS `remobs-inventario-backend` no cluster `remobs-inventario-cluster` (profile `aws-remobs`, região `sa-east-1`).
- Frontend em produção no Amplify app `d1oidnxd2f4saq`, branch `prod`, job `25` com status `SUCCEED`; cache do service worker atualizado para `remobs-inventario-v3`.
- Carga em produção de 45 boias PNBOIA (8 ativas e 37 inativas) no banco `remobs_inventario`.
- Backend atualizado para task definition `remobs-inventario-backend:7` (imagem `prod-2026-08-04-pnboia-platforms`) e frontend Amplify job `26` SUCCEED com cache PWA `remobs-inventario-v4`.

## [2026-06-17]

### Corrigido
- Correção da listagem de inventário (`GET /inventory/items`), que excedia o tempo limite em produção após a carga das planilhas. A serialização passou a carregar categorias, locais e saldos em lote (`serialize_items_bulk`), eliminando o padrão N+1 que gerava milhares de consultas sequenciais ao RDS para 728 itens.

### Adicionado
- Script `backend/scripts/check_production_readonly.py` para validação somente leitura da produção, autenticando e contando os registros por endpoint sem registrar token ou credenciais.
- Componente `LoadingState` e feedback visual de carregamento em todas as telas que buscam dados (inventário, plataformas, sensores, operação, alertas, checklists, dashboard, sincronização, solicitação de saída e telas de detalhe), com spinner centralizado, mensagem e layout responsivo para telas pequenas.
- Indicador de progresso nos botões de envio dos formulários de item, sensor, plataforma e checklist, evitando envios duplicados durante a gravação.

### Corrigido
- Correção dos estados vazios das listas, que apareciam momentaneamente ("Nenhum item encontrado") enquanto os dados ainda estavam sendo carregados. Agora só são exibidos após o término do carregamento.

### Publicado
- Publicação do backend corrigido em produção: imagem `prod-2026-06-17-listagem` no ECR, revisão `remobs-inventario-backend:5` (a partir da `:4`, preservando variáveis e SSL do RDS) e atualização do serviço ECS `remobs-inventario-backend` no cluster `remobs-inventario-cluster`, com o profile AWS `aws-remobs` na região `sa-east-1`.
- Republicação do frontend no AWS Amplify de produção, branch `prod`, usando o profile AWS `aws-remobs`.
- Publicação do frontend com o feedback de carregamento no AWS Amplify de produção, branch `prod`, usando o profile AWS `aws-remobs`.

### Validado
- Em produção, `GET /inventory/items` voltou a responder (729 itens em regime estável de cerca de 1 segundo, ante o timeout anterior superior a 60 segundos), com os demais endpoints mantendo resposta 200.

## [2026-06-15]

### Adicionado
- Checklist de campo detalhado no frontend, com seções para operação, condições ambientais, equipe, embarcações, fotografias obrigatórias, inspeção técnica, problemas, solução e pós-campo.
- Exibição agrupada das respostas do checklist na tela de detalhe, com rótulos legíveis e valores booleanos apresentados como `Sim` ou `Não`.
- Teste automatizado para validar o preenchimento do checklist de campo detalhado e o payload enviado ao serviço de checklists.
- Fallbacks estáticos do SPA para as rotas diretas de cadastro de plataformas, cadastro de sensores, lista de checklists e novo checklist.
- Scripts operacionais para gerar e executar carga idempotente dos dados das planilhas em produção.

### Corrigido
- Correção do acesso direto em produção às rotas `/app/platforms/new/`, `/app/sensors/new/`, `/app/checklists/` e `/app/checklists/new/` no AWS Amplify.
- Correção do cache do PWA para forçar troca de versão do service worker e limpar caches antigos após novo deploy.
- Correção do dashboard operacional para consultar checklists e exibir indicadores de checklists registrados e enviados.
- Correção do dashboard operacional para carregar indicadores por resumo agregado no backend, evitando depender da listagem completa de itens após a carga das planilhas.

### Publicado
- Publicação manual do frontend atualizado no AWS Amplify de produção, branch `prod`, com o job `18`, usando o profile AWS `aws-remobs`.
- Republicação manual da correção de cache do PWA no AWS Amplify de produção, branch `prod`, com o job `19`, usando o profile AWS `aws-remobs`.
- Publicação manual da correção do dashboard de checklists no AWS Amplify de produção, branch `prod`, com o job `20`, usando o profile AWS `aws-remobs`.
- Carga em produção dos dados possíveis das planilhas, adicionando 728 itens de inventário, 113 plataformas, 218 sensores e 12 checklists.
- Integração da branch de trabalho na `main` e validação read-only das contagens do dashboard em produção.

### Analisado
- Análise das planilhas em `docs/` para identificar oportunidades de evolução do sistema de inventário, incluindo importação assistida de itens, estações, pendências, checklists de campo, ferramentas e catálogos auxiliares.

### Observado
- Foram registradas lacunas de saneamento nos dados das planilhas, incluindo quantidades ausentes no paiol, baixa cobertura de condição e movimentação no inventário de laboratório, duplicidades de série/TAG, contatos pouco estruturados e fórmulas de pendências que retornam erro quando lidas como valor calculado.

## [2026-06-09]

### Adicionado
- Formulários no frontend para cadastrar plataformas e sensores, com envio para os endpoints operacionais existentes.
- Botões de ação nas páginas de plataformas e sensores para usuários com permissões `platform:update` e `sensor:update`.
- Testes automatizados para validar a presença das ações de cadastro e o uso dos endpoints `POST /platforms` e `POST /sensors`.

### Corrigido
- Correção da ausência do fluxo de cadastro de plataformas e sensores no frontend.

### Publicado
- Publicação manual do frontend atualizado no AWS Amplify de produção, branch `prod`, usando o perfil AWS `aws-remobs`.

## [2026-06-08]

### Adicionado
- Backend FastAPI em `backend/`, com configuração por variáveis `REMOBS_*`, CORS, healthcheck, erro padronizado, SQLAlchemy assíncrono, autenticação JWT local compatível com `remobs-users` e autorização por permissões.
- Modelos, schemas, serviços e rotas iniciais para inventário, saldos, movimentações, auditoria, alertas, plataformas, sensores, arquivos/metadados e sincronização offline.
- Migração Alembic inicial para criação das tabelas principais no banco PostgreSQL dedicado, usando o schema padrão `public`, sem execução automática no RDS.
- Script auxiliar para registrar permissões do inventário no backend de usuários.
- Frontend React + TypeScript + Material UI em `frontend/`, com PWA básico, login integrado ao backend de usuários, rotas protegidas, layout mobile-first, navegação por permissão, inventário, movimentações, alertas, plataformas, sensores, checklists e sincronização.
- Ambiente de produção do frontend configurado para usar o autenticador em `https://api-controle-usuarios.remobs.com.br`.
- Testes automatizados de backend para JWT, permissões, inventário, movimentações e auditoria.
- Teste automatizado de frontend para navegação por permissão.
- Testes automatizados de frontend para configuração das APIs e resolução da URL completa do login.
- Plano de produção AWS para ECS/Fargate, ECR, Amplify, banco dedicado no RDS existente, load balancer já implementado e DNS `inventario.remobs.com.br`.
- Dockerfile e `.dockerignore` do backend para publicação em ECS/Fargate.
- Build spec `amplify.yml` para deploy do frontend no AWS Amplify usando o diretório `frontend/`.
- Configuração de produção do frontend para apontar a API de inventário para `https://api-inventario.remobs.com.br`.
- Recursos AWS iniciais de produção: repositório ECR `remobs-inventario-backend`, imagem publicada com tags `prod-2026-06-08-inicial` e `latest`, security group da task, target group, log group, certificado ACM validado e regra HTTPS no load balancer existente.
- Scripts de provisionamento do banco dedicado do inventário a partir das configurações existentes do ECS, sem imprimir segredos.
- Provisionamento do banco dedicado `remobs_inventario` no RDS existente e do usuário `remobs_inventario_app`, validado por conexão real e criação/remoção de tabela de teste.
- Nova imagem `prod-2026-06-08-banco` publicada no ECR e task definition `remobs-inventario-backend:2` registrado com `REMOBS_DATABASE_SSL=require`.
- Serviço ECS/Fargate `remobs-inventario-backend` criado no cluster existente, com target group saudável no load balancer compartilhado.
- Registros DNS públicos criados para `api-inventario.remobs.com.br` e `inventario.remobs.com.br`.
- App AWS Amplify `remobs-inventario-frontend` criado e publicado na branch `prod`.
- Script `backend/scripts/smoke_production.py` para validação autenticada de produção sem registrar token ou credenciais no código.
- Script `frontend/scripts/create-spa-fallbacks.mjs` para gerar fallbacks estáticos das rotas do SPA no artefato do Amplify.
- Contratos backend e telas frontend para checklists de campo, detalhe de plataforma, detalhe de sensor e resolução de conflitos offline.
- Dashboard operacional completo com indicadores de estoque crítico, plataformas, sensores, solicitações pendentes e sincronização.
- Inventário com busca, filtros rápidos, cadastro ampliado, detalhe técnico e histórico.
- Solicitação de saída com validação de estoque, seleção de origem, rascunho local e confirmação antes do envio.

### Alterado
- Atualização da configuração local do ecossistema para os caminhos reais disponíveis no ambiente de desenvolvimento atual.
- Atualização do `.gitignore` para ignorar artefatos Python e bancos SQLite locais de teste.
- Centralização da configuração de URLs das APIs do frontend, com normalização de barras finais e fallback seguro para o autenticador de produção.
- Configuração de fallback local para a API do inventário em `http://127.0.0.1:8000`, evitando chamadas acidentais à própria origem do Vite.
- Ajuste do plano de produção AWS para não criar schema dedicado, não criar novo load balancer, não criar novo RDS e restringir custos novos a ECS/Fargate, ECR e Amplify.
- Ajuste do backend e da migration inicial para usar banco PostgreSQL dedicado com schema padrão `public`, sem criação do schema `inventario`.
- Suporte do backend à variável `REMOBS_DATABASE_SSL=require` para conexão PostgreSQL criptografada em produção.
- Ajuste do `alembic.ini` para resolver caminhos a partir do próprio arquivo, permitindo execução local e no container.
- Publicação do backend em ECS usando o banco dedicado `remobs_inventario` e o usuário próprio `remobs_inventario_app`.
- Ajuste da tela de login para declarar autocomplete de usuário e senha.
- Remoção do planejamento de telas administrativas e de recuperação de senha da documentação operacional do inventário.

### Corrigido
- Correção do login do frontend para evitar chamadas para a própria origem do Vite, garantindo o uso de `https://api-controle-usuarios.remobs.com.br/auth/login`.
- Correção da URL padrão do cliente de inventário para impedir que rotas como `/inventory/items` sejam resolvidas em `http://127.0.0.1:5173`.
- Correção das rotas diretas do frontend no Amplify, incluindo `/login/`, `/app/home/` e `/app/inventory/`, por meio de fallbacks estáticos do SPA.
- Correção do `404` de favicon na aplicação publicada.

### Observado
- A regra temporária de acesso ao RDS pelo IP local foi removida ao final do provisionamento.
- A migration inicial foi executada no banco dedicado após autorização do usuário e validada pela presença das tabelas esperadas.
- O frontend publicado foi validado em navegador real nos viewports 360px, 390px, 430px e 1440px, sem erros ou warnings de console.
- O smoke test de produção validou login, `/users/me`, inventário, criação e remoção de item de teste, histórico, movimentação rejeitada, auditoria, alertas, plataformas, sensores e sync.

## [2026-06-03]

### Adicionado
- Download de todas as 25 telas do Google Stitch (mobile, desktop e assets) no diretório local `telas/` em formato HTML/SVG.
- Criação do arquivo de configurações reais `.config` e do modelo de referência `.config.example` com o mapeamento de caminhos do ecossistema REMOBS.
- Criação do arquivo de diretrizes operacionais `AGENTS.md` em português do Brasil, contendo as instruções do projeto, diretrizes Clean Code, padrões de desenvolvimento e uma tabela dinâmica referenciando todas as 25 telas locais com links clicáveis e seus Stitch IDs correspondentes.
- Geração das versões desktop de todas as 10 telas funcionais (Lista de Inventário, Dashboard, Login, Solicitar Saída, Detalhes do Sensor, Adicionar Item, Detalhes da Plataforma, Field Checklist, Offline Sync e Audit Logs) no projeto Stitch `15941217647782050586`, seguindo layouts responsivos com sidebars, grids de 12 colunas, visualização master-detail e tabelas de dados.
- Geração das 3 telas mobile restantes (Field Checklist Form, Offline Sync and Conflict Resolution, e Audit Logs) no projeto Stitch.
