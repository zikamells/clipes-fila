"""Robô da fila do Clipes AI: publica no Instagram na hora marcada, mesmo com o PC desligado.

O Clipes AI (no PC) sobe a cópia do vídeo como asset da release `fila` e grava `jobs/<id>.json`.
Este script roda no GitHub Actions a cada 10 min: para cada job vencido sem resultado, cria o Reel
pelo link público do vídeo (`video_url`), espera o Instagram processar, publica, grava
`results/<id>.json` e apaga o vídeo da release. O PC lê os resultados quando liga.

Segredos (Settings → Secrets → Actions): IG_ID, IG_TOKEN (token de Página, não expira).
"""
from __future__ import annotations

import json
import os
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import requests

GRAPH = "https://graph.facebook.com/v23.0"
REPO = os.environ["GITHUB_REPOSITORY"]
GH = {"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}", "Accept": "application/vnd.github+json"}
IG_ID, IG_TOKEN = os.environ.get("IG_ID", ""), os.environ.get("IG_TOKEN", "")
POLL_SECONDS, POLL_MAX = 10, 90  # até 15 min processando
ROOT = Path(__file__).parent


def _graph(method: str, path: str, **data) -> dict:
    r = requests.request(method, f"{GRAPH}/{path}", data=data if method == "POST" else None,
                         params=None if method == "POST" else data, timeout=60)
    body = r.json() if r.content else {}
    if r.status_code >= 400 or "error" in body:
        err = body.get("error") or {}
        raise RuntimeError(err.get("error_user_msg") or err.get("message") or r.text[:300])
    return body


def publish_reel(video_url: str, caption: str) -> str:
    """Cria o contêiner pelo link, espera FINISHED e publica. Devolve o permalink."""
    container = _graph("POST", f"{IG_ID}/media", media_type="REELS", video_url=video_url, caption=caption,
                       share_to_feed="true", access_token=IG_TOKEN)["id"]
    for _ in range(POLL_MAX):
        st = _graph("GET", container, fields="status_code,status", access_token=IG_TOKEN)
        code = st.get("status_code")
        if code == "FINISHED":
            break
        if code in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"o Instagram não processou o vídeo: {st.get('status')}")
        time.sleep(POLL_SECONDS)
    else:
        raise RuntimeError("o Instagram demorou demais para processar o vídeo")
    media = _graph("POST", f"{IG_ID}/media_publish", creation_id=container, access_token=IG_TOKEN)["id"]
    return _graph("GET", media, fields="permalink", access_token=IG_TOKEN).get("permalink", "")


def delete_asset(asset_id: int | None) -> None:
    if asset_id:
        requests.delete(f"https://api.github.com/repos/{REPO}/releases/assets/{asset_id}", headers=GH, timeout=30)


def main() -> int:
    now = datetime.now(UTC)
    done = 0
    for path in sorted((ROOT / "jobs").glob("*.json")):
        job = json.loads(path.read_text(encoding="utf-8"))
        result = ROOT / "results" / path.name
        if result.exists():
            continue
        at = datetime.fromisoformat(job["at"].replace("Z", "+00:00"))
        if at > now:
            continue
        out = {"id": job["id"], "network": job.get("network", "instagram"), "at": job["at"],
               "finished": now.isoformat()}
        try:
            if job.get("network", "instagram") != "instagram":
                raise RuntimeError(f"rede não suportada no robô: {job.get('network')}")
            out["url"] = publish_reel(job["video_url"], job.get("caption", ""))
            out["status"] = "done"
        except Exception as exc:  # noqa: BLE001 - o PC decide se tenta de novo
            out["status"], out["error"] = "failed", str(exc)[:500]
        result.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
        if out["status"] == "done":
            delete_asset(job.get("asset_id"))
        print(f"{job['id']}: {out['status']} {out.get('url') or out.get('error', '')}")
        done += 1
    print(f"{done} job(s) processado(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
