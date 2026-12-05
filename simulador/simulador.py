import argparse
import json
import math
import os
import random
import ssl
import subprocess
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

import paho.mqtt.client as mqtt

IAC = Path(__file__).resolve().parent.parent / "iac"


def configuracion():
    salida = subprocess.run(
        ["terraform", f"-chdir={IAC}", "output", "-json", "simulador"],
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(salida.stdout)


def conectar(equipo, datos, carpeta):
    certificado = os.path.join(carpeta, f"{equipo}.crt")
    llave = os.path.join(carpeta, f"{equipo}.key")
    Path(certificado).write_text(datos["equipos"][equipo]["certificado"])
    Path(llave).write_text(datos["equipos"][equipo]["llave"])
    contexto = ssl.create_default_context()
    contexto.load_cert_chain(certificado, llave)
    cliente = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=equipo)
    cliente.tls_set_context(contexto)
    cliente.connect(datos["endpoint"], 8883, keepalive=60)
    cliente.loop_start()
    return cliente


def main():
    opciones = argparse.ArgumentParser()
    opciones.add_argument("--intervalo", type=float, default=10)
    opciones.add_argument("--ciclos", type=int, default=0)
    opciones.add_argument("--fuera-geocerca", action="store_true")
    argumentos = opciones.parse_args()
    datos = configuracion()
    centro = datos["geocerca"]
    desvio = (centro["radio_km"] + 10) / 111 if argumentos.fuera_geocerca else 0
    with tempfile.TemporaryDirectory() as carpeta:
        clientes = {equipo: conectar(equipo, datos, carpeta) for equipo in datos["equipos"]}
        ciclo = 0
        try:
            while argumentos.ciclos == 0 or ciclo < argumentos.ciclos:
                for indice, (equipo, cliente) in enumerate(clientes.items()):
                    angulo = ciclo / 12 + indice * 2
                    mensaje = {
                        "equipoId": equipo,
                        "empresaId": datos["equipos"][equipo]["empresa_id"],
                        "latitud": round(centro["latitud"] + desvio + 0.01 * math.sin(angulo), 6),
                        "longitud": round(centro["longitud"] + 0.01 * math.cos(angulo), 6),
                        "velocidad": round(random.uniform(0, 15), 1),
                        "motor": "encendido",
                        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                    }
                    tema = f"{datos['tema']}/{equipo}/telemetria"
                    cliente.publish(tema, json.dumps(mensaje), qos=1).wait_for_publish(10)
                    print(tema, json.dumps(mensaje))
                ciclo += 1
                time.sleep(argumentos.intervalo)
        except KeyboardInterrupt:
            pass
        finally:
            for cliente in clientes.values():
                cliente.disconnect()
                cliente.loop_stop()


if __name__ == "__main__":
    main()
