# clipes-fila

Fila na nuvem do Clipes AI: publica os Reels agendados no Instagram mesmo com o PC desligado.

- `jobs/<id>.json`: o que publicar e quando (gravado pelo Clipes AI no PC).
- `results/<id>.json`: o que aconteceu (gravado pelo robô; o PC lê quando liga).
- Os vídeos ficam como assets da release `fila` só até serem publicados.
- O robô (`robot.py`) roda no GitHub Actions a cada 10 min. Tokens ficam em Settings → Secrets.
