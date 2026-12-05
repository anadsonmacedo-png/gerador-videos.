/**
 * Gerador de Vídeos com IA — versão Google Apps Script.
 *
 * O servidor (este arquivo) só conversa com as IAs; a montagem do vídeo
 * roda no navegador (ffmpeg.wasm), por isso não há limite de 6 minutos nem custo de hospedagem.
 *
 * Configuração: Configurações do projeto (engrenagem) → Propriedades do script:
 *   GEMINI_API_KEY   (obrigatória para usar IA de verdade; sem ela o app entra em modo demonstração)
 *   TREBLO_API_KEY   (opcional: música)
 * Opcionais: GEMINI_MODELO_TEXTO, GEMINI_MODELO_IMAGEM, GEMINI_MODELO_VIDEO, GEMINI_MODELO_VOZ, GEMINI_VOZ,
 *            TREBLO_API_URL, TREBLO_ROTA_CRIAR, TREBLO_ROTA_STATUS, TREBLO_ROTA_RESULTADO, MAX_CENAS
 */

const GEMINI_URL = 'https://generativelanguage.googleapis.com/v1beta/models/';

// Lê uma propriedade do script. Aceita o nome com letras minúsculas ou espaços sobrando
// (erro comum ao colar), e ignora aspas e espaços em volta do valor.
function cfg_(nome, padrao) {
  const props = PropertiesService.getScriptProperties().getProperties();
  let v = props[nome];
  if (v === undefined) {
    const chave = Object.keys(props).find((k) => k.trim().toUpperCase() === nome);
    if (chave) v = props[chave];
  }
  v = String(v === undefined ? '' : v).trim().replace(/^["']|["']$/g, '').trim();
  return v || padrao || '';
}

function modoDemo_() {
  return !cfg_('GEMINI_API_KEY') || cfg_('MODO_DEMO') === 'true';
}

function doGet() {
  return HtmlService.createHtmlOutputFromFile('Index')
    .setTitle('Gerador de Vídeos com IA')
    .addMetaTag('viewport', 'width=device-width, initial-scale=1');
}

/** Rode esta função no editor (botão Executar) para conferir as chaves no Registro de execução. */
function testarConfiguracao() {
  const st = status();
  console.log('Propriedades encontradas: ' + (st.propriedades.join(', ') || 'nenhuma'));
  console.log('Gemini: ' + (st.gemini ? 'chave encontrada' : 'FALTA GEMINI_API_KEY'));
  console.log('Treblo: ' + (st.treblo ? 'chave encontrada' : 'sem TREBLO_API_KEY (vídeo sai sem música)'));
  if (st.gemini) {
    const r = gemini_(cfg_('GEMINI_MODELO_TEXTO', 'gemini-2.5-flash'), { contents: [{ parts: [{ text: 'Responda só: ok' }] }] });
    console.log('Teste do Gemini: ' + r.candidates[0].content.parts[0].text.trim());
  }
}

/** Estado da configuração, para a tela. */
function status() {
  return {
    modo_demo: modoDemo_(),
    gemini: !!cfg_('GEMINI_API_KEY'),
    treblo: !!cfg_('TREBLO_API_KEY'),
    max_cenas: Number(cfg_('MAX_CENAS', '8')),
    // Só os nomes, nunca os valores: ajuda a achar erro de digitação.
    propriedades: Object.keys(PropertiesService.getScriptProperties().getProperties()),
  };
}

// ---------------------------------------------------------------- Gemini

function gemini_(modelo, corpo, acao) {
  const resp = UrlFetchApp.fetch(GEMINI_URL + modelo + ':' + (acao || 'generateContent'), {
    method: 'post',
    contentType: 'application/json',
    headers: { 'x-goog-api-key': cfg_('GEMINI_API_KEY') },
    payload: JSON.stringify(corpo),
    muteHttpExceptions: true,
  });
  const texto = resp.getContentText();
  if (resp.getResponseCode() >= 400) {
    let msg = texto;
    try { msg = JSON.parse(texto).error.message; } catch (e) { /* mantém o texto */ }
    throw new Error('Google recusou (' + resp.getResponseCode() + '): ' + msg);
  }
  return JSON.parse(texto);
}

/** Etapa 1: ideia → roteiro com narração e prompt do Flow para cada cena. */
function gerarRoteiro(p) {
  const ideia = String(p.ideia || '').trim();
  if (!ideia) throw new Error('Escreva uma ideia para o vídeo.');
  const duracao = Math.max(10, Math.min(120, Number(p.duracao_seg) || 30));
  const maxCenas = Number(cfg_('MAX_CENAS', '8'));
  const nCenas = Math.max(2, Math.min(maxCenas, Math.round(duracao / 6)));
  const formato = p.formato || '9:16';

  if (modoDemo_()) return roteiroDemo_(ideia, nCenas);

  const prompt = [
    'Você é roteirista de vídeos curtos para redes sociais.',
    'Crie o roteiro de um vídeo sobre: ' + ideia,
    '- Duração total: cerca de ' + duracao + ' segundos (no máximo ' + Math.round(duracao * 2.5) + ' palavras de narração).',
    '- Exatamente ' + nCenas + ' cenas. A primeira prende a atenção; a última fecha com uma chamada para ação.',
    '- Narração em português do Brasil, frases curtas e naturais para serem faladas.',
    '- descricao_visual: prompt em inglês pronto para colar no Google Flow (Veo), descrevendo um plano de cerca de',
    '  8 segundos: assunto, ação, movimento de câmera, luz e estilo. Repita em toda cena o mesmo estilo visual e a',
    '  mesma descrição dos personagens/objetos principais, para as cenas combinarem. Formato ' + formato + '. Sem texto na imagem.',
    '- estilo_musical: estilo da trilha em inglês (ex.: "upbeat lo-fi, warm piano").',
    '- Estilo desejado: ' + (p.estilo || 'escolha o que combina com o tema') + '.',
  ].join('\n');

  const esquema = {
    type: 'OBJECT',
    properties: {
      titulo: { type: 'STRING' },
      estilo_musical: { type: 'STRING' },
      cenas: {
        type: 'ARRAY',
        items: {
          type: 'OBJECT',
          properties: { narracao: { type: 'STRING' }, descricao_visual: { type: 'STRING' } },
          required: ['narracao', 'descricao_visual'],
        },
      },
    },
    required: ['titulo', 'estilo_musical', 'cenas'],
  };

  const r = gemini_(cfg_('GEMINI_MODELO_TEXTO', 'gemini-2.5-flash'), {
    contents: [{ parts: [{ text: prompt }] }],
    generationConfig: { responseMimeType: 'application/json', responseSchema: esquema, temperature: 0.9 },
  });
  const roteiro = JSON.parse(r.candidates[0].content.parts[0].text);
  roteiro.cenas = roteiro.cenas.slice(0, maxCenas);
  return roteiro;
}

function roteiroDemo_(ideia, n) {
  const frases = [
    'Você já parou para pensar em ' + ideia + '?', 'Aqui vai algo que pouca gente sabe.',
    'Preste atenção neste detalhe importante.', 'É assim que tudo se conecta.', 'E o resultado surpreende.',
    'Agora você já sabe o essencial.', 'Guarde esta dica para depois.',
  ];
  const cenas = [];
  for (let i = 0; i < n - 1; i++) {
    cenas.push({ narracao: frases[i % frases.length], descricao_visual: 'cinematic shot about ' + ideia + ', scene ' + (i + 1) });
  }
  cenas.push({ narracao: 'Siga para ver mais vídeos como este!', descricao_visual: 'closing shot about ' + ideia });
  return { titulo: 'Vídeo: ' + ideia.slice(0, 60), estilo_musical: 'calm lo-fi, soft piano', cenas: cenas };
}

/** Narração de uma cena. Devolve PCM 16-bit mono 24 kHz em base64 (o navegador vira WAV). */
function gerarVoz(texto, voz) {
  if (modoDemo_()) return null; // o navegador cria silêncio
  const r = gemini_(cfg_('GEMINI_MODELO_VOZ', 'gemini-2.5-flash-preview-tts'), {
    contents: [{ parts: [{ text: 'Narre em português do Brasil, com tom animado e natural: ' + texto }] }],
    generationConfig: {
      responseModalities: ['AUDIO'],
      speechConfig: { voiceConfig: { prebuiltVoiceConfig: { voiceName: voz || cfg_('GEMINI_VOZ', 'Kore') } } },
    },
  });
  return r.candidates[0].content.parts[0].inlineData.data;
}

/** Imagem de uma cena sem clipe do Flow (Imagen). Devolve PNG em base64. */
function gerarImagem(prompt, formato) {
  if (modoDemo_()) return null; // o navegador cria um fundo colorido
  const proporcao = ['9:16', '16:9', '1:1'].indexOf(formato) >= 0 ? formato : '9:16';
  const r = gemini_(cfg_('GEMINI_MODELO_IMAGEM', 'imagen-4.0-generate-001'), {
    instances: [{ prompt: prompt }],
    parameters: { sampleCount: 1, aspectRatio: proporcao },
  }, 'predict');
  if (!r.predictions || !r.predictions.length) {
    throw new Error('O Imagen não devolveu imagem (talvez bloqueada pelo filtro de segurança).');
  }
  return r.predictions[0].bytesBase64Encoded;
}

// ---------------------------------------------------------------- Veo (clipes automáticos)
// Também em chamadas curtas: iniciar → verificar (várias vezes) → o clipe vem quando fica pronto.

/** Começa um clipe no Veo. Devolve o nome da operação, para acompanhar. */
function iniciarClipe(prompt, formato) {
  if (modoDemo_()) return null; // o navegador usa um fundo colorido
  const r = gemini_(cfg_('GEMINI_MODELO_VIDEO', 'veo-3.1-fast-generate-preview'), {
    instances: [{ prompt: prompt }],
    parameters: { aspectRatio: formato === '16:9' ? '16:9' : '9:16' },
  }, 'predictLongRunning');
  if (!r.name) throw new Error('O Veo não aceitou o pedido.');
  return r.name;
}

/** Devolve null enquanto o clipe não fica pronto; quando fica, o MP4 em base64. */
function verificarClipe(nome) {
  const resp = UrlFetchApp.fetch('https://generativelanguage.googleapis.com/v1beta/' + nome, {
    headers: { 'x-goog-api-key': cfg_('GEMINI_API_KEY') },
    muteHttpExceptions: true,
  });
  const r = JSON.parse(resp.getContentText());
  if (resp.getResponseCode() >= 400) throw new Error('Veo: ' + (r.error ? r.error.message : resp.getResponseCode()));
  if (!r.done) return null;
  if (r.error) throw new Error('Veo: ' + r.error.message);
  const amostras = (r.response && r.response.generateVideoResponse && r.response.generateVideoResponse.generatedSamples) || [];
  if (!amostras.length) throw new Error('O Veo não devolveu vídeo (talvez bloqueado pelo filtro de segurança).');
  const video = UrlFetchApp.fetch(amostras[0].video.uri, {
    headers: { 'x-goog-api-key': cfg_('GEMINI_API_KEY') },
    followRedirects: true,
  });
  return Utilities.base64Encode(video.getBlob().getBytes());
}

// ---------------------------------------------------------------- Treblo (música)
// Em 3 chamadas curtas, para nunca bater no limite de 6 minutos do Apps Script.

function treblo_(metodo, rota, corpo) {
  const opcoes = {
    method: metodo,
    headers: { Authorization: 'Bearer ' + cfg_('TREBLO_API_KEY') },
    muteHttpExceptions: true,
  };
  if (corpo) { opcoes.contentType = 'application/json'; opcoes.payload = JSON.stringify(corpo); }
  const resp = UrlFetchApp.fetch(cfg_('TREBLO_API_URL', 'https://api.sonauto.ai/v1').replace(/\/$/, '') + rota, opcoes);
  if (resp.getResponseCode() >= 400) {
    throw new Error('Treblo recusou (' + resp.getResponseCode() + '): ' + resp.getContentText().slice(0, 300));
  }
  const texto = resp.getContentText();
  try { return JSON.parse(texto); } catch (e) { return texto; }
}

function iniciarMusica(estilo) {
  if (!cfg_('TREBLO_API_KEY')) return null;
  const r = treblo_('post', cfg_('TREBLO_ROTA_CRIAR', '/generations/v3'), {
    prompt: 'Instrumental background music for a short video. Style: ' + estilo,
    instrumental: true,
    output_format: 'mp3',
  });
  const id = r.task_id || r.id;
  if (!id) throw new Error('Treblo não devolveu o id da tarefa.');
  return id;
}

/** Devolve 'pronto', 'gerando' ou lança erro. */
function verificarMusica(id) {
  const r = treblo_('get', cfg_('TREBLO_ROTA_STATUS', '/generations/status/{id}').replace('{id}', id));
  const st = String(typeof r === 'string' ? r : r.status).replace(/"/g, '').toUpperCase();
  if (['SUCCESS', 'COMPLETE', 'COMPLETED', 'DONE'].indexOf(st) >= 0) return 'pronto';
  if (['FAILURE', 'FAILED', 'ERROR'].indexOf(st) >= 0) throw new Error('Treblo falhou ao gerar a música.');
  return 'gerando';
}

/** Baixa a música pronta e devolve o MP3 em base64. */
function baixarMusica(id) {
  const r = treblo_('get', cfg_('TREBLO_ROTA_RESULTADO', '/generations/{id}').replace('{id}', id));
  const lista = r.song_paths || r.audio_urls || [];
  const url = lista[0] || r.audio_url;
  if (!url) throw new Error('Treblo não devolveu o link do áudio.');
  return Utilities.base64Encode(UrlFetchApp.fetch(url).getBlob().getBytes());
}

// ---------------------------------------------------------------- Google Drive

/** Guarda o vídeo pronto na pasta "Gerador de Vídeos" do seu Drive. */
function salvarNoDrive(base64, nome) {
  const pastas = DriveApp.getFoldersByName('Gerador de Vídeos');
  const pasta = pastas.hasNext() ? pastas.next() : DriveApp.createFolder('Gerador de Vídeos');
  const blob = Utilities.newBlob(Utilities.base64Decode(base64), 'video/mp4', (nome || 'video') + '.mp4');
  return pasta.createFile(blob).getUrl();
}
