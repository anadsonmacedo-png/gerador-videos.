# Versão Google Apps Script (grátis, sem servidor)

Tudo fica na sua conta Google:
- O **Apps Script** guarda suas chaves e conversa com o Gemini (roteiro, voz, imagens) e o Treblo (música).
- A **montagem do vídeo roda no seu navegador** (ffmpeg.wasm). Não tem servidor para pagar nem limite de 6 minutos.
- O vídeo pronto pode ser baixado ou salvo no **Google Drive** (pasta "Gerador de Vídeos").
- Só você acessa o app.

## Instalar (uns 5 minutos)

1. Abra https://script.google.com e clique em **Novo projeto**.
2. Dê um nome, por exemplo **Gerador de Vídeos**, clicando em "Projeto sem título" no topo.
3. **Código:** apague o conteúdo de `Código.gs` e cole o conteúdo de [`Codigo.gs`](Codigo.gs).
4. **Tela:** clique no **+** ao lado de "Arquivos" → **HTML** → nome `Index` (sem `.html`).
   Apague o conteúdo e cole o de [`Index.html`](Index.html).
5. **Manifesto:** em **Configurações do projeto** (engrenagem), marque
   "Mostrar arquivo de manifesto appsscript.json no editor". Volte ao editor, abra `appsscript.json`
   e cole o conteúdo de [`appsscript.json`](appsscript.json).
6. **Chaves:** em **Configurações do projeto** → **Propriedades do script** → **Adicionar propriedade**:
   - `GEMINI_API_KEY` = sua chave do https://aistudio.google.com/apikey
   - `TREBLO_API_KEY` = sua chave da API do Treblo (opcional; sem ela o vídeo sai sem música)
7. Clique em **Implantar → Nova implantação** → engrenagem → **App da Web**:
   - Executar como: **Eu**
   - Quem pode acessar: **Somente eu**
   - **Implantar** → autorize o acesso (o Google mostra um aviso de "app não verificado"
     porque é seu próprio script: clique em **Avançado → Acessar Gerador de Vídeos**).
8. Copie o **URL do app da Web** e salve nos favoritos. É o seu app.

Sem a `GEMINI_API_KEY`, o app abre em **modo demonstração** para você testar a tela.

## Usar

Escolha em **Cenas** como as cenas são feitas:

| Opção | Automático? | Custo |
|---|---|---|
| **Clipes automáticos (Veo)** | Sim, tudo sozinho | Cobrado por segundo de vídeo na sua conta do AI Studio ([preços](https://ai.google.dev/pricing)) |
| **Clipes que eu faço no Flow** | Não: você gera cada clipe no Flow e envia | Créditos da sua assinatura do Flow |
| **Imagens com zoom (Imagen)** | Sim, tudo sozinho | O mais barato |

1. Escreva a ideia → **Criar roteiro** → revise as cenas.
2. Só no modo Flow: copie o prompt de cada cena, gere o clipe no Flow, baixe o MP4 e escolha o arquivo na cena.
3. **Gerar vídeo** e deixe a aba aberta. Com o Veo leva alguns minutos (ele gera 2 clipes por vez).
4. **Baixar MP4** ou **Salvar no Google Drive**.

Se o Veo recusar uma cena (por exemplo, pelo filtro de segurança), ela ganha uma imagem e o app avisa.
Se a sua chave não tiver acesso ao Veo, o erro aparece na tela: aí use o Flow ou as imagens.

## Atualizar

Ao mudar o código, vá em **Implantar → Gerenciar implantações → editar (lápis) → Versão: Nova versão → Implantar**.
O endereço continua o mesmo.

## Configurações opcionais (Propriedades do script)

| Propriedade | Padrão |
|---|---|
| `GEMINI_MODELO_TEXTO` | `gemini-2.5-flash` |
| `GEMINI_MODELO_IMAGEM` | `imagen-4.0-generate-001` |
| `GEMINI_MODELO_VIDEO` | `veo-3.1-fast-generate-preview` (troque se o Google mudar o nome) |
| `GEMINI_MODELO_VOZ` | `gemini-2.5-flash-preview-tts` |
| `GEMINI_VOZ` | `Kore` (outras: Puck, Charon, Aoede, Fenrir…) |
| `MAX_CENAS` | `8` |
| `TREBLO_API_URL` | `https://api.sonauto.ai/v1` |
| `TREBLO_ROTA_CRIAR` / `_STATUS` / `_RESULTADO` | `/generations/v3`, `/generations/status/{id}`, `/generations/{id}` |

Confira as rotas do Treblo na documentação dele e ajuste aqui se forem outras.

## Diferenças para a versão com servidor (pasta `app/`)

- Vídeo em 720p (1280×720 ou 720×1280), para a montagem no navegador ser rápida.
- Sem integração com n8n/Make (não há API pública).
