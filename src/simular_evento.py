#!/usr/bin/env python3
"""
Simulador de eventos MQTT – uso em testes locais.
Publica payloads no mesmo tópico que o mqtt_listener.py assina,
sem precisar do Frigate real.

Uso:
    python3 simular_evento.py                    # evento padrão (pessoa, fundos, 0.91)
    python3 simular_evento.py gato portao 0.75   # objeto câmera score
"""

import json
import sys
import time
import paho.mqtt.client as mqtt

MQTT_HOST  = "localhost"
MQTT_PORT  = 1883
MQTT_TOPIC = "casa/frigate/events"

objeto = sys.argv[1] if len(sys.argv) > 1 else "pessoa"
camera = sys.argv[2] if len(sys.argv) > 2 else "fundos"
score  = float(sys.argv[3]) if len(sys.argv) > 3 else 0.91

payload = json.dumps({
    "object": objeto,
    "camera": camera,
    "score":  score,
})

client = mqtt.Client()
client.connect(MQTT_HOST, MQTT_PORT)
client.publish(MQTT_TOPIC, payload)
client.disconnect()

print(f"[OK] Evento publicado → objeto={objeto} câmera={camera} score={score}")
