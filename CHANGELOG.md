# Histórico de mudanças

## 1.5.1 — 29/11/2026

- O campo de texto do visualizador agora tem o **texto completo do terminal** (cada comando seguido da resposta), não só a resposta selecionada.
- **Enter** na árvore leva a esse campo, na linha do item: comando, primeira linha da resposta ou a linha escolhida. Antes o Enter não chegava à árvore dentro da janela.
- Respostas novas entram no fim do campo sem tirar o cursor do lugar onde você está lendo.

## 1.5.0 — 28/11/2026

Primeira versão publicada como **Terminal View** (TerminalViewNVDA).

- Visualizador em árvore de pedidos e respostas do terminal, aberto com NVDA+Alt+T no terminal em foco ou no último terminal usado.
- Atualização ao vivo: o pedido entra na árvore no Enter e as linhas da resposta conforme chegam, mesmo com o foco no visualizador.
- Cópia do item (comando, linha ou resposta), pesquisa (Ctrl+F, F3) e campo de texto com a resposta inteira.
- Tabelas reconhecidas na saída (bordas, ASCII, Markdown, colunas com traços e, de forma heurística, por espaços): linhas com o nome das colunas na árvore e visão em tabela HTML navegável (Ctrl+T).
- Som quando o terminal termina de responder: pela volta do prompt ou, em programas sem prompt como conversas com IA, por silêncio na tela.
- A leitura do terminal continua 100% nativa do NVDA, inclusive o autocompletar.
- Português do Brasil e inglês.

### Vindo do Terminal Acessível

As versões 0.1 a 0.5 foram testes internos com o nome Terminal Acessível (`terminalAcessivel`). Desinstale o antigo antes de instalar este.
