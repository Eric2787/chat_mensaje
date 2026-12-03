import asyncio
import json
import sys

import websockets


async def recibir(ws):
    async for raw in ws:
        print(f"\n<< {raw}")


async def main(usuario: str, host: str, token: str):
    uri = f"ws://{host}:8000/ws"
    print(f"Conectando a {uri}")

    async with websockets.connect(uri) as ws:
        await ws.send(json.dumps({"token": token}))
        print(await ws.recv())
        tarea = asyncio.create_task(recibir(ws))
        print("'@usuario texto' = mensaje directo. Solo texto = difusión. Ctrl+C sale.")
        while not tarea.done():
            linea = await asyncio.to_thread(input, "> ")
            if linea.startswith("@"):
                destino, _, texto = linea[1:].partition(" ")
                msg = {"type": "send_message", "to": destino, "content": texto}
            else:
                msg = {"type": "send_message", "content": linea}
            await ws.send(json.dumps(msg))

usuario = sys.argv[1]
host = sys.argv[2] if len(sys.argv) > 2 else "localhost"
token = sys.argv[3] if len(sys.argv) > 3 else f"dev-{usuario}"
asyncio.run(main(usuario, host, token))