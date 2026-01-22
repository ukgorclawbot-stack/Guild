from __future__ import annotations

import asyncio
import json
import os
import sys

from dotenv import load_dotenv


async def main() -> int:
    load_dotenv()
    try:
        import nats
    except Exception as exc:
        print(f"nats import failed: {exc}")
        return 1

    url = os.getenv("AGENT_BUS_URL", "nats://127.0.0.1:4222")
    token = os.getenv("NATS_AUTH_TOKEN")
    subject = os.getenv("AGENT_BUS_SUBJECT", "aas.agents")

    connect_kwargs = {"servers": [url]}
    if token:
        connect_kwargs["token"] = token

    try:
        nc = await nats.connect(**connect_kwargs)
    except Exception as exc:
        print(f"nats connect failed: {exc}")
        return 1

    loop = asyncio.get_running_loop()
    message_future: asyncio.Future = loop.create_future()

    async def handler(msg):
        if not message_future.done():
            message_future.set_result(msg)

    try:
        await nc.subscribe(subject, cb=handler)
        payload = json.dumps(
            {"message_type": "nats_smoke", "payload": {"hello": "nats"}}
        ).encode("utf-8")
        await nc.publish(subject, payload)
        await nc.flush(timeout=2)
        msg = await asyncio.wait_for(message_future, timeout=2)
    except Exception as exc:
        print(f"nats publish/subscribe failed: {exc}")
        await nc.close()
        return 1

    try:
        data = json.loads(msg.data.decode("utf-8"))
    except Exception:
        data = {"raw": msg.data.decode("utf-8", errors="replace")}

    await nc.close()
    print(f"nats ok: subject={subject} data={data}")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
