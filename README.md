# Triagem Inteligente de Mensagens com IA e Automação (FastAPI + Gemini + Make)

API e fluxo automatizado para classificação e roteamento de mensagens de clientes em **dúvida**, **reclamação** ou **solicitação**, utilizando **FastAPI**, **Google Gemini** (com estratégia de resiliência e fallback local) e **Make.com** conectado via **Cloudflare Tunnel**.

Projeto desenvolvido como desafio prático do curso **IA para Devs — Kodie Academy**.

---

## Arquitetura do Fluxo

```text
[Requisição do Cliente]
         │
         ▼
[Make.com - Custom Webhook]
         │
         ▼
[Make.com - Módulo HTTP (POST /classificar)] ──► [Cloudflare Tunnel] ──► [FastAPI + Gemini]
         │                                                                      │
         │◄─────────────────── JSON estruturado (categoria/setor) ◄─────────────┘
         ▼
[Make.com - Router (3 rotas com filtros)]
   ├── categoria == "duvida"      ──► Rota Atendimento        ──► Webhook Response (UTF-8)
   ├── categoria == "reclamacao"  ──► Rota Suporte/Ouvidoria  ──► Webhook Response (UTF-8)
   └── categoria == "solicitacao" ──► Rota Comercial/Operações──► Webhook Response (UTF-8)
```

---

## Tecnologias Utilizadas

- **Python 3 + FastAPI + Uvicorn:** construção e execução da API REST com validação tipada via **Pydantic**.
- **Google GenAI SDK (`gemini-3.8-flash`):** classificação semântica com saída estruturada em JSON (`response_schema`).
- **Make.com:** orquestração do fluxo via `Custom Webhook`, módulo `HTTP`, `Router` condicional e `Webhook response`.
- **Cloudflare Tunnel (`cloudflared`):** exposição segura da API local (`127.0.0.1:8000`) para consumo externo pelo Make.
- **python-dotenv:** carregamento seguro da chave de API via variáveis de ambiente.

---

## Regras de Classificação e Roteamento

| Categoria | Exemplos de Mensagens | Prioridade | Setor de Destino |
| :--- | :--- | :--- | :--- |
| `duvida` | Horários, preços, prazos, informações gerais | `baixa` | `Atendimento` |
| `reclamacao` | Cobrança indevida, defeito, atraso, estorno | `alta` | `Suporte/Ouvidoria` |
| `solicitacao` | Orçamento, segunda via, cancelamento, troca | `media` | `Comercial/Operacoes` |

### Resiliência e Fallback
Para evitar estouro do limite de timeout do Make (40 segundos) em momentos de instabilidade temporária ou limite de cota nos servidores da IA (`503 UNAVAILABLE` / `429`), a API configura timeout de **15 segundos** no cliente Gemini e aciona automaticamente um **fallback local por regras** (`fallback_classificacao`), mantendo o mesmo contrato JSON (`ClassificacaoSaida`) e garantindo a continuidade da automação.

---


## Estrutura do Projeto

```text
desafio-ia-automacao-kodie/
├── prints/
│   ├── 01-cenario-make.png
│   ├── 02-history-make.png
│   ├── 03-testes 1 e 2-powershell.png
│   ├── 03-teste 3-powershell.png
│   ├── 04-logs-uvicorn.png
│   ├── teste 1 duvida.png
│   ├── teste 2 reclamacao.png
│   └── teste 3 solicitacao.png
├── Triagem Inteligente de Mensagens.blueprint.json
├── main.py
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

---

## Como Executar Localmente

### 1. Clonar e configurar o ambiente virtual (Windows PowerShell)

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Configurar a chave da API

Crie um arquivo `.env` na raiz do projeto (baseado no `.env.example`) e informe sua chave do Google AI Studio:

```env
GEMINI_API_KEY=sua_chave_api_aqui
```

### 3. Iniciar a API FastAPI

```powershell
uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

Verifique o health check acessando `http://127.0.0.1:8000/` (deve retornar `{"status": "online", ...}`).

### 4. Expor a API com Cloudflare Tunnel

Em um segundo terminal, inicie o túnel apontando para a porta `8000`:

```powershell
cloudflared tunnel --url [http://127.0.0.1:8000](http://127.0.0.1:8000)
```

Copie a URL pública gerada (`https://xxxx.trycloudflare.com`).

---

## Configuração do Cenário no Make.com

1. No painel do Make, crie um novo cenário.
2. No menu inferior (`...` **More**), clique em **Import Blueprint** e selecione o arquivo `blueprint-triagem-make.json`.
3. No módulo **HTTP**, atualize o campo **URL** com o endereço do seu túnel seguido de `/classificar` (ex.: `https://xxxx.trycloudflare.com/classificar`).
4. Salve o cenário e ative a chave para **ON**.

---

## Como Testar (PowerShell com UTF-8)

No Windows PowerShell 5.1, recomenda-se decodificar o retorno em UTF-8 para preservar acentos em português:

```powershell
chcp 65001 | Out-Null
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

$url = "[https://hook.us2.make.com/SEU_WEBHOOK_AQUI](https://hook.us2.make.com/SEU_WEBHOOK_AQUI)"

# Exemplo 1: Dúvida
$r = Invoke-WebRequest -UseBasicParsing -Uri $url -Method Post -ContentType "application/json; charset=utf-8" -Body '{"cliente":"Ana Clara","mensagem":"Qual e o horario de atendimento da loja aos sabados?"}'
[System.Text.Encoding]::UTF8.GetString($r.RawContentStream.ToArray()) | ConvertFrom-Json

# Exemplo 2: Reclamação
$r = Invoke-WebRequest -UseBasicParsing -Uri $url -Method Post -ContentType "application/json; charset=utf-8" -Body '{"cliente":"Carlos Eduardo","mensagem":"Fiz um pagamento em duplicidade no boleto de ontem e preciso de estorno urgente."}'
[System.Text.Encoding]::UTF8.GetString($r.RawContentStream.ToArray()) | ConvertFrom-Json

# Exemplo 3: Solicitação
$r = Invoke-WebRequest -UseBasicParsing -Uri $url -Method Post -ContentType "application/json; charset=utf-8" -Body '{"cliente":"Marcos Silva","mensagem":"Gostaria de solicitar um orcamento para 20 licencas empresariais."}'
[System.Text.Encoding]::UTF8.GetString($r.RawContentStream.ToArray()) | ConvertFrom-Json
```

### Exemplo de Resposta da API (`/classificar`)

```json
{
  "categoria": "reclamacao",
  "prioridade": "alta",
  "setor_destino": "Suporte/Ouvidoria",
  "resumo": "Cliente relata pagamento em duplicidade e solicita estorno urgente.",
  "resposta_sugerida": "Olá, Carlos Eduardo! Lamentamos o transtorno. Nossa equipe de Suporte/Ouvidoria já recebeu seu caso com prioridade alta."
}
```

---

## Evidências de Funcionamento

### Cenário configurado no Make.com (3 rotas)
![Cenário Make](prints/01-cenario-make.png)

### Histórico de execuções com sucesso (History)
![Histórico Make](prints/02-history-make.png)

### Testes das 3 rotas no PowerShell (UTF-8 validado)
![Testes 1 e 2 no PowerShell](prints/03-testes-1-e-2-powershell.png)
![Teste 3 no PowerShell](prints/03-teste-3-powershell.png)

![Teste 1 - Dúvida](prints/teste-1-duvida.png)
![Teste 2 - Reclamação](prints/teste-2-reclamacao.png)
![Teste 3 - Solicitação](prints/teste-3-solicitacao.png)

### Logs da API FastAPI (`uvicorn`)
![Logs Uvicorn](prints/04-logs-uvicorn.png)

---

Desenvolvido por **Letícia Araújo** — Curso *IA para Devs (Kodie Academy)*.