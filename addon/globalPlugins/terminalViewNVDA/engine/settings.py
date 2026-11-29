"""Configurações do visualizador: padrões e especificação para o config.conf do NVDA."""
from __future__ import annotations

from typing import Any, Dict, Mapping

DEFAULTS: Dict[str, Any] = {
	"enabled": True,
	"followLatest": True,  # seleção passa para o pedido novo quando já estava no mais recente
	"tableHeaders": True,  # linhas de tabela na árvore com o nome das colunas
	"completionSound": True,  # som quando o terminal termina de responder
	"minDuration": 3,  # segundos: respostas mais rápidas não tocam som
	"silenceSeconds": 3,  # segundos sem mudança na tela = resposta pronta (IA, programas sem prompt)
	"copyIncludePrompt": False,
	"copyJoinWrapped": True,
	"promptPatterns": "",
	"historyBlocks": 200,
	"historyMB": 10,
	"debugLevel": "off",  # off | events | text
}

CONFSPEC: Dict[str, str] = {
	"enabled": "boolean(default=True)",
	"followLatest": "boolean(default=True)",
	"tableHeaders": "boolean(default=True)",
	"completionSound": "boolean(default=True)",
	"minDuration": "integer(default=3, min=0, max=3600)",
	"silenceSeconds": "integer(default=3, min=1, max=60)",
	"copyIncludePrompt": "boolean(default=False)",
	"copyJoinWrapped": "boolean(default=True)",
	"promptPatterns": "string(default='')",
	"historyBlocks": "integer(default=200, min=10, max=5000)",
	"historyMB": "integer(default=10, min=1, max=200)",
	"debugLevel": "option('off', 'events', 'text', default='off')",
}


def effective_settings(base: Mapping[str, Any]) -> Dict[str, Any]:
	"""Padrões completados com o que estiver na configuração."""
	result = dict(DEFAULTS)
	for k in DEFAULTS:
		if k in base:
			result[k] = base[k]
	return result
