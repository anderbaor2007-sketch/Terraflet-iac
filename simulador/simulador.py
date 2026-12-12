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
    opciones.add_argument("--viaje", help="Código del equipo que viaja a la obra y vuelve, por ejemplo EQ-001")
    opciones.add_argument("--obra", default="-8.079,-79.118", help="Latitud,longitud de la obra")
    opciones.add_argument("--pasos", type=int, default=6, help="Ciclos de cada tramo del viaje")
    argumentos = opciones.parse_args()
    obra = tuple(float(v) for v in argumentos.obra.split(","))
    datos = configuracion()
    desvio = (datos["radio_km"] + 10) / 111 if argumentos.fuera_geocerca else 0
    with tempfile.TemporaryDirectory() as carpeta:
        clientes = {equipo: conectar(equipo, datos, carpeta) for equipo in datos["equipos"]}
        ciclo = 0
        try:
            while argumentos.ciclos == 0 or ciclo < argumentos.ciclos:
                for indice, (equipo, cliente) in enumerate(clientes.items()):
                    angulo = ciclo / 12 + indice * 2
                    centro = datos["equipos"][equipo]
                    avance = 0.0
                    if equipo == argumentos.viaje:
                        tramo, paso = divmod(ciclo, argumentos.pasos)
                        avance = [0, paso / argumentos.pasos, 1, 1 - paso / argumentos.pasos][min(tramo, 3)] if tramo < 4 else 0
                    latitud = centro["latitud"] + (obra[0] - centro["latitud"]) * avance
                    longitud = centro["longitud"] + (obra[1] - centro["longitud"]) * avance
                    mensaje = {
                        "equipoId": equipo,
                        "empresaId": datos["equipos"][equipo]["empresa_id"],
                        "latitud": round(latitud + desvio + 0.002 * math.sin(angulo), 6),
                        "longitud": round(longitud + 0.002 * math.cos(angulo), 6),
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
