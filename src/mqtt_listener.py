#!/usr/bin/env python3
"""
Segurança Residencial Inteligente – Listener MQTT
Cenário: Cosme (Servidor, câmeras e decisão)

Assina o tópico MQTT do Frigate/sensores, aplica a regra de votos
e registra cada ocorrência e ação no MySQL.
"""

import json
import logging
import os
import time
from datetime import datetime

import mysql.connector
import paho.mqtt.client as mqtt

# ------------------------------------------------------------------
# Configuração – altere conforme seu ambiente
# ------------------------------------------------------------------
MQTT_HOST     = os.getenv("MQTT_HOST",     "localhost")
MQTT_PORT     = int(os.getenv("MQTT_PORT", "1883"))
MQTT_TOPIC    = os.getenv("MQTT_TOPIC",    "casa/frigate/events")
MQTT_USER     = os.getenv("MQTT_USER",     "")          # deixe vazio se sem autenticação
MQTT_PASSWORD = os.getenv("MQTT_PASSWORD", "")

DB_HOST       = os.getenv("DB_HOST",     "localhost")
DB_PORT       = int(os.getenv("DB_PORT", "3306"))
DB_NAME       = os.getenv("DB_NAME",     "seguranca")
DB_USER       = os.getenv("DB_USER",     "cosme")
DB_PASSWORD   = os.getenv("DB_PASSWORD", "senha123")

# ------------------------------------------------------------------
# Regra de votos (pode ajustar os limiares aqui)
# ------------------------------------------------------------------
SCORE_MINIMO_PESSOA = 0.80   # abaixo disso, "pessoa" vira nível 1 apenas
SCORE_ALTO          = 0.90   # acima disso + zona diferente → nível 2

# Objetos que nunca geram alarme (nível 0 → apenas registra)
OBJETOS_IGNORADOS = {"gato", "cachorro", "folha", "fruto", "desconhecido"}


def calcular_nivel(objeto: str, score: float, zona: str, votos: dict) -> int:
    """
    Regra de votos simplificada:
      - Objeto ignorado                        → nível 0
      - Pessoa com score baixo (<SCORE_MINIMO) → nível 1
      - Pessoa com score >= SCORE_MINIMO       → 1 voto na zona
        * 1 zona ativa                         → nível 1
        * 2 zonas diferentes ativas em <30 s   → nível 2
    """
    if objeto.lower() in OBJETOS_IGNORADOS:
        return 0

    if objeto.lower() != "pessoa":
        return 1

    if score < SCORE_MINIMO_PESSOA:
        return 1

    # Registra voto nesta zona com timestamp
    agora = time.time()
    votos[zona] = agora

    # Remove votos antigos (> 30 segundos)
    zonas_ativas = [z for z, t in votos.items() if agora - t <= 30]

    if len(zonas_ativas) >= 2:
        return 2
    return 1


def registrar_ocorrencia(cursor, camera, objeto, score, nivel, clip_path=None, obs=None):
    """Insere uma linha em ocorrencias e retorna o id gerado."""
    cursor.execute(
        """
        INSERT INTO ocorrencias (timestamp, camera, objeto, score, nivel, clip_path, observacao)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        """,
        (datetime.now(), camera, objeto, score, nivel, clip_path, obs),
    )
    return cursor.lastrowid


def registrar_acoes(cursor, ocorrencia_id, nivel):
    """Insere as ações correspondentes ao nível de alerta."""
    acoes = []

    if nivel >= 1:
        acoes.append(("luz_acionada", "Iluminação da zona ativada"))

    if nivel >= 2:
        acoes.append(("sirene_ligada",       None))
        acoes.append(("tts_reproduzido",     "Mensagem de voz ativada nos alto-falantes"))
        acoes.append(("notificacao_enviada", "Proprietário notificado"))

    if nivel >= 3:
        acoes.append(("ligacao_sip",         "Ligação para contato secundário"))

    for acao, detalhe in acoes:
        cursor.execute(
            """
            INSERT INTO acoes (ocorrencia_id, timestamp, acao, detalhe)
            VALUES (%s, %s, %s, %s)
            """,
            (ocorrencia_id, datetime.now(), acao, detalhe),
        )


# ------------------------------------------------------------------
# Callbacks MQTT
# ------------------------------------------------------------------
votos_por_zona: dict = {}   # { "portao": timestamp, "fundos": timestamp, ... }


def on_connect(client, userdata, flags, rc):
    if rc == 0:
        logging.info("Conectado ao broker MQTT (%s:%s)", MQTT_HOST, MQTT_PORT)
        client.subscribe(MQTT_TOPIC)
        logging.info("Assinando tópico: %s", MQTT_TOPIC)
    else:
        logging.error("Falha ao conectar ao MQTT. Código: %s", rc)


def on_message(client, userdata, msg):
    db_conn = userdata["db_conn"]

    try:
        payload = json.loads(msg.payload.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        logging.warning("Payload inválido ignorado: %s", e)
        return

    # Campos esperados no payload do Frigate:
    # { "type": "new", "after": { "label": "pessoa", "camera": "fundos", "score": 0.91 } }
    # Suporte também a payload simplificado de testes:
    # { "object": "pessoa", "camera": "fundos", "score": 0.91 }
    if "after" in payload:
        dados  = payload["after"]
        objeto = dados.get("label",  "desconhecido")
        camera = dados.get("camera", "desconhecida")
        score  = float(dados.get("score", 0.0))
        clip   = dados.get("clip_path", None)
    else:
        objeto = payload.get("object", "desconhecido")
        camera = payload.get("camera", "desconhecida")
        score  = float(payload.get("score", 0.0))
        clip   = payload.get("clip_path", None)

    nivel = calcular_nivel(objeto, score, camera, votos_por_zona)

    logging.info(
        "Evento recebido | câmera=%-15s objeto=%-12s score=%.2f nivel=%d",
        camera, objeto, score, nivel,
    )

    try:
        cursor = db_conn.cursor()
        obs = "Falso alarme automático" if nivel == 0 else None
        oc_id = registrar_ocorrencia(cursor, camera, objeto, score, nivel, clip, obs)
        registrar_acoes(cursor, oc_id, nivel)
        db_conn.commit()
        cursor.close()
        logging.info("Ocorrência #%d salva no banco (nível %d)", oc_id, nivel)
    except mysql.connector.Error as e:
        logging.error("Erro ao salvar no banco: %s", e)
        db_conn.rollback()


# ------------------------------------------------------------------
# Ponto de entrada
# ------------------------------------------------------------------
def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    logging.info("Conectando ao MySQL em %s:%s/%s ...", DB_HOST, DB_PORT, DB_NAME)
    db_conn = mysql.connector.connect(
        host=DB_HOST,
        port=DB_PORT,
        database=DB_NAME,
        user=DB_USER,
        password=DB_PASSWORD,
        autocommit=False,
    )
    logging.info("MySQL conectado com sucesso.")

    client = mqtt.Client(userdata={"db_conn": db_conn})
    client.on_connect = on_connect
    client.on_message = on_message

    if MQTT_USER:
        client.username_pw_set(MQTT_USER, MQTT_PASSWORD)

    client.connect(MQTT_HOST, MQTT_PORT, keepalive=60)

    try:
        client.loop_forever()
    except KeyboardInterrupt:
        logging.info("Encerrando listener...")
    finally:
        db_conn.close()
        client.disconnect()


if __name__ == "__main__":
    main()
