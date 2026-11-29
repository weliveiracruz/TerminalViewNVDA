# TerminalViewNVDA

Terminal View, complemento do NVDA.

Visualizador em árvore dos pedidos e respostas do terminal (NVDA+Alt+T), com pesquisa, cópia, tabelas navegáveis e som quando uma resposta demorada termina. A leitura nativa do terminal pelo NVDA não é alterada.

## Instalar

Baixe o arquivo `terminalViewNVDA-1.5.1.nvda-addon` na página de [Releases](https://github.com/weliveiracruz/TerminalViewNVDA/releases), abra-o com o NVDA em execução e confirme a instalação. Requer NVDA 2024.1 ou mais recente (declarado compatível até a série 2026.x).

O manual do usuário fica em `addon/doc/pt_BR/readme.md` e também no NVDA: Ferramentas → Loja de complementos → Terminal View → Ajuda.

## Como usar

Com um terminal em foco, **NVDA+Alt+T** abre o visualizador em árvore com os pedidos e as respostas do terminal. Dentro dele: Ctrl+C copia o item, Ctrl+F pesquisa, Ctrl+T mostra a resposta como tabela navegável e Esc fecha. Um som curto avisa quando uma resposta demorada termina, inclusive em conversas com IA no terminal.

## Vindo do "Terminal Acessível"

Este complemento se chamava Terminal Acessível (identificador `terminalAcessivel`). Como o identificador mudou para `terminalViewNVDA`, o NVDA trata os dois como complementos diferentes. Remova o antigo em Ferramentas → Loja de complementos → Complementos instalados, para os dois não disputarem o atalho NVDA+Alt+T. As configurações começam do padrão no nome novo.

## Estrutura

```
addon/
  manifest.ini
  doc/{pt_BR,en}/readme.md       manual (o build gera readme.html)
  locale/pt_BR/                  tradução (o build gera nvda.po e nvda.mo)
  globalPlugins/terminalViewNVDA/
    __init__.py                  GlobalPlugin: overlays que só observam, NVDA+Alt+T, atualização em segundo plano
    adapters.py                  leitura de texto por tipo de terminal
    viewer.py                    visualizador em árvore (wx.TreeCtrl), cópia, pesquisa, tabela
    settingsPanel.py             painel de configurações
    sounds/complete.wav          som de conclusão (gerado por tools/make_sounds.py)
    engine/                      núcleo em Python puro, sem NVDA (testável)
      tracker.py                 diff de capturas e segmentação em blocos pedido → resposta
      session.py                 histórico por terminal e avisos de mudança para o visualizador
      outline.py                 árvore de pedidos e respostas com atualização incremental
      transcript.py              texto completo do terminal e a linha de cada item da árvore
      tables.py                  detecção de tabelas e página HTML navegável
      completion.py              fim da resposta: volta do prompt ou silêncio na tela
      blocks.py, prompts.py, terminals.py, settings.py, clipformat.py, locate.py, text.py, i18n.py
tests/                           pytest: núcleo + plugin e visualizador com stubs do NVDA e do wx
tools/                           build, extração de mensagens, tradução pt_BR
```

## Desenvolvimento

```
git clone https://github.com/weliveiracruz/TerminalViewNVDA.git
cd TerminalViewNVDA
pip install pytest
python -m pytest tests
python tools/build.py           # traduções, manual HTML e o .nvda-addon
```

Para adicionar uma mensagem traduzível: use `_("...")` no código e inclua a tradução em `tools/translations_pt_BR.py`. O build falha se faltar alguma.

## Como funciona

O addon se encaixa como classe sobreposta (overlay) nos objetos `LiveText` do NVDA (conhost, Windows Terminal, PuTTY, mintty). Quando o NVDA anuncia texto novo, ele primeiro deixa o NVDA falar do jeito nativo e só depois lê a tela para atualizar o histórico. O Enter é registrado para o pedido entrar na árvore na hora, e depois segue exatamente como o NVDA o trataria. Enquanto o visualizador está aberto, a tela é relida a cada 500 ms para a árvore se atualizar mesmo com o foco no visualizador.

## Limitações conhecidas

- Testes automatizados usam stubs do NVDA e do wx; a validação final é nos terminais reais.
- Em PuTTY e mintty o NVDA só vê a área visível: linhas que rolaram para fora antes de serem lidas não entram no histórico.
- No console clássico sem UIA, a atualização com o foco no visualizador pode não funcionar; ela volta quando o foco retorna ao terminal.

## Versões

O histórico de mudanças está em [CHANGELOG.md](CHANGELOG.md).

## Licença

GNU General Public License, versão 2.
