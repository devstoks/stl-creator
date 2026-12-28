# Status da implementação (v0.1)

## Pronto e testado
- Servidor local (127.0.0.1), iniciador Mac, API documentada em `/docs`.
- Importar PNG/JPG (vetorização local com OpenCV, inclusive clipart com fundo xadrez desenhado) e SVG (sem revetorizar).
- Controles de vetorização: modo, corte, suavização, simplificação, fechar lacunas, ruído/ilhas, inverter, preencher buracos, restaurar.
- Revisão de contornos: externo / detalhe / ignorar, desfazer/refazer, lista e clique na imagem, zoom e pan.
- Perfis editáveis (criar, salvar como novo, excluir com confirmação; padrão protegido).
- Geração de cortador, marcador (disco) e conjunto (cortador + carimbo), STL binário em mm.
- Validação (reabre o STL): vazio, NaN, malha fechada, volume, dimensões esperadas, peças separadas, traços finos e elementos próximos.
- Prévia 3D com o STL real (rotação, zoom, pan, wireframe, ortográfica, eixos, dimensões).
- Projetos salvos e reabertos; exportação sem sobrescrever (STL, SVG, perfil, projeto, original).
- Executável empacotado (PyInstaller) com teste de fumaça (inicia, importa, gera e confere o STL).
- **Carimbo liso (padrão do conjunto):** a pedido da cliente, "Cortador + carimbo" gera o carimbo como só a base reta e lisa (placa de 1,5 mm no formato do desenho, sem paredes e sem relevo). O relevo automático continua disponível como opção ("Com relevo automático"). O backend tem a opção `carimbo_liso`, que ignora todo relevo (manual e automático).
- **Interface refeita (v0.5):** tema escuro (padrão) e claro, barra lateral com etapas e projetos, palco grande, painel de controles à direita com botões grandes e textos de 15–16 px. Na etapa 2 as peças aparecem como cartões clicáveis. Em cartelas, o retângulo do fundo não vem mais escolhido sozinho.
- **Exportar STEP para o Fusion 360:** no passo 4, "Vai editar no Fusion 360?" baixa o carimbo (e, se quiser, o cortador) em `.step`. O Fusion abre como corpo sólido de faces planas (validado com OpenCASCADE: sólido válido, mesmo volume do STL). O STEP é gerado na hora do clique e refeito se o modelo mudar. O do cortador é pesado (~30 mil faces, dezenas de MB) porque a parede inclinada é feita em degraus.
- 26 testes automatizados, inclusive comparação com o Cortador.stl real (dimensões ±0,3 mm, volume ±3%).

## Parcial
- Reprodução do padrão: bate com o carrinho de referência (35,8 × 33,2 mm vs 35,85 × 33,25; volume +1,2%). A aba tem leve chanfro nos modelos reais que ainda não foi modelado (±0,1 mm).
- A inclinação é construída em camadas (degrau < 0,02 mm); o STL tem ~50–85 mil faces (2–4 MB) contra ~3 mil dos modelos originais.
- O relevo automático depende da imagem: em desenhos de poucas cores ou sobre fundo escuro, partes escuras do desenho podem ser confundidas com o fundo na vetorização (ex.: listras pretas da abelha na folha de insetos) e ficar de fora. O resultado ainda não foi impresso: confira com um teste físico.
- Linhas finas demais para o perfil (< 0,8 mm) são engrossadas ao mínimo; em desenhos muito pequenos o relevo pode virar manchas.
- **Windows:** o código é multiplataforma e o pacote funciona no Linux (testado aqui). O executável Windows (`.exe`) e o macOS são gerados e testados pelo GitHub Actions (`.github/workflows/build.yml`); **ainda não foi executado** nenhuma vez em Windows/Mac. Até a primeira execução verde, trate o Windows como não validado.
- O executável não é assinado: Windows SmartScreen mostra aviso (ver `docs/EMPACOTAMENTO.md`).

## Futuro
- Recorte manual da imagem e separação de objetos colados na interface (o backend já aceita `recorte`).
- Edição de nós/curvas, fechar/unir/separar caminhos.
- Furos no cortador (parede interna ao redor de furos do desenho).
- Assinatura de código (Windows/Mac), instalador (.msi) e `.app` nativo.
- Exportar GLB e PNG de prévia.
- Teste de impressão física com os valores marcados como "medido".
