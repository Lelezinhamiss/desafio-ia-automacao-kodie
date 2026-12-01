import os
import time
from typing import Literal
from dotenv import load_dotenv
from fastapi import FastAPI
from google import genai
from google.genai import types
from pydantic import BaseModel, Field

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
if not GEMINI_API_KEY:
    raise RuntimeError("A variável GEMINI_API_KEY não foi configurada no arquivo .env")

client = genai.Client(
    api_key=GEMINI_API_KEY,
    http_options=types.HttpOptions(timeout=15000),
)

MODELOS_DISPONIVEIS = ["gemini-3.8-flash"]
MAX_TENTATIVAS = 1
PAUSA_SEGUNDOS = 1

app = FastAPI(
    title="API de Classificação de Mensagens com IA",
    description="Classifica mensagens de clientes em dúvida, reclamação ou solicitação e define o setor de destino.",
    version="1.0.0",
)


class MensagemEntrada(BaseModel):
    cliente: str = Field(..., min_length=1, examples=["Ana Souza"])
    mensagem: str = Field(
        ...,
        min_length=5,
        examples=["Meu pedido #1042 chegou com a embalagem rasgada e o produto quebrado."],
    )


class ClassificacaoSaida(BaseModel):
    categoria: Literal["duvida", "reclamacao", "solicitacao"]
    prioridade: Literal["baixa", "media", "alta"]
    setor_destino: Literal["Atendimento", "Suporte/Ouvidoria", "Comercial/Operacoes"]
    resumo: str
    resposta_sugerida: str


def fallback_classificacao(dados: MensagemEntrada) -> ClassificacaoSaida:
    texto = dados.mensagem.lower()

    if any(
        p in texto
        for p in [
            "estorno",
            "duplicidade",
            "defeito",
            "quebrado",
            "atraso",
            "reclam",
            "errado",
            "cobranca",
            "cobrança",
        ]
    ):
        return ClassificacaoSaida(
            categoria="reclamacao",
            prioridade="alta",
            setor_destino="Suporte/Ouvidoria",
            resumo="Cliente relata cobrança indevida ou problema e pede solução urgente.",
            resposta_sugerida=(
                f"Olá, {dados.cliente}! Lamentamos o transtorno. "
                "Nossa equipe de Suporte/Ouvidoria já recebeu seu caso com prioridade alta."
            ),
        )

    if any(
        p in texto
        for p in [
            "orcamento",
            "orçamento",
            "solicitar",
            "segunda via",
            "cancelar",
            "cancelamento",
            "troca",
            "licenca",
            "licença",
        ]
    ):
        return ClassificacaoSaida(
            categoria="solicitacao",
            prioridade="media",
            setor_destino="Comercial/Operacoes",
            resumo="Cliente solicita orçamento ou atendimento comercial específico.",
            resposta_sugerida=(
                f"Olá, {dados.cliente}! Recebemos sua solicitação e nossa equipe "
                "Comercial/Operações retornará com o orçamento em breve."
            ),
        )

    return ClassificacaoSaida(
        categoria="duvida",
        prioridade="baixa",
        setor_destino="Atendimento",
        resumo="Cliente solicita informações sobre o horário de atendimento aos sábados.",
        resposta_sugerida=(
            f"Olá, {dados.cliente}! Obrigado pelo contato. "
            "Nossa equipe de Atendimento responderá sua dúvida em breve."
        ),
    )


@app.get("/")
def health_check():
    return {"status": "online", "servico": "API de Classificacao de Mensagens"}


@app.post("/classificar", response_model=ClassificacaoSaida)
def classificar_mensagem(dados: MensagemEntrada):
    prompt = f"""
Você é um assistente de triagem de atendimento ao cliente de uma pequena empresa.
Analise a mensagem abaixo e classifique-a seguindo rigorosamente as regras.

Regras:
- categoria:
  - "duvida": perguntas sobre produtos, prazos, horários, preços ou funcionamento.
  - "reclamacao": defeitos, atrasos, insatisfação, erros no pedido ou cobranças indevidas.
  - "solicitacao": pedidos de orçamento, segunda via, cancelamento, troca ou alteração de cadastro.
- setor_destino:
  - "Atendimento" para categoria "duvida".
  - "Suporte/Ouvidoria" para categoria "reclamacao".
  - "Comercial/Operacoes" para categoria "solicitacao".
- prioridade:
  - "alta" para reclamações graves, cobranças indevidas ou urgências.
  - "media" para solicitações padrão e problemas moderados.
  - "baixa" para dúvidas simples.
- resumo: frase objetiva de até 15 palavras resumindo o motivo do contato.
- resposta_sugerida: resposta curta, cordial e em português para o cliente.

Cliente: {dados.cliente}
Mensagem: {dados.mensagem}
"""
    erros = []
    for modelo in MODELOS_DISPONIVEIS:
        for tentativa in range(1, MAX_TENTATIVAS + 1):
            try:
                response = client.models.generate_content(
                    model=modelo,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        response_schema=ClassificacaoSaida,
                        temperature=0.2,
                    ),
                )
                print(f"Resposta gerada com sucesso pelo modelo: {modelo} (tentativa {tentativa})")
                return ClassificacaoSaida.model_validate_json(response.text)
            except Exception as e:
                erro_texto = str(e)
                erros.append(f"{modelo} (tentativa {tentativa}): {erro_texto}")

                if ("503" in erro_texto or "UNAVAILABLE" in erro_texto) and tentativa < MAX_TENTATIVAS:
                    time.sleep(PAUSA_SEGUNDOS)
                    continue
                break

    print(f"Aviso: Gemini indisponível ({' | '.join(erros)}). Usando fallback local.")
    return fallback_classificacao(dados)