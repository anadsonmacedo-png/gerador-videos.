# Gerador de Vídeos com IA

> **Duas versões:**
> - **[`apps-script/`](apps-script/LEIA-ME.md) — versão Google (recomendada, grátis):** roda no Google Apps Script,
>   monta o vídeo no seu navegador e salva no Drive. Sem servidor para pagar.
> - **`app/` — versão com servidor (Python):** para hospedar no Render ou Cloud Run e automatizar com n8n/Make.

Você escreve uma ideia e o app devolve um vídeo MP4 pronto, com narração, música e legendas.

```
Ideia ─► Gemini (roteiro + prompt de cada cena) ─► você revisa
      ─► você cria os clipes no Google Flow e envia ─► voz (Gemini) ou som dos clipes
      ─► música (Treblo) ─► FFmpeg junta tudo ─► vídeo.mp4
```

## Usando com o Google Flow (modo padrão)

O Flow não tem API pública, então o app trabalha junto com você:

1. Escreva a ideia e clique em **Criar roteiro**. O Gemini divide em cenas e escreve,
   para cada uma, um **prompt pronto para o Flow** (em inglês, com câmera, luz e estilo,
   repetindo os personagens para as cenas combinarem).
2. Clique em **Copiar** (ou **Copiar todos os prompts**), abra o Flow e gere um clipe por cena.
   Isso usa os créditos da sua assinatura do Flow, não a API.
3. Baixe cada MP4 do Flow e escolha o arquivo na cena correspondente do app.
4. Escolha a narração:
   - **Narração com voz do Gemini** marcada: o Gemini narra o texto; o clipe repete
     ou é cortado para durar o mesmo que a fala.
   - Desmarcada: o app usa o **som do próprio clipe** (o Flow/Veo já gera áudio) e a duração dele.
5. **Gerar vídeo**: o app junta os clipes, as legendas e a música do Treblo num MP4.

Cena sem clipe ganha uma imagem do Imagen no lugar (precisa da `GEMINI_API_KEY`).

## O que tem dentro

| Arquivo | O que faz |
|---|---|
| `app/roteiro.py` | Gemini cria o roteiro (título, estilo musical e cenas) em JSON |
| `app/voz.py` | Narração de cada cena com a voz do Gemini |
| `app/visual.py` | Imagem de cada cena (Imagen) ou clipe pela API do Veo |
| `app/musica.py` | Trilha sonora com o Treblo (criar → esperar → baixar) |
| `app/montagem.py` | FFmpeg: zoom nas imagens, junta cenas, legendas e mixa a música |
| `app/trabalhos.py` | Fila: gera cada vídeo em segundo plano e guarda o progresso |
| `app/main.py` | API (FastAPI) e site |
| `static/index.html` | A tela: ideia → revisar roteiro → acompanhar → baixar |

## Rodar no seu computador

Precisa de **Python 3.11+** e **FFmpeg** instalados.

```bash
pip install -r requirements.txt
cp .env.example .env      # depois coloque suas chaves no .env
uvicorn app.main:app --reload
```

Abra http://localhost:8000.

Sem `GEMINI_API_KEY` o app entra sozinho no **modo demonstração**: o fluxo
inteiro funciona, mas as cenas viram fundos coloridos, a voz fica muda e a
música é um acorde de teste. Serve para testar sem gastar nada.

### Chaves

- **Gemini / Imagen / Veo / voz**: uma chave só, criada em https://aistudio.google.com/apikey.
  O Veo e o Imagen exigem conta com faturamento ativo.
- **Treblo**: crie a chave de API no painel do Treblo e coloque em `TREBLO_API_KEY`.
  A integração segue o padrão da API do Sonauto (o nome antigo do Treblo):
  `POST /generations/v3` → `GET /generations/status/{id}` → `GET /generations/{id}` (campo `song_paths`).
  **Confira esses caminhos na documentação atual do Treblo**; se forem outros, mude
  só as variáveis `TREBLO_API_URL` e `TREBLO_ROTA_*` no `.env`.
  Se a música falhar, o vídeo sai sem ela e o app avisa.

## Custos (cuidado)

- **Imagens (padrão)**: o mais barato. Cada cena vira uma imagem com zoom lento.
- **Clipes do Flow**: usam os créditos da sua assinatura do Flow; o app não gasta nada com eles.
- **Clipes do Veo pela API**: caro e lento. Atenção: há relatos de que o Google desligou o Veo na
  API do Gemini (ficando só no Vertex AI e no Flow). Prefira o modo Flow.
- `MAX_CENAS` (padrão 8) limita o gasto por vídeo.
- Ao publicar na internet, **defina `APP_TOKEN`**. Sem ele, qualquer pessoa com o link gasta seus créditos.

## Usar com n8n, Make ou Zapier (no-code)

O endpoint `/api/videos/rapido` faz tudo numa chamada: ideia → roteiro → vídeo.

1. Módulo **HTTP Request**, `POST https://SEU-APP/api/videos/rapido`
   - Cabeçalho `X-App-Token: sua-senha`
   - Corpo JSON:
     ```json
     {
       "ideia": "5 curiosidades sobre o oceano",
       "duracao_seg": 30,
       "formato": "9:16",
       "opcoes": { "visual": "imagem", "musica": true, "legendas": true }
     }
     ```
   - A resposta traz `id` e `status_url`.
2. **Espere** 1 a 2 minutos (módulo Wait/Sleep).
3. **HTTP Request** `GET https://SEU-APP/api/videos/{id}`. Repita até `status` ser `pronto` (ou `erro`).
4. O vídeo está em `https://SEU-APP` + `video_url`. Daí dá para mandar para o
   Google Drive, YouTube, Instagram, Telegram etc. com os módulos do próprio n8n/Make.

Exemplo de automação: uma linha nova no Google Sheets com uma ideia → n8n chama
o app → o vídeo pronto vai para uma pasta do Drive.

### Outros endpoints

| Método | Caminho | Uso |
|---|---|---|
| GET | `/api/status` | Modo demo? Gemini e Treblo configurados? |
| POST | `/api/roteiro` | Só o roteiro (`ideia`, `duracao_seg`, `estilo`, `formato`) |
| POST | `/api/videos` | Gera o vídeo de um roteiro (`roteiro`, `opcoes`) |
| POST | `/api/videos/flow` | Igual, com os clipes do Flow (multipart: `roteiro`, `opcoes`, `clipe_0`, `clipe_1`...) |
| GET | `/api/videos` | Lista os vídeos |
| GET | `/api/videos/{id}` | Progresso e resultado |
| GET | `/arquivos/{id}/video.mp4` | O MP4 |

Documentação interativa em `/docs`.

## Publicar no Render (mais simples)

1. Crie uma conta em https://render.com e conecte seu GitHub.
2. **New → Blueprint** e escolha este repositório. O Render lê o `render.yaml`.
3. Cole a `GEMINI_API_KEY` e a `TREBLO_API_KEY` quando ele pedir.
4. Quando terminar, abra o endereço `https://gerador-videos-xxxx.onrender.com`.
   A senha do app (`APP_TOKEN`) foi gerada sozinha: veja em **Environment** no painel.

O plano `starter` (cerca de US$ 7/mês) fica sempre ligado. O `free` dorme depois de
15 minutos parado e perde vídeos que estavam sendo gerados.

## Publicar (Google Cloud Run)

```bash
gcloud run deploy gerador-videos --source . --region us-central1 \
  --memory 2Gi --cpu 2 --timeout 3600 \
  --min-instances 1 --max-instances 1 --no-cpu-throttling \
  --set-env-vars GEMINI_API_KEY=...,TREBLO_API_KEY=...,APP_TOKEN=...
```

`--min/max-instances 1` e `--no-cpu-throttling` são necessários porque a fila
roda dentro do próprio servidor. Os vídeos ficam no disco da instância e somem
quando ela reinicia: baixe os que quiser guardar.

## Próximos passos

- Guardar os vídeos no Cloud Storage em vez do disco local.
- Login e créditos por usuário (Supabase ou Firebase Auth) e pagamento (Stripe).
- Fila externa (Cloud Tasks ou Redis) para rodar vários servidores.
- Escolher a voz e o volume da música na tela.
