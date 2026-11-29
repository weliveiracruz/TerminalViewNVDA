# Terminal View

O Terminal View organiza o que acontece no terminal numa árvore de **pedidos e respostas**, que você navega, pesquisa e copia, e toca um som quando o terminal termina de responder. A leitura do terminal não muda: o NVDA continua falando tudo do jeito nativo, inclusive o autocompletar e as sugestões do PowerShell. O complemento só observa a tela.

## Como usar

Com um terminal em foco, pressione **NVDA+Alt+T** para abrir o visualizador. Se o foco estiver em outro programa, ele abre o último terminal que você usou.

Na árvore, cada comando é um item com dois filhos:

- **Pedido**: o comando que você enviou.
- **Resposta**: a saída, com uma linha por item.

O título de cada item mostra o número, o comando, o estado (em execução ou concluído, com a duração) e quantas linhas a resposta tem. Use as setas para cima e para baixo para andar, a seta para a direita para expandir e a seta para a esquerda para recolher.

| Tecla no visualizador | Ação |
| --- | --- |
| Ctrl+C | Copia o item: o comando, a linha ou a resposta inteira |
| Ctrl+F | Pesquisa em pedidos e respostas |
| F3 / Shift+F3 | Próxima / anterior ocorrência |
| Ctrl+T | Mostra a resposta como tabela navegável |
| Enter na árvore | Vai para o texto completo do terminal, na linha do item |
| Alt+R | Vai para o pedido mais recente |
| Esc | Fecha e volta ao terminal |

Abaixo da árvore, o campo **Texto completo do terminal** tem tudo o que aconteceu, como no próprio terminal: cada comando seguido da sua resposta. Nele você lê com as setas, seleciona trechos com Shift e copia com Ctrl+C. O **Enter** em qualquer item da árvore leva a esse campo, já na linha do item. Num comando, você cai na linha do comando, e numa linha da resposta, nessa mesma linha. Quando uma resposta nova chega, ela entra no fim do campo sem tirar o cursor do lugar onde você está lendo.

## Atualização ao vivo

Enquanto o visualizador estiver aberto, a árvore acompanha o terminal. Um item novo aparece assim que você envia um comando, e as linhas da resposta entram conforme chegam, mesmo com o foco no visualizador. Se você estiver no pedido mais recente, a seleção passa sozinha para o novo, e o NVDA o anuncia. Se estiver lendo um pedido antigo, a seleção fica onde está. Esse acompanhamento pode ser desligado nas configurações.

## Som de conclusão

Quando você envia um comando e a resposta demora mais de 3 segundos, um som curto avisa que ela terminou, mesmo que você esteja em outro programa. É só som: nada é falado.

O fim da resposta é reconhecido de dois jeitos:

- **O prompt do shell voltou**, para comandos comuns (`npm install`, `git clone`, compilações).
- **A tela parou de mudar** por 3 segundos depois do seu Enter, para programas que não voltam ao prompt do shell, como conversas com IA no terminal (Claude Code, Copilot CLI e similares). A animação de "pensando" conta como mudança, então o som só vem quando a resposta acaba. Se a IA parar para pedir uma confirmação, o som também toca, o que ajuda a saber que ela espera por você.

Nas configurações dá para desligar o som, mudar a duração mínima e os segundos de silêncio.

## Tabelas

O complemento reconhece tabelas na saída: com bordas (│ ─ ┼), ASCII e Markdown (como as do MySQL), colunas com traços abaixo do cabeçalho (Format-Table e Get-ChildItem do PowerShell, tasklist, docker) e, com menos certeza, colunas alinhadas só por espaços (df -h).

- Na árvore, as linhas de dados aparecem com o nome das colunas, como "Name: chrome, Id: 1234".
- **Ctrl+T** abre a resposta como uma página com tabela de verdade. Nela, T vai para a tabela e Ctrl+Alt+setas andam entre as células, com o cabeçalho da coluna anunciado. Esc fecha.

## Terminais suportados

| Terminal | Suporte |
| --- | --- |
| Windows Terminal | Completo |
| Console do Windows (cmd, PowerShell, WSL) | Completo |
| Git Bash (mintty), PuTTY, KiTTY | Completo, sem recuperar linhas que rolaram para fora da tela antes de aparecer |
| Terminal integrado do VS Code | Básico |
| Alacritty, WezTerm | Sem suporte: esses terminais não expõem o texto para leitores de tela |

## Configurações

Em NVDA → Preferências → Configurações → Terminal View:

- Ativar ou desativar o complemento.
- Tocar o som de conclusão, só para respostas mais longas que N segundos, e quantos segundos sem mudança contam como resposta pronta.
- Acompanhar o pedido mais recente no visualizador.
- Mostrar linhas de tabela com o nome das colunas.
- Ao copiar, incluir o prompt e o comando, e unir linhas quebradas pela largura da janela.
- Padrões de prompt, para shells com prompt diferente (por exemplo `^mysql> ?`).
- Quantos comandos guardar por terminal e o registro de depuração.

O atalho NVDA+Alt+T pode ser trocado em NVDA → Preferências → Definir comandos, na categoria "Terminal View".

## Privacidade

O texto do terminal fica só na memória e é descartado quando a janela fecha. Nada é enviado pela rede. O registro de depuração não grava o texto, a menos que você escolha "Eventos e texto".

## Projeto

Código-fonte, novas versões e relato de problemas: [github.com/weliveiracruz/TerminalViewNVDA](https://github.com/weliveiracruz/TerminalViewNVDA).
