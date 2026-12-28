#!/bin/bash
# Biscuit 3D Studio — abre o programa na própria janela. Duplo clique para usar.
cd "$(dirname "$0")" || exit 1

PY=$(command -v python3.12 || command -v python3.11 || command -v python3.10 || command -v python3)
if [ -z "$PY" ]; then
  echo "Python 3 não encontrado. Instale em https://www.python.org/downloads/ (versão 3.10 ou mais nova) e tente de novo."
  read -r -p "Pressione Enter para fechar..."; exit 1
fi

# Primeira vez: cria o ambiente e instala as dependências (precisa de internet SÓ NESTA ETAPA)
if [ ! -d ".venv" ]; then
  echo "Primeira execução: instalando dependências (leva alguns minutos, precisa de internet)..."
  "$PY" -m venv .venv || { echo "Não consegui criar o ambiente Python."; read -r -p "Enter para fechar..."; exit 1; }
  ./.venv/bin/pip install --upgrade pip >/dev/null
  ./.venv/bin/pip install -r backend/requirements.txt || { echo "Falha ao instalar dependências. Veja docs/SOLUCAO_DE_PROBLEMAS.md"; rm -rf .venv; read -r -p "Enter para fechar..."; exit 1; }
fi

if [ ! -f "frontend/dist/index.html" ]; then
  if command -v npm >/dev/null 2>&1; then
    echo "Montando a interface..."; (cd frontend && npm install --no-audit --no-fund && npm run build)
  else
    echo "A interface (frontend/dist) não foi encontrada e o Node.js não está instalado. Veja o README."; read -r -p "Enter para fechar..."; exit 1
  fi
fi

./.venv/bin/python -c "import webview" 2>/dev/null || ./.venv/bin/pip install -r backend/requirements.txt
echo "Abrindo o Biscuit 3D Studio... (para encerrar, feche a janela do programa)"
cd backend && exec ../.venv/bin/python run_app.py
