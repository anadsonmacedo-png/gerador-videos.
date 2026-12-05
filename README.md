# Gerador de Vídeos com IA

Você escreve uma ideia e o app devolve um vídeo MP4 pronto, com narração, música e legendas.

```
Ideia ─► Gemini (roteiro em cenas) ─► você revisa ─► para cada cena:
         voz (Gemini TTS) + imagem (Imagen) ou clipe (Veo)
      ─► música (Treblo) ─► FFmpeg junta tudo ─► vídeo.mp4
```

## O que tem dentro

| Arquivo | O que faz |
|---|---|
| `app/roteiro.py` | Gemini cria o roteiro (título, estilo musical e cenas) em JSON |
| `app/voz.py` | Narração de cada cena com a voz do Gemini |
| `app/visual.py` | Imagem de cada cena (Imagen) ou clipe de vídeo (Veo) |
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
- **Clipes do Veo**: bem mais caro e lento (minutos por cena). Use só quando valer a pena.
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
| GET | `/api/videos` | Lista os vídeos |
| GET | `/api/videos/{id}` | Progresso e resultado |
| GET | `/arquivos/{id}/video.mp4` | O MP4 |

Documentação interativa em `/docs`.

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
